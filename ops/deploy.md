# Deploy runbook — from a fresh server to a padlocked domain

Everything here is ordered and copy-pasteable. Steps marked **[you]** need an
account, a domain or a payment method that only the business owner has.

## 0. What you need first — [you]

- [ ] A domain (e.g. `taxpilot.in`) with DNS access.
- [ ] A Linux server: 2 vCPU / 4 GB RAM / 40 GB SSD is comfortable. Any of
      DigitalOcean, Hetzner, AWS Lightsail, or a managed Postgres + app platform.
- [ ] Docker Engine 24+ and the compose plugin on the server.
- [ ] An email address for Let's Encrypt notifications (`ACME_EMAIL`).

## 1. DNS — [you]

| Type | Name | Value | TTL |
|------|------|-------|-----|
| A | `@` | `<server IPv4>` | 300 |
| A | `www` | `<server IPv4>` | 300 |
| AAAA | `@` | `<server IPv6>` (if you have one) | 300 |

Verify before continuing — certbot will fail while DNS is wrong:

```bash
dig +short A taxpilot.in
dig +short A www.taxpilot.in
```

## 2. Get the code and configure

```bash
git clone <your repo> /opt/taxpilot && cd /opt/taxpilot
cp .env.example .env

# Generate the two secrets — never reuse these from a tutorial
python3 - <<'PY'
import secrets
from cryptography.fernet import Fernet
print("SECRET_KEY=" + secrets.token_urlsafe(48))
print("FIELD_ENCRYPTION_KEY=" + Fernet.generate_key().decode())
PY
```

Edit `.env` and set at minimum:

```ini
ENV=production
DOMAIN=taxpilot.in
POSTGRES_PASSWORD=<long random>
SECRET_KEY=<from above>
FIELD_ENCRYPTION_KEY=<from above>
GEMINI_API_KEY=<your key, or leave blank to ship the honest "not configured" state>
ACME_EMAIL=you@taxpilot.in
CONTACT_NOTIFY_EMAIL=hello@taxpilot.in
```

> `ENV=production` makes the API refuse to start with a development
> `SECRET_KEY`. That refusal is the feature.

## 3. First certificate, then the stack

```bash
# nginx needs :80 for the ACME challenge, so bring up the proxy alone first
docker compose up -d proxy
docker compose run --rm certbot
docker compose up -d --build
```

## 4. Prove it is up

```bash
curl -s https://taxpilot.in/api/meta/health | jq
# {"status":"ok","database":"ok","database_engine":"postgresql", ...}

curl -sI https://taxpilot.in | head -20      # look for: HTTP/2 200 and HSTS
```

Open the site: the padlock, `https://` and no mixed-content warnings in the
console are the acceptance test for this step.

## 5. Seed / first admin

```bash
docker compose exec app python -m app.seed     # creates the demo workspace
```
Then register a real account at `/login` → **Create one**. The demo account is
separate and can be deleted later (`DELETE FROM users WHERE email='demo@taxpilot.ai';`).

## 6. Backups

```bash
# on the host, once
sudo mkdir -p /var/backups/taxpilot && sudo chown postgres:postgres /var/backups/taxpilot

# cron: 02:15 daily
echo '15 2 * * * postgres PGPASSWORD=$POSTGRES_PASSWORD BACKUP_DIR=/var/backups/taxpilot /opt/taxpilot/ops/backup/backup.sh >> /var/log/taxpilot-backup.log 2>&1' \
  | sudo tee /etc/cron.d/taxpilot-backup
```

Restore drill (run it once a quarter — a backup you have never restored is a
hope, not a backup):

```bash
PGPASSWORD=$POSTGRES_PASSWORD /opt/taxpilot/ops/backup/restore.sh /var/backups/taxpilot/daily/<file>.dump
```

## 7. Renewal

Let's Encrypt certificates last 90 days. A daily attempt at renewal is
harmless and catches expiries early:

```bash
echo '30 3 * * * root cd /opt/taxpilot && docker compose run --rm certbot && docker compose exec proxy nginx -s reload' \
  | sudo tee /etc/cron.d/taxpilot-certbot
```

## 8. Updating the app

```bash
cd /opt/taxpilot && git pull
docker compose up -d --build      # migrations run at container start
docker compose exec app alembic upgrade head   # explicit, for the paranoid
```

## 9. Rollback

```bash
git checkout <previous tag>
docker compose up -d --build
# Database migrations are forward-only; restore from the pre-deploy dump when a
# migration has to be undone:
PGPASSWORD=$POSTGRES_PASSWORD ops/backup/restore.sh <dump> --into-existing
```

## 10. Health monitoring

Point any uptime monitor at `https://taxpilot.in/api/meta/health` and alert on
non-200 **or** on `"status": "degraded"`. That endpoint checks the database
connection, not just that the process is alive.

## 11. Things that are deliberately not automated

| Item | Why |
|------|-----|
| Live Stripe charges | Needs your Stripe account, KYC and a deliberate switch. The app ships `STRIPE_MODE=off`. |
| Outbound email (SMTP) | Needs your provider's relay credentials. Contacts are stored regardless. |
| Managed-DB snapshots | Provider-specific; enable in their console (see `docs/launch-report.md`). |
| Domain + DNS | Your registrar. |
