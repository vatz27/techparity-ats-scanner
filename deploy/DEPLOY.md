# Deploying TechParity on an Oracle Cloud Always Free VM

This guide takes you from nothing to TechParity running at `https://<name>.duckdns.org`, for free, on an Oracle Cloud
Ampere A1 virtual machine. Follow it top to bottom. Commands in grey boxes are copied and pasted as they are; replace
anything written `<like-this>`.

What runs on the server (all in Docker, started by `deploy/docker-compose.yml`):

| Container | What it does |
|---|---|
| `web` (Caddy) | Gets and renews the HTTPS certificate, serves the React app, sends `/api/*` to the API, adds the security headers |
| `api` (FastAPI) | The backend. Runs the database migrations each time it starts, then serves on port 8000 (inside Docker only) |

The database is one SQLite file, `/data/techparity.db`, on a Docker volume called `techparity_db-data`. A backup runs
every night to `/var/backups/techparity` on the server (14 days kept).

Time needed: about an hour, most of it waiting for the account and the first build.

---

## 1. Create the Oracle Cloud account (Always Free)

1. Go to <https://www.oracle.com/cloud/free/> and click **Start for free**.
2. Enter your country and email, verify the email, then fill in your name and a password.
3. **Home region**: choose it carefully, it can never be changed and Always Free resources exist only there. Pick one
   close to your users (for India: *India West (Mumbai)* or *India South (Hyderabad)*). If a region later says it is
   out of Ampere capacity, that is the reason to have picked a large one.
4. **Card verification**: Oracle asks for a credit or debit card to prove you are a real person. It places a small
   temporary hold that is released; you are **not charged** as long as the account stays on the Free Tier.
5. Finish sign-up and wait for the "Your account is ready" email (minutes, sometimes a few hours).

Stay on Always Free:
- Never click **Upgrade to Pay As You Go** unless you mean to pay later.
- Only create resources labelled **Always Free-eligible**. The steps below only do that.
- Oracle may stop an Always Free VM it considers idle (very low CPU, network and memory use over 7 days). A site
  people use is not idle; if yours is stopped, start it again from the console (Compute, Instances, Start).

## 2. Create an SSH key on your Mac

In Terminal on your Mac:

```bash
ssh-keygen -t ed25519 -f ~/.ssh/techparity_oci -C techparity-oci
cat ~/.ssh/techparity_oci.pub     # the public key: you paste this into Oracle in the next step
```

Press Enter at the passphrase prompt for no passphrase, or type one (safer; you will type it at each login).

## 3. Create the VM (Ampere A1, Ubuntu)

In the Oracle Cloud console (<https://cloud.oracle.com>), signed in:

1. Menu (top left) → **Compute** → **Instances** → **Create instance**.
2. **Name**: `techparity`.
3. **Image and shape** → **Edit**:
   - **Change image** → **Ubuntu** → **Canonical Ubuntu 24.04** (22.04 also works) → **Select image**.
   - **Change shape** → **Virtual machine** → **Ampere** → tick **VM.Standard.A1.Flex** → set **OCPUs = 2** and
     **Memory = 12 GB** → **Select shape**. It must show *Always Free-eligible*.
   - With an Ampere shape Oracle uses the aarch64 (ARM) build of Ubuntu automatically.
4. **Networking**: keep **Create new virtual cloud network** and **Create new public subnet**, and make sure
   **Automatically assign public IPv4 address** is on.
5. **Add SSH keys** → **Paste public keys** → paste the line printed by `cat ~/.ssh/techparity_oci.pub`.
6. **Boot volume**: leave the default (about 47 GB; Always Free includes 200 GB).
7. Click **Create**. If you get *Out of capacity for shape VM.Standard.A1.Flex*, try another **Availability domain**
   in the Placement section, or try again later (capacity frees up during the day).
8. When the instance shows **Running**, copy its **Public IP address** from the instance page. This guide calls it
   `<IP>`.

**Is the IP fixed?** The public IP assigned at creation stays with the instance through reboots and stop/start; it
changes only if the instance is terminated or the IP is removed. To make it impossible to lose, you can turn it into a
*reserved* public IP: instance page → **Attached VNICs** → the VNIC → **IPv4 Addresses** → **⋮** → **Edit** →
**Reserved public IP** → **Create new reserved IP**. Do that only if the console shows it as free for your tenancy;
otherwise keep the normal IP and use the DuckDNS updater (step 7, optional).

## 4. Open ports 80 and 443 in Oracle's firewall (security list)

Oracle blocks everything except SSH by default, in two places: the cloud firewall (here) and the VM's own firewall
(`setup-server.sh` handles that one).

1. Instance page → **Primary VNIC** section → click the **Subnet** link.
2. In the subnet, open **Security** (or **Security Lists**) → **Default Security List for vcn-…**.
3. **Security rules** / **Ingress Rules** → **Add Ingress Rules**, then add these three rules (one **+ Another Ingress
   Rule** each):

   | Source CIDR | IP Protocol | Destination Port Range | Description |
   |---|---|---|---|
   | `0.0.0.0/0` | TCP | `80` | HTTP (certificate check, redirect to HTTPS) |
   | `0.0.0.0/0` | TCP | `443` | HTTPS |
   | `0.0.0.0/0` | UDP | `443` | HTTP/3 (optional) |

   Leave **Source Port Range** empty. Click **Add Ingress Rules**. The existing rule for port 22 (SSH) stays.

## 5. Create the DuckDNS name

1. Go to <https://www.duckdns.org> and sign in (with GitHub, Google, or another listed provider).
2. In **sub domain**, type the name you want (for example `techparity-demo`) and click **add domain**.
3. In the row for that domain, put `<IP>` in **current ip** and click **update ip**.
4. Check it from your Mac (may take a minute):

   ```bash
   dig +short <name>.duckdns.org     # must print <IP>
   ```

Your app's address is now `https://<name>.duckdns.org`. The guide calls `<name>.duckdns.org` the **DOMAIN**.
Copy the **token** shown at the top of the DuckDNS page only if you want the optional updater (step 7).

## 6. Add the production sign-in address to Google

You already have a Google OAuth client for localhost. Add the server to it:

1. <https://console.cloud.google.com> → select the TechParity project → **Google Auth Platform** → **Clients** → click
   your **Web application** client.
2. **Authorized redirect URIs** → **Add URI** →
   `https://<name>.duckdns.org/api/auth/google/callback` (exactly this: https, no trailing slash). Keep the localhost
   one for development. **Save**. Changes can take a few minutes to apply.
3. **Google Auth Platform** → **Audience**. While **Publishing status** is **Testing**, only the **Test users** listed
   there can sign in: **Add users** and enter each Google account that should get in (yours first; up to 100).
4. Keep the **Client ID** and **Client secret** at hand (on the client page; if the secret is not shown, add a new
   secret there and use that one).

## 7. Prepare the server and start TechParity

### 7a. Log in

```bash
ssh -i ~/.ssh/techparity_oci ubuntu@<IP>
```

Type `yes` the first time. Everything below runs on the server.

### 7b. Get the code onto the server

The repository is private, so the server gets a **read-only deploy key** for it:

```bash
ssh-keygen -t ed25519 -f ~/.ssh/techparity_deploy -N "" -C techparity-server
cat ~/.ssh/techparity_deploy.pub
```

On GitHub: the repository → **Settings** → **Deploy keys** → **Add deploy key** → title `oracle-server`, paste the
key, leave **Allow write access** unticked → **Add key**. Then, on the server:

```bash
cat >> ~/.ssh/config <<'EOF'
Host github.com
  IdentityFile ~/.ssh/techparity_deploy
  IdentitiesOnly yes
EOF
sudo mkdir -p /opt/techparity && sudo chown "$USER": /opt/techparity
git clone git@github.com:vatz27/techparity-ats-scanner.git /opt/techparity
cd /opt/techparity
git checkout <branch-to-deploy>    # the branch that has the deploy/ folder, e.g. main once it is merged
```

(Without GitHub: from your Mac, `rsync -az --exclude node_modules --exclude .venv --exclude '*.db*' --exclude .env
~/workingfile/techparity-audit-suite/ ubuntu@<IP>:/opt/techparity/` copies the folder instead. Never copy
`backend/.env` or the local database.)

### 7c. Run the setup script once, to create the settings file

```bash
cd /opt/techparity
sudo ./deploy/setup-server.sh
```

It installs Docker, opens ports 80/443 on the VM, turns on automatic security updates and fail2ban (blocks SSH
password-guessers), installs the nightly backup, and then stops with *created deploy/.env from .env.example*.

### 7d. Fill in the settings

Make a secret key first and copy the output:

```bash
openssl rand -base64 48 | tr -d '\n=+/' ; echo
```

Then edit the file:

```bash
sudo nano /opt/techparity/deploy/.env
```

Set at least these (every variable is explained in the file):

| Variable | Value |
|---|---|
| `DOMAIN` | `<name>.duckdns.org` |
| `PUBLIC_BASE_URL` | `https://<name>.duckdns.org` |
| `CORS_ORIGINS` | `https://<name>.duckdns.org` |
| `SECRET_KEY` | the value you just generated (32+ characters) |
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` | from step 6 |
| `ADMIN_EMAILS` | your Google email (comma-separated for several) |

Leave `ENV=production`, `SEED_DEMO_DATA=false`, `DEV_LOGIN=false`. Save with Ctrl+O, Enter, then Ctrl+X.

### 7e. Start it

```bash
sudo ./deploy/setup-server.sh
```

This time it checks `deploy/.env` (it tells you exactly what is wrong, if anything), builds the two images (5–15
minutes the first time: it downloads the embedding model and the O*NET data into the image), starts them and waits
until `https://<DOMAIN>/api/health` answers.

Optional, only if your public IP can change (see step 3): keep DuckDNS pointed at the server automatically with

```bash
sudo DUCKDNS_SUBDOMAIN=<name> DUCKDNS_TOKEN=<token> ./deploy/setup-server.sh
```

(the token is stored root-only in `/etc/techparity/duckdns.env`, and a cron job updates DuckDNS every 5 minutes).

## 8. First admin and checks

1. From your Mac: `curl https://<name>.duckdns.org/api/health` must print
   `{"status":"ok","scan_engine":"semantic",...}`.
2. Open `https://<name>.duckdns.org` in a browser: a padlock, no warning.
3. Sign in with Google using the email in `ADMIN_EMAILS`. That account becomes an administrator on its first sign-in
   (Google must have verified the email; a later change of role by an admin sticks).
4. Run a scan: **New audit**, paste a job description and a resume, run it. The first scan after a start can take a
   few seconds longer while the model loads.
5. Open `https://<name>.duckdns.org/dashboard` directly (a deep link): it must show the app, not an error.
6. Security headers (optional): `curl -sI https://<name>.duckdns.org | grep -iE 'strict-transport|content-security|x-frame'`.

Other people can sign in once you add them as test users (step 6.3). To let anyone sign in, publish the app in Google
Auth Platform → Audience → **Publish app** (Google then wants a home page and privacy policy link; see "Decisions").

## 9. Day-to-day operations

Run these on the server, in `/opt/techparity/deploy` (`cd /opt/techparity/deploy`). Your user can run `docker`
without sudo from the next login; until then put `sudo` in front.

| Task | Command |
|---|---|
| Status | `docker compose ps` (both `Up`, api `healthy`) |
| Logs, live | `docker compose logs -f` (Ctrl+C to stop), or `docker compose logs -f api` / `web` |
| Last 200 API lines | `docker compose logs --tail 200 api` |
| Restart | `docker compose restart api` (or `web`) |
| Stop / start everything | `docker compose down` / `docker compose up -d` (the data stays in the volumes) |
| Run the cleanup now | `docker compose exec api python -m app.cleanup` |
| Disk use | `df -h /` and `docker system df` |

### Update and redeploy

```bash
cd /opt/techparity
git pull
cd deploy
sudo ./backup.sh                  # optional: the API also copies the database itself before any migration
docker compose up -d --build
docker compose ps                 # wait for api: healthy
```

Migrations run automatically: each time the `api` container starts, it copies the database to
`/data/backups/pre-migrate-<time>.db` if a migration is pending (last 5 kept), runs `alembic upgrade head`, and only
then starts the server. If a migration fails, the container stops with the error in `docker compose logs api` and
the old database is untouched in that copy. Caddy retries the API for 15 seconds during the restart, so a deploy shows
almost no errors to users. To free disk after many deploys: `docker image prune -f`.

### Backups

- Nightly at about 03:15 (server time, UTC): `/var/backups/techparity/techparity-<UTC time>.db.gz`, root-only,
  14 days kept. They contain people's resumes: treat them as personal data.
- Run one now: `sudo /opt/techparity/deploy/backup.sh`.
- Check the timer: `systemctl list-timers techparity-backup`; last run: `journalctl -u techparity-backup -n 50`.
- Change the folder or the days kept with `BACKUP_DIR` / `BACKUP_KEEP_DAYS` in `deploy/.env`.

**Off-server copy (recommended, optional, free).** A backup on the same VM does not survive losing the VM. Two
options:

1. **Pull to your Mac** when you like (nothing to install; the files are root-only, so this reads them with sudo):
   ```bash
   mkdir -p ~/techparity-backups
   ssh -i ~/.ssh/techparity_oci ubuntu@<IP> 'sudo tar -C /var/backups/techparity -cf - .' | tar -xf - -C ~/techparity-backups
   ```
2. **Automatic with rclone** to a free cloud drive (Google Drive gives 15 GB free; Oracle Object Storage has a 20 GB
   Always Free allowance): `sudo apt-get install rclone`, then `sudo rclone config` to create a remote (for example
   named `gdrive`), then set `BACKUP_RCLONE_REMOTE=gdrive:techparity-backups` in `deploy/.env`. Each nightly backup is
   then also uploaded there, and copies older than `BACKUP_KEEP_DAYS` are deleted there too.

### Restore

```bash
cd /opt/techparity/deploy
sudo ./restore.sh --list                                         # what is available
sudo ./restore.sh --dry-run /var/backups/techparity/techparity-<time>.db.gz   # check it, change nothing
sudo ./restore.sh /var/backups/techparity/techparity-<time>.db.gz             # restore
sudo ./restore.sh volume:pre-migrate-<time>.db                   # or a pre-migration copy from the volume
```

A restore checks the file (`PRAGMA integrity_check`), stops the API, keeps the current database as
`/data/techparity.db.pre-restore-<time>` in the volume, copies the backup in, starts the API (which migrates it if it
is older) and waits for it to be healthy. Anything written after the backup was taken is lost from the live database.
Delete old pre-restore copies when you no longer need them:
`docker compose exec api sh -c 'ls -la /data; rm /data/techparity.db.pre-restore-<time>'`.

### Rollback to the previous release

```bash
cd /opt/techparity
git log --oneline -5                  # find the commit that was running before
git checkout <previous-commit>
cd deploy
```

- If the bad release **had no migration** (no new `pre-migrate-*` copy in `./restore.sh --list` from the deploy time):
  `docker compose up -d --build` and you are back.
- If it **ran a migration**, the old code refuses the newer schema. Restore the copy taken just before it, then build
  the old code: `sudo ./restore.sh volume:pre-migrate-<deploy time>.db` followed by `docker compose up -d --build`.
  (Data written since the deploy is lost; it stays in the pre-restore copy.)

When the fix is ready: `git checkout <branch>` and `git pull`, then redeploy as usual.

## 10. Moving to a paid VM or a real domain

Nothing in the code or the Docker files changes; only `deploy/.env` and DNS do.

**Another VM** (Oracle paid shape, Hetzner, DigitalOcean, AWS…; Ubuntu, arm64 or amd64):
1. Back up on the old server: `sudo ./deploy/backup.sh`, then copy the newest `.db.gz` to the new server.
2. On the new server: steps 7a–7e (on a non-Oracle VM, `setup-server.sh` uses `ufw` for the VM firewall; open
   80/443 in that provider's cloud firewall too). Use the same `deploy/.env`.
3. `sudo ./deploy/restore.sh <copied backup>.db.gz`.
4. Point the DNS name at the new IP (DuckDNS "update ip", or your DNS provider). Caddy gets a new certificate by itself.
5. Bigger machine? Raise `API_MEMORY_LIMIT` in `deploy/.env` if needed. Keep **one** API container (see Known limits).

**A real domain** (for example `app.techparity.ai`):
1. At your DNS provider, add an `A` record for the name pointing to `<IP>`.
2. In `deploy/.env`, change `DOMAIN`, `PUBLIC_BASE_URL` and `CORS_ORIGINS` to the new name.
3. In Google Auth Platform → Clients, add `https://<new name>/api/auth/google/callback` (keep the old one until the
   switch is done), and add the domain under **Branding → Authorized domains**.
4. `cd /opt/techparity/deploy && docker compose up -d` (Caddy gets the new certificate). Everyone signs in again
   once, because their sign-in cookie belongs to the old name.
5. Remove the DuckDNS cron job if you used it: `sudo rm /etc/cron.d/techparity-duckdns`.

## 11. Known limits

- **One API process.** Rate limits and daily quotas are counted in the API's memory: they reset when it restarts
  and are not shared between processes. Run exactly one `api` container with one worker (as configured). Scaling out
  needs the counters moved to the database or Redis first.
- **SQLite.** Fine for one server and modest traffic (writes are serialized; WAL lets reads continue). Several
  servers or heavy write traffic need PostgreSQL (`DATABASE_URL`, plus a driver in `requirements.txt`), and then the
  backup scripts would use `pg_dump` instead.
- **Free VM.** 2 OCPU / 12 GB is plenty for this app (the API is capped at 4 GB). Oracle can reclaim Always Free VMs
  it considers idle, and Ampere capacity is sometimes unavailable for new VMs.
- **Google in Testing mode** lets only listed test users (up to 100) sign in.
- **Email.** Without `SMTP_*` settings, Hiring Hub emails are only written to the API log.

## Troubleshooting

| Symptom | Likely cause and fix |
|---|---|
| `setup-server.sh` waits and then says *Not reachable over HTTPS yet* | DNS not pointing at `<IP>` yet (`dig +short <DOMAIN>`), or ports 80/443 missing from the Oracle security list (step 4). Then `docker compose restart web` and watch `docker compose logs -f web` |
| Browser warns about the certificate | Caddy could not get one: same causes as above. Let's Encrypt allows only a few failed attempts per hour, so fix DNS/ports before retrying |
| `docker compose ps` shows api `Restarting` | `docker compose logs api`. The API refuses to start with a clear message for a bad setting (short `SECRET_KEY`, `PUBLIC_BASE_URL` not https, demo settings on) |
| Google says `redirect_uri_mismatch` | The URI in Google (step 6) must equal `PUBLIC_BASE_URL` + `/api/auth/google/callback` exactly |
| Google says *access blocked / app is being tested* | Add the account as a test user (step 6.3) |
| Signed in but not an admin | `ADMIN_EMAILS` applies only at that account's first Google sign-in; an existing admin can promote it on the admin page |
| 502 Bad Gateway for a few seconds | The API is restarting (deploy); Caddy retries for 15 s |
| Upload refused | Files are limited to 5 MB (`MAX_UPLOAD_BYTES`) |
