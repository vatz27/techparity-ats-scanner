#!/usr/bin/env bash
# Prepares an Ubuntu 22.04/24.04 server (Oracle Ampere A1 arm64, or any amd64/arm64 VM) and starts TechParity.
# Safe to run again: every step checks what is already done. Run it from the checkout on the server:
#
#   sudo ./deploy/setup-server.sh
#
# Optional settings, given as environment variables in front of the command:
#   SWAP_GB=2                       create a swap file of that size (not needed on a 12 GB VM; off by default)
#   DUCKDNS_SUBDOMAIN=x DUCKDNS_TOKEN=y   keep x.duckdns.org pointed at this server's IP every 5 minutes. Only needed
#                                   when the public IP is ephemeral; a reserved IP never changes.
#   SKIP_START=1                    prepare the server but don't build or start the app
#
# What it does: installs Docker Engine + the compose plugin from Docker's apt repository, opens ports 22/80/443 in the
# host firewall, turns on unattended security upgrades and fail2ban for SSH, installs the nightly backup timer, then
# checks deploy/.env and runs `docker compose up -d --build`. The cloud's own firewall (Oracle's VCN security list)
# is separate and has to be opened in the console: see DEPLOY.md.
set -euo pipefail

DEPLOY_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="$(dirname "$DEPLOY_DIR")"
ENV_FILE="$DEPLOY_DIR/.env"

say() { printf '\n== %s\n' "$*"; }
die() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }

preflight() {
  [ "$(id -u)" -eq 0 ] || die "run it with sudo: sudo $0"
  [ -r /etc/os-release ] && . /etc/os-release
  [ "${ID:-}" = ubuntu ] || die "this script supports Ubuntu only (found ${PRETTY_NAME:-unknown})"
  say "Ubuntu ${VERSION_ID:-?} on $(uname -m); app in $APP_DIR"
}

install_packages() {
  say "Base packages"
  export DEBIAN_FRONTEND=noninteractive
  apt-get update -q
  apt-get install -y -q ca-certificates curl gnupg git openssl sqlite3 fail2ban python3-systemd unattended-upgrades
}

install_docker() {
  if docker compose version >/dev/null 2>&1; then
    say "Docker already installed: $(docker --version)"
  else
    say "Docker Engine + compose plugin (Docker's apt repository)"
    install -m 0755 -d /etc/apt/keyrings
    curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
    chmod a+r /etc/apt/keyrings/docker.asc
    echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu ${VERSION_CODENAME} stable" \
      > /etc/apt/sources.list.d/docker.list
    apt-get update -q
    apt-get install -y -q docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
  fi
  systemctl enable --now docker
  if [ -n "${SUDO_USER:-}" ] && [ "$SUDO_USER" != root ] && ! id -nG "$SUDO_USER" | grep -qw docker; then
    usermod -aG docker "$SUDO_USER"
    echo "Added $SUDO_USER to the docker group (takes effect at the next SSH login)"
  fi
}

# Oracle's Ubuntu images ship their own iptables rules (/etc/iptables/rules.v4: SSH only, then REJECT everything, plus
# rules the boot volume needs). Oracle advises against enabling ufw on them, so there the ports are added to that file.
# Anywhere else, ufw is used.
oci_rules_present() { [ -f /etc/iptables/rules.v4 ] && grep -q 'InstanceServices' /etc/iptables/rules.v4; }

open_firewall_oci() {
  say "Host firewall: Oracle image detected, adding 80/tcp, 443/tcp, 443/udp to /etc/iptables/rules.v4 (ufw left off)"
  local rules=/etc/iptables/rules.v4 changed=0 rule
  [ -f "$rules.before-techparity" ] || cp "$rules" "$rules.before-techparity"  # the image's original, kept once
  for rule in "-p tcp -m state --state NEW -m tcp --dport 80 -j ACCEPT" \
              "-p tcp -m state --state NEW -m tcp --dport 443 -j ACCEPT" \
              "-p udp -m udp --dport 443 -j ACCEPT"; do
    if ! grep -qF -- "-A INPUT $rule" "$rules"; then
      # Right after the SSH rule, so before the final REJECT.
      sed -i "/-A INPUT .*--dport 22 -j ACCEPT/a -A INPUT $rule" "$rules"
      changed=1
    fi
  done
  grep -qF -- "--dport 443 -j ACCEPT" "$rules" || die "could not add the rules to $rules; edit it by hand (see DEPLOY.md)"
  if [ "$changed" = 1 ]; then
    iptables-restore < "$rules"
    # Reloading the filter table drops Docker's own chains; restarting Docker puts them back.
    if systemctl is-active --quiet docker; then systemctl restart docker; fi
  else
    echo "already open"
  fi
}

open_firewall_ufw() {
  say "Host firewall: ufw allowing 22/tcp, 80/tcp, 443/tcp, 443/udp"
  apt-get install -y -q ufw
  ufw allow 22/tcp >/dev/null
  ufw allow 80/tcp >/dev/null
  ufw allow 443/tcp >/dev/null
  ufw allow 443/udp >/dev/null
  ufw --force enable >/dev/null
  ufw status verbose
  # Note: ports Docker publishes bypass ufw's rules. Only 80/443 are published (docker-compose.yml), so that's fine.
}

harden() {
  say "Unattended security upgrades"
  cat > /etc/apt/apt.conf.d/20auto-upgrades <<'EOF'
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
APT::Periodic::AutocleanInterval "7";
EOF
  systemctl enable --now unattended-upgrades >/dev/null

  say "fail2ban for SSH"
  mkdir -p /etc/fail2ban/jail.d
  cat > /etc/fail2ban/jail.d/techparity-sshd.local <<'EOF'
# Installed by deploy/setup-server.sh: ban an IP for 1 hour after 5 failed SSH logins within 10 minutes.
[sshd]
enabled = true
backend = systemd
maxretry = 5
findtime = 10m
bantime = 1h
EOF
  systemctl enable fail2ban >/dev/null
  systemctl restart fail2ban
}

add_swap() {
  local gb="${SWAP_GB:-0}"
  [ "$gb" != 0 ] || return 0
  if swapon --show=NAME --noheadings | grep -q '^/swapfile$'; then
    say "Swap: /swapfile already on"
    return 0
  fi
  say "Swap: ${gb} GB at /swapfile"
  fallocate -l "${gb}G" /swapfile
  chmod 600 /swapfile
  mkswap /swapfile >/dev/null
  swapon /swapfile
  grep -q '^/swapfile ' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
}

install_backup_timer() {
  say "Nightly backup timer (deploy/backup.sh at ~03:15, 14 days kept in /var/backups/techparity)"
  local unit
  for unit in techparity-backup.service techparity-backup.timer; do
    sed "s#/opt/techparity#$APP_DIR#g" "$DEPLOY_DIR/systemd/$unit" > "/etc/systemd/system/$unit"
  done
  chmod 755 "$DEPLOY_DIR/backup.sh" "$DEPLOY_DIR/restore.sh" "$DEPLOY_DIR/duckdns-update.sh"
  systemctl daemon-reload
  systemctl enable --now techparity-backup.timer >/dev/null
  systemctl list-timers techparity-backup.timer --no-pager | head -n 2
}

install_duckdns() {
  if [ -z "${DUCKDNS_SUBDOMAIN:-}" ] && [ -z "${DUCKDNS_TOKEN:-}" ]; then return 0; fi
  [ -n "${DUCKDNS_SUBDOMAIN:-}" ] && [ -n "${DUCKDNS_TOKEN:-}" ] || die "give both DUCKDNS_SUBDOMAIN and DUCKDNS_TOKEN"
  say "DuckDNS updater for ${DUCKDNS_SUBDOMAIN}.duckdns.org (every 5 minutes)"
  install -d -m 700 /etc/techparity
  umask 077
  printf 'DUCKDNS_SUBDOMAIN=%s\nDUCKDNS_TOKEN=%s\n' "${DUCKDNS_SUBDOMAIN%.duckdns.org}" "$DUCKDNS_TOKEN" > /etc/techparity/duckdns.env
  umask 022
  printf '# Installed by deploy/setup-server.sh\n*/5 * * * * root %s/duckdns-update.sh >/dev/null 2>>/var/log/techparity-duckdns.log\n' \
    "$DEPLOY_DIR" > /etc/cron.d/techparity-duckdns
  chmod 644 /etc/cron.d/techparity-duckdns
  "$DEPLOY_DIR/duckdns-update.sh" || die "the DuckDNS update failed; check DUCKDNS_SUBDOMAIN and DUCKDNS_TOKEN"
  echo "DuckDNS updated"
}

env_value() { sed -n "s/^$1=//p" "$ENV_FILE" | tail -n 1 | sed 's/^"\(.*\)"$/\1/'; }

check_env() {
  say "Checking deploy/.env"
  if [ ! -f "$ENV_FILE" ]; then
    cp "$DEPLOY_DIR/.env.example" "$ENV_FILE"
    chmod 600 "$ENV_FILE"
    if [ -n "${SUDO_USER:-}" ]; then chown "$SUDO_USER": "$ENV_FILE"; fi
    die "created deploy/.env from .env.example. Fill it in (sudo nano $ENV_FILE), then run this script again."
  fi
  # Readable only by its owner: the login user, so `docker compose` works without sudo (docker group) and with it.
  chmod 600 "$ENV_FILE"
  if [ -n "${SUDO_USER:-}" ]; then chown "$SUDO_USER": "$ENV_FILE"; fi
  local problems=() domain base secret
  domain="$(env_value DOMAIN)"
  base="$(env_value PUBLIC_BASE_URL)"
  secret="$(env_value SECRET_KEY)"
  grep -Eq '^[A-Z_]+=.*<[^>]*>' "$ENV_FILE" && problems+=("some values still hold <placeholders>: $(grep -Eo '^[A-Z_]+=.*<[^>]*>' "$ENV_FILE" | cut -d= -f1 | tr '\n' ' ')")
  [ -n "$domain" ] || problems+=("DOMAIN is empty")
  [ "$base" = "https://$domain" ] || problems+=("PUBLIC_BASE_URL should be https://$domain (it is '$base')")
  [ "${#secret}" -ge 32 ] || problems+=("SECRET_KEY needs 32+ characters; generate one with: openssl rand -base64 48 | tr -d '\\n=+/'")
  [ "$(env_value ENV)" = production ] || problems+=("ENV should be production")
  [ -n "$(env_value GOOGLE_CLIENT_ID)" ] && [ -n "$(env_value GOOGLE_CLIENT_SECRET)" ] \
    || problems+=("GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET are needed: Google is the only way to sign in")
  [ -z "$(env_value GOOGLE_DISCOVERY_URL)" ] || problems+=("GOOGLE_DISCOVERY_URL must not be set in production")
  if [ ${#problems[@]} -gt 0 ]; then
    printf '  - %s\n' "${problems[@]}" >&2
    die "fix deploy/.env, then run this script again"
  fi
  echo "ok"

  # Caddy can only get a certificate once DOMAIN points here. A warning, not an error: DNS can take a few minutes.
  local public resolved
  public="$(curl -4 -fsS --max-time 10 https://api.ipify.org || true)"
  resolved="$(getent ahostsv4 "$domain" | awk 'NR==1 {print $1}' || true)"
  if [ -n "$public" ] && [ "$public" != "$resolved" ]; then
    echo "WARNING: $domain resolves to '${resolved:-nothing}', but this server's public IP is $public." >&2
    echo "         Fix the DuckDNS/DNS record first, or Caddy cannot get the HTTPS certificate." >&2
  fi
}

start_app() {
  if [ "${SKIP_START:-0}" = 1 ]; then
    say "SKIP_START=1: not building or starting the app"
    return 0
  fi
  say "Building and starting (the first build takes several minutes)"
  docker compose --project-directory "$DEPLOY_DIR" -f "$DEPLOY_DIR/docker-compose.yml" up -d --build
  local domain i
  domain="$(env_value DOMAIN)"
  say "Waiting for https://$domain/api/health"
  for i in $(seq 1 40); do
    if curl -fsS --max-time 5 "https://$domain/api/health"; then
      printf '\n\nTechParity is up at https://%s\n' "$domain"
      return 0
    fi
    sleep 6
  done
  echo "Not reachable over HTTPS yet. Check: docker compose -f $DEPLOY_DIR/docker-compose.yml logs web api" >&2
  echo "Usual causes: DNS not pointing here yet, ports 80/443 closed in Oracle's security list." >&2
  return 1
}

preflight
install_packages
if oci_rules_present; then open_firewall_oci; else open_firewall_ufw; fi
install_docker
harden
add_swap
install_backup_timer
install_duckdns
check_env
start_app
