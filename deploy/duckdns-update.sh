#!/usr/bin/env bash
# Points <DUCKDNS_SUBDOMAIN>.duckdns.org at this server's current public IP. Needed only when the IP can change
# (an Oracle *ephemeral* public IP that you have not reserved); a reserved IP never changes, so skip it then.
# setup-server.sh installs it as a cron job every 5 minutes when DUCKDNS_SUBDOMAIN and DUCKDNS_TOKEN are given.
# The token is read from /etc/techparity/duckdns.env (root only), never from the repo.
set -euo pipefail
CONFIG="${DUCKDNS_CONFIG:-/etc/techparity/duckdns.env}"
# shellcheck source=/dev/null
. "$CONFIG"
: "${DUCKDNS_SUBDOMAIN:?missing in $CONFIG}" "${DUCKDNS_TOKEN:?missing in $CONFIG}"
# An empty ip= makes DuckDNS use the address this request comes from. The token goes in the URL (DuckDNS's API), so it
# is passed through a config file on stdin rather than the command line, where other users could see it in ps.
answer="$(printf 'url = "https://www.duckdns.org/update?domains=%s&token=%s&ip="\n' "$DUCKDNS_SUBDOMAIN" "$DUCKDNS_TOKEN" \
  | curl -4 -fsS --max-time 30 --config -)"
if [ "$answer" != "OK" ]; then
  echo "DuckDNS update for $DUCKDNS_SUBDOMAIN failed (answer: $answer); check the subdomain and token" >&2
  exit 1
fi
