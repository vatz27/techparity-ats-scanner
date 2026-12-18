# TechParity AI – Audit Suite v2.0

ATS and technical resume audit platform. It scores a resume against a job description with a deterministic,
rule-based engine that understands **stack parity**: OpenShift earns partial credit for Kubernetes, ARM templates for Terraform, SPFx for React.

Built from `TechParity_AI_Audit_Suite_v2_SRS.docx`. One deliberate change from the baseline is that the SRS's own
"backend migration path" is already taken: the React stores call a FastAPI API instead of writing to localStorage.

## Run it

Needs Python 3.12+ and Node 18+.

```bash
./dev.sh          # installs on first run, then starts the API on :8000 and the web app on :5173
```

`dev.sh` sets `ENV=dev` and `SEED_DEMO_DATA=true`. Open http://localhost:5173 and click **Demo Admin**. Demo accounts
have no password: they are used through the dev sign-in (`DEV_LOGIN=true`, refused in production), or by signing in
with a Google account of the same email. Only a dev build (`npm run dev`) shows these accounts, and only when the API
reports demo mode; a production build (`npm run build`) doesn't contain them at all:

| Email | Role | State |
|---|---|---|
| alex.engineer@example.com | Administrator | Active, owns the seeded audit (v1.0–v1.2) |
| sarah@cyber.io | Standard user | Active, no audits |
| j.doe@enterprise.com | Standard user | Inactive until an admin activates it |

To run the two halves separately:

```bash
cd backend && python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
ENV=dev .venv/bin/alembic upgrade head
ENV=dev SECRET_KEY=change-me .venv/bin/uvicorn app.main:app --reload --port 8000

cd frontend && npm install && npm run dev
```

## Architecture

```
frontend/  React 18 + TypeScript + Vite 5 (pinned) + Tailwind 3 + shadcn-style UI + Recharts + Zustand
  src/store/auth.ts, audits.ts   the only code that talks to the API about sessions, users and audits (NFR-MAINT-01)
  src/lib/api.ts                 typed fetch client; ends the session on 401 / deactivated account
  src/lib/export.ts              report as TXT, Word (.doc) and print-to-PDF (Resume health included); resume of any
                                 version as .txt or ATS-safe .docx; changes vs v1.0; cover letter as .txt / .docx
  src/lib/docx.ts                minimal .docx writer: one column, Calibri, headings and bullets, no library
  src/lib/checkin.ts             Skill Check-in: which gaps to ask about, the bullet template, the edits it sends
  src/lib/progress.ts            Before -> Now: per-category change between two versions, and its export sections
  src/lib/triage.ts              Apply-or-Skip Triage: 2-at-a-time runner, ranking, common gaps, CSV
  src/lib/truthguard.ts          Truth Guard's Remove line: the edit that cuts a listed-but-not-shown skill from its line
  src/lib/demo.ts                demo accounts, in dev builds only
  src/pages/                     Home, Login, Register, NewAudit, Dashboard, Report, Triage, TechSearch, AdminUsers, Srs

backend/   FastAPI + SQLAlchemy 2 + SQLite (Postgres via DATABASE_URL)
  app/engine/techkb.py           technology dictionary: names, aliases, parity links, modern equivalents
  app/engine/scan.py             deterministic scan: per-requirement scores, gaps, competencies, seniority
  app/engine/merge.py            Auto-Merge
  app/engine/truth.py            Truth Guard: skills listed but not shown in a role, repeats, lines copied from the JD
  app/engine/bridge.py           Parity Bridge: rewording that names the JD term next to an equivalent tool
  app/engine/edits.py            line edits to a resume (replace_line, insert_after_line), refused when the line has changed
  app/engine/verdict.py          Apply-or-Skip Triage: Apply now, Tailor first, Stretch or Skip, with the rule that fired
  app/engine/categories.py       Category Scorecard: each requirement's category, weights summing to 100, biggest gap
  app/engine/gain.py             Skill Check-in's estimate: overall and category gain if a gap were met
  app/engine/skills_line.py      the only change a Check-in may make to an existing line: answered terms on a skills line
  app/engine/health.py           Resume health: file layout (at upload), contact, headings, dates, title, bullet strength
  app/engine/cover_letter.py     cover letter draft: templates around resume lines that prove met or equivalent must-haves
  app/parsing.py                 text from .pdf / .docx / .txt / .md uploads
  app/routers/                   auth, audits, admin, kb + file text, triage
```

### Features

1. **Two-Lens Evidence Map**: two scores side by side, the Keyword ATS view (literal wording) and the Recruiter view
   (requirements actually met, equivalents included). Every requirement links to the resume line that proves it.
2. **Truth Guard**: flags skills listed but never shown in a role, keywords repeated too often and lines copied from
   the job ad. A listed-but-not-shown skill gets **Back it up** (opens Skill Check-in) or **Remove line**, which cuts
   that skill from the flagged line, or deletes the line if it held nothing else, as a new version.
3. **Skill Check-in**: "Have you done this?" for each gap, largest estimated gain first ("+6 overall · Frontend
   40 → 62"), grouped by category. Yes or Some writes one bullet in your words under the role you pick (verb chips, a
   nudge to add a real number; a Some reads "Hands-on with X while ...") and adds the JD term to your skills line.
   No marks a genuine gap; if the resume still lists that skill, the report says so and offers Remove line.
4. **Parity Bridge**: rewords an equivalent's line ("OpenShift (comparable to Kubernetes)") so a keyword ATS finds the
   job's term, only where the Tech KB or a shared O\*NET category backs the equivalence.
5. **Apply-or-Skip Triage**: up to 20 job descriptions against one resume, each with a verdict (Apply now, Tailor
   first, Stretch, Skip) and the rule that fired, plus the must-haves missing from most of them. Nothing is saved.
6. **Category Scorecard and progress**: the overall match up top with "ATS view · Recruiter view", a Category |
   Weight | Score | Notes table with the **Biggest hidden gap** (the category losing the most weighted credit, if it
   scores under 60), and after any change (Auto-Merge, Check-in, Bridge) "Overall 68% → 84% (+16)" with a per-category
   Before | Now | Change table. Versions saved before categories still show their scores and the old competency card.
7. **Resume health**: advice only, never a score. Parse check (tables, columns, text boxes, images, header/footer,
   icons and font size from an uploaded PDF or DOCX; contact details, headings, dates and length from the text), job
   title match against your headline and role titles, and bullet strength (numbers, weak openers, buzzwords, repeated
   verbs, length). It never suggests a title or skill you haven't confirmed.
8. **Years of experience match**: see below.
9. **Talent Match (employers)**: see below.

### What changed: years are judged on relevant and skill years

Years requirements used to be compared with total dated experience. They are now judged on **relevant** years
("7+ years overall") or on **years with that skill** ("5+ years Java"). A resume with long but unrelated
experience, or a skill that is only listed, can now score lower on those requirements than before, and some saved
reports will show a different score after a rescan. Versions saved earlier keep the score they were given.

### Years of experience match

Every scan engine writes `metrics.experience`: total years (internships counted separately), relevant years (roles
in this job's field), the years the JD requires, and one line per years requirement with what it was judged on
(`relevant` or `skill`), the years found, the last time a skill was used, and whether it is only listed.

- **Meets**: have >= required - 0.25 years. **Exceeds**: have >= required + 2. Otherwise **Short**, with `short_by`
  rounded up to the half year.
- Short means partial credit, never an automatic reject. Gaps between roles are shown neutrally and never penalised.
- The report and Talent Match show total / relevant / required side by side, plus a per-skill years table.
  The public page `/how-we-score` explains the rules in plain words.

### Talent Match (employers)

For recruiter accounts and admins (an admin turns on **Is recruiter** in User management). The navbar gets a
**For job seekers | For employers** switch; employer mode lives under `/hire` (rank) and `/hire/candidates` (pool).

- Upload up to 20 resumes at a time that you obtained for recruiting (a consent checkbox is required), then rank
  up to 200 of them against one job description. Each run counts as one scan. Every score links to the resume line
  behind it, with total / relevant / required years and matched and missing skills.
- JD quality review flags vague, inflated or biased requirements before ranking.
- CSV export of the ranked list.
- Fairness: no auto-reject (labels are Strong, Good, Stretch, Low; every candidate stays visible). The score never
  uses name, gender, age, photo, location, graduation year or college. Blind mode is on by default ("Candidate #id"
  until shortlisted). Uploaded resumes are deleted after `TALENT_RETENTION_DAYS` (default 180), checked on access.
- Not in v1: scraping, LinkedIn or Naukri fetching, GitHub or PDL sourcing, outreach email.
- Scores are advisory. A person makes every hiring decision.

### Scan engines

| Engine | `SCAN_ENGINE` | Cost / scan | Speed | Fields |
|---|---|---|---|---|
| **Local semantic (default)** | `semantic` | $0 | ~50–200 ms | any |
| Claude | `claude` (needs `ANTHROPIC_API_KEY`) | ~$0.10 (Opus 5.5), ~$0.004 (Haiku 5.5) | ~40 s | any |
| Local + Claude second look | `semantic` with `AI_SECOND_LOOK=true` and `ANTHROPIC_API_KEY` | ~$0.0001 (Haiku 5.5) | ~1.3 s | any |
| Rule engine | `rules` | $0 | ~3 ms | tech only |

Fallback order: Claude → local semantic → rules. The report says which engine ran and why.

**Local semantic engine** (`app/engine/semantic/`), open source and offline after the first download:

1. The JD is split into requirements. Section headings decide must-have vs nice-to-have. Named terms are found
   with the tech dictionary, O\*NET's 8,700 named tools, acronyms and product names (OpenCV, BambooHR).
2. Named terms are matched literally, with a negation check ("no Kubernetes experience" = missing). If not found:
   - a tech parity link (OpenShift ~ Kubernetes) or another tool in the same O\*NET category (Cerner ~ Epic)
     counts as **equivalent**;
   - a sibling of a specific item (HIPAA vs SOC 2) is equivalent, and the umbrella word ("compliance") is only partial.
3. Descriptive requirements, and terms that aren't named in the resume, are matched by meaning against every resume
   line with **bge-small-en-v1.5** embeddings (MIT licence, 64 MB, CPU via fastembed/ONNX). Matching also gives
   a bonus for shared words. A glossary expands acronyms first (EMR → electronic medical record), so EMR counts for EHR.
4. Years come from the dated roles. Degrees and certifications have their own checks.
5. Domain fit compares the whole JD with the whole resume: ≥ 0.69 same, ≥ 0.60 adjacent, otherwise different.
   That caps the overall score at 75 (adjacent) or 35 (different).
6. Scores use the same code as the Claude engine (`app/engine/assess.py`).
7. Truth Guard flags what a recruiter would question: a skill named only in the skills list or summary, a keyword
   used more than 5 times, 3+ lines copied from the JD, and Auto-Merge's block. A resume with no role or project
   at all is capped at 50; no other flag changes the score. The block itself counts in the ATS view only: its keywords
   stay missing requirements until a role shows them, and Auto-Merge never changes the saved resume.
8. Parity Bridge suggests rewording an equivalent's line, e.g. `Managed OpenShift (comparable to Kubernetes) clusters`,
   only when a Tech KB parity link or a shared specific O\*NET category backs it, never for matches by meaning.
   Accepting one replaces just that line and rescans. The eval checks that every bridge has that backing.
9. Skill Check-in asks "Have you done this?" for each missing or partial named term and each skill listed but not
   shown in a role (at most 10, must-haves first). Yes or Some plus what you did becomes one bullet in your words,
   always naming the JD term, inserted at the end of the role you pick; then it rescans. No marks a genuine gap that
   is never asked again. The API refuses a Check-in bullet without a saved Yes or Some, and refuses any change to an
   existing line other than appending answered requirements' JD terms to a skills line. Auto-Merge is still offered.
10. Apply-or-Skip Triage (`/triage`) scans up to 20 JDs against one resume, two at a time, and saves nothing. Skip: a
   different field, or a missing must-have that is years, a degree or a certification. Apply now: Recruiter view 70+
   and no must-have missing. Tailor first: same field and every must-have gap is a named term or one the ATS can't
   see. Otherwise Stretch. Each verdict comes with a line naming the rule. `evals/load.py` load-tests it.

Data: O\*NET 31.0 (U.S. Department of Labor, CC BY 4.0) and the model are downloaded on first start into
`backend/data/onet/` and `backend/.cache/`. Neither is committed. On Linux servers, install a system word list
(e.g. the `wamerican` package) so generic O\*NET entries are filtered as well as they are on macOS.

**Claude scan** (`app/ai/`): Claude extracts requirements and rates each one with a verbatim resume quote. Code
rejects quotes that aren't in the resume, computes the scores, and caches results.

### Accuracy eval

`backend/evals/` holds 15 labelled resume/JD cases (61 checks) with synthetic people, including traps:
cross-domain, negation, equivalent tools and prompt injection. 9 are **dev** cases; the local engine was tuned on
them. 6 are **held-out** cases, written afterwards and never tuned on. Those give the honest number.

```bash
cd backend && .venv/bin/python -m evals.run_eval --engine semantic --split holdout   # free
cd backend && .venv/bin/python -m evals.run_eval --engine claude                     # calls the API, costs money
```

Results on 23 Nov 2026:

| Engine | Dev checks | **Held-out checks** | Domain fit | Cost / scan |
|---|---|---|---|---|
| Local semantic | 100% (36/36) | **96% (24/25)** | 100% | $0 |
| Claude Opus 5.5, effort high | 97.2% | not run | 100% | ~$0.10 |
| Claude Haiku 5.5, effort medium | 78.6% (6 cases) | not run | 100% | ~$0.004 |

These are small samples. A 99.9% claim would need roughly 1,000+ recruiter-labelled checks.

The labels were written by a developer; have a recruiter review them before treating the numbers as ground truth.

### Rule engine scoring

All scores are 0–100 and the same input always gives the same result.

- **Keyword exactness**: share of the job's technologies named in the resume, by name or alias (`K8s` counts as Kubernetes).
- **Stack parity**: the same, but an equivalent technology earns 60% credit.
- **Seniority**: leadership verbs, quantified results, team size, and ownership of SLAs or budgets.
- **Overall**: 0.6 × parity + 0.2 × exactness + 0.2 × seniority.

To cover a new technology, add one `_t(...)` line to `techkb.py`. Scans and Tech Search pick it up with no UI change (FR-SCAN-03).

### Security

- There are no passwords: sign-in is Google only. A Google account is linked to an existing account by its verified
  email, so an admin can invite someone ahead of time by email. Old password hashes are cleared at startup.
- Sessions are server-side rows behind an httpOnly `tp_session` cookie (7 days by default). Signing out deletes the
  row; deactivating or deleting an account deletes all of its sessions.
- Role and account status are checked by the API on every request, so deactivating a user cuts off sessions that are already open.
- An audit is visible only to its owner, admins included: anyone else gets 404, and there is no all-users listing.
  Admins manage accounts, not resumes.
- Resume edits are checked on the server: a Parity Bridge edit must be one of the latest scan's suggested rewordings
  exactly, a Check-in bullet needs a saved Yes or Some answer, and a Truth Guard edit may only remove a flagged skill
  from its line. Anything else is refused with 422.
- Any `ENV` other than `dev`, `development`, `local` or `test` (unset included) is treated as production: the API
  refuses to start without a 32+ character `SECRET_KEY`, with `SEED_DEMO_DATA`, `DEV_LOGIN` or `GOOGLE_DISCOVERY_URL`
  set, or without an `https://` `PUBLIC_BASE_URL`, and serves no `/docs`.
- `ADMIN_EMAILS` makes an account an admin at each Google sign-in whose email Google has verified, so an address added
  later still counts. Startup doesn't promote anyone, so an unverified holder of the address gets nothing. To take admin
  away from one of these addresses, remove it from `ADMIN_EMAILS` first.
- Google sign-in is rate limited per IP; scans, uploads and triage have per-user daily quotas (see Configuration).
- Uploads are capped at 5 MB, and resume / JD text at 60,000 characters.

### Google sign-in

The API runs the OpenID Connect authorization-code flow itself (`backend/app/sso/`, `app/routers/sso.py`), with PKCE
(S256), `state` and `nonce`. The attempt is kept for 10 minutes in a signed, httpOnly `tp_oauth` cookie scoped to
`/api/auth`. The ID token's signature (Google's published keys, cached for an hour and refetched for an unknown key
id), issuer, audience, expiry and nonce are checked, and the email must be verified by Google. The user is then
found by their Google account id, else linked to an existing account with the same email, else created with a free
trial. Name and picture come from Google; a name the user has edited is never overwritten.

Failures send the browser to `/login?error=<code>`: `cancelled` (declined on Google's screen), `unverified_email`,
`inactive`, `not_configured` (no client id/secret) or `failed` (anything else; the reason is in the API log).

To set it up, in the [Google Cloud console](https://console.cloud.google.com/):

1. **Google Auth Platform → Branding / Audience** (the OAuth consent screen): app name, support email, and the
   scopes `openid`, `.../auth/userinfo.email` and `.../auth/userinfo.profile` (no sensitive scopes, so no review).
   While the app is in *Testing*, only the listed test users can sign in; publish it for everyone.
2. **Clients → Create client → Web application**. Authorized redirect URI: `{PUBLIC_BASE_URL}/api/auth/google/callback`,
   e.g. `http://localhost:5173/api/auth/google/callback` locally (the Vite proxy forwards `/api` to the API) and
   `https://<your domain>/api/auth/google/callback` in production. No JavaScript origin is needed.
3. Put the client id and secret in `backend/.env` as `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET`, and restart.

Google can't be scripted, so local QA and end-to-end tests sign in with `POST /api/auth/dev/login` (`DEV_LOGIN=true`
in a dev `ENV` only), or point `GOOGLE_DISCOVERY_URL` at a fake OpenID provider. Another OpenID Connect provider
(Microsoft, LinkedIn) is one settings block plus one entry in `app/sso/providers.py`.

## API

| Method | Path | Who |
|---|---|---|
| GET | `/api/auth/plans` | anyone |
| GET / PUT | `/api/auth/me` (PUT changes name, target role and phone; the email comes from Google) | signed in |
| POST | `/api/auth/logout` (ends this browser's session, clears the cookie) | anyone |
| GET | `/api/auth/providers` (`providers`: `id`, `name`, `login_url` of each configured provider; `dev_login`) | anyone |
| GET | `/api/auth/{provider}/login?next=/path` (302 to the provider; `next` must be a same-site path, default `/dashboard`) | anyone |
| GET | `/api/auth/{provider}/callback` (302 to `next`, or `/profile?welcome=1` for a new account, with the session cookie; or `/login?error=<code>`) | the provider |
| POST | `/api/auth/dev/login` (`email`, optional `name`; 200 `{created}` with the session cookie, `created` true for a new account. 404 unless `DEV_LOGIN=true` in dev) | anyone, dev only |
| GET | `/api/health` (engine in use, `demo_mode`) | anyone |
| GET | `/api/audits` (your own audits only) | signed in |
| POST | `/api/audits` (scan as v1.0; counts against `DAILY_SCAN_QUOTA`; optional `file_check` from the upload, for Resume health) | signed in |
| GET / DELETE | `/api/audits/{id}` | owner |
| POST | `/api/audits/{id}/auto-merge`, `/api/audits/{id}/rescan` (new version; scan quota) | owner |
| POST | `/api/audits/{id}/edits` (up to 20 line edits as a new version; scan quota; 409 if a line changed). `source`: `bridge` (a suggested `replace_line` only), `checkin` (needs a saved Yes or Some), `truthguard` (removes a flagged skill from its line; empty `text` deletes the line) | owner |
| GET | `/api/audits/{id}/versions/{label}/cover-letter` (draft from the saved scan: quotes only resume lines that prove a met or equivalent requirement, never a missing one, a No answer or a Truth Guard flag; no scan, no quota) | owner |
| PUT | `/api/audits/{id}/answers` (Skill Check-in answers: yes, some or no per requirement; no new version) | owner |
| POST | `/api/triage/scan` (one JD against `resume_text` or `audit_id` + `version_label`; saves nothing; `DAILY_TRIAGE_QUOTA`) | signed in |
| POST | `/api/files/text` (multipart `file`; counts against `DAILY_UPLOAD_QUOTA`; returns the text and the file's layout checks as `file_check`) | signed in |
| GET / PATCH | `/api/admin/users`, `/api/admin/users/{id}` (PATCH can't change the email once a Google sign-in is linked: 409) | admin |
| POST | `/api/admin/users` (invite by email, no password; linked at their first Google sign-in) | admin |
| DELETE | `/api/admin/users/{id}` (not an admin account) | admin |
| GET / POST / PATCH / DELETE | `/api/talent/pool`, `/api/talent/pool/upload`, `/api/talent/pool/{id}` (data scoped to the owner) | recruiter or admin |
| POST | `/api/talent/match`, `/api/talent/candidates/{id}/detail`, `/api/talent/jd-review` | recruiter or admin |

Each version's `metrics` carries `categories` (scorecard rows: `name`, `weight_pct`, `score`, `present`, `partial`,
`missing`, `must_missing`, `biggest_gap`; not on rule-engine scans), `gaps` (Check-in estimates: `gain_overall`,
`category_before`, `category_after`), `health` (`checks`, `title_match`, `bullets`, `file_checked`) and, after an
upload, `file_check`. Versions saved before these fields have none of them, and the report handles that.

Interactive docs (dev only): http://127.0.0.1:8000/docs

## Tests

```bash
cd backend && .venv/bin/pytest && .venv/bin/ruff check .     # engine, auth/RBAC, audits, uploads, 200 ms perf budget
cd frontend && npm run typecheck && npm test && npm run build
```

## Configuration (backend environment)

| Variable | Default | Notes |
|---|---|---|
| `ENV` | `production` | `dev`, `development`, `local` or `test` for local use. Anything else gets the production checks (see Security) |
| `SCAN_ENGINE` | `semantic` | `semantic`, `claude` or `rules` |
| `ANTHROPIC_API_KEY` | none | Needed only for `SCAN_ENGINE=claude`. Put it in `backend/.env` (see `.env.example`) |
| `AI_MODEL` / `AI_EFFORT` | `claude-haiku-5-5` / `medium` | |
| `AI_SECOND_LOOK` | `false` | Claude checks only the scan lines the local engine is unsure about. Names and contact details are not sent |
| `AI_TIMEOUT_SECONDS` | `180` | |
| `SECRET_KEY` | random per process in dev | Required, 32+ characters, outside dev. Signs the short-lived Google sign-in attempt cookie (sessions are stored server-side) |
| `SESSION_TTL_HOURS` | `168` | How long a sign-in lasts (the `tp_session` cookie and its server-side row) |
| `DATABASE_URL` | `sqlite:///./techparity.db` | e.g. `postgresql+psycopg://user:pass@host/db` (install the driver) |
| `CORS_ORIGINS` | `http://localhost:5173,…` | comma-separated |
| `SEED_DEMO_DATA` | `false` | `true` seeds the demo accounts (no password) into an empty database. Dev only: refused in production |
| `MAX_UPLOAD_BYTES` / `MAX_TEXT_CHARS` | `5242880` / `60000` | |
| `SSO_ATTEMPTS_PER_MINUTE` | `20` | Google sign-in start and callback requests, per client IP |
| `PUBLIC_BASE_URL` | `http://localhost:5173` | Where people open the app (scheme + host). The Google redirect URI is this + `/api/auth/google/callback`. Must be `https://` in production |
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` | none | Google sign-in appears only when both are set. Put them in `backend/.env` |
| `ADMIN_EMAILS` | none | comma-separated; made admins at every verified Google sign-in (see Security) |
| `DEV_LOGIN` | `false` | `true` turns on `POST /api/auth/dev/login` in a dev `ENV`. Refused in production |
| `GOOGLE_DISCOVERY_URL` | Google's | Tests only: another OpenID provider's discovery document. Refused in production |
| `DAILY_SCAN_QUOTA` | `30` | per user per UTC day: new audits, rescans, Auto-Merge and edits |
| `DAILY_UPLOAD_QUOTA` | `40` | per user per UTC day |
| `DAILY_TALENT_UPLOAD_QUOTA` | `100` | files uploaded to the candidate pool, per employer per UTC day |
| `DAILY_TRIAGE_QUOTA` | `60` | per user per UTC day, one per job description |
| `MAX_VERSIONS_PER_AUDIT` | `50` | then the API asks you to start a new audit |
| `AI_CACHE_MAX_AGE_DAYS` | `30` | the daily cleanup deletes cached Claude results older than this |
| `CLEANUP_INTERVAL_HOURS` | `24` | how often the API runs the cleanup (expired sessions and talent resumes, old Claude results); `0` turns it off, e.g. to run `python -m app.cleanup` from cron instead |

## Database schema (Alembic)

The schema is built and changed only by the migrations in `backend/migrations` (Alembic). The API never changes it:
at startup it checks the database is at the newest migration and refuses to start otherwise. So upgrading is a deploy
step, run before the new code starts:

```bash
cd backend
sqlite3 techparity.db ".backup techparity-$(date +%Y%m%d-%H%M).db"   # or pg_dump: always back up first
.venv/bin/alembic upgrade head
```

`dev.sh` and `e2e/run_e2e.sh` run `alembic upgrade head` themselves. To change the schema, edit `app/models.py`, then
`alembic revision -m "what changes"` and write the upgrade (`--autogenerate` drafts it; read it before trusting it).
On SQLite the migrations run in batch mode with foreign keys off (dropping a parent table would otherwise cascade);
`PRAGMA foreign_key_check` must be clean afterwards. The tests build their schema with `create_all` for speed and
`tests/test_migrations.py` checks the migrations build the same one.

The API connects to SQLite with `PRAGMA foreign_keys=ON` (so `ON DELETE CASCADE` / `SET NULL` really run),
`journal_mode=WAL` and a 5 s `busy_timeout`. With WAL, copy the database with `sqlite3 … ".backup …"`, not `cp`.

## Deployment

`deploy/` holds a production kit for one Linux server (arm64 or amd64), aimed at an Oracle Cloud Always Free Ampere
A1 VM with a DuckDNS name. [`deploy/DEPLOY.md`](deploy/DEPLOY.md) is the step-by-step guide, from creating the account
to backups, updates and rollback.

| File | What it is |
|---|---|
| `backend/Dockerfile` | API image: Python 3.12 slim, non-root, the embedding model and O*NET data baked in, uvicorn (1 worker, proxy headers) |
| `backend/docker-entrypoint.sh` | Copies the database if a migration is pending, runs `alembic upgrade head`, then starts the server |
| `deploy/web.Dockerfile` | Builds the frontend with Node and serves `dist/` from Caddy |
| `deploy/Caddyfile` | Automatic HTTPS, SPA fallback, `/api/*` proxy, security headers and CSP, compression, caching |
| `deploy/docker-compose.yml` | The `api` and `web` services, volumes for the database and certificates, memory limits |
| `deploy/.env.example` | Every production setting, commented. Copy to `deploy/.env` (gitignored) |
| `deploy/setup-server.sh` | One-time server setup on Ubuntu: Docker, firewall, security updates, fail2ban, backup timer, start |
| `deploy/backup.sh`, `deploy/restore.sh` | Nightly online SQLite backup (14 days kept, optional rclone copy) and a checked restore with `--dry-run` |

```bash
cd deploy && cp .env.example .env    # fill it in
docker compose up -d --build          # migrations run automatically when the api container starts
```

The images are built on the server. Moving to a bigger VM or a real domain changes only `deploy/.env` and DNS.

## Before production

- Run `alembic upgrade head` (after a backup) as a deploy step before starting the new API; see Database schema.
- Serve `frontend/dist` and the API behind one origin with HTTPS.
- Behind a reverse proxy, run uvicorn with `--proxy-headers --forwarded-allow-ips=<proxy ip>`. Otherwise every
  request appears to come from the proxy and the per-IP sign-in limit applies to everyone at once.
- Rate limits and quotas are counted in process memory: per worker, and reset on restart. Run one worker, or move the
  counters to a database table (or Redis) before scaling out.
- Set `ENV=production`, a 32+ character `SECRET_KEY` and an `https://` `PUBLIC_BASE_URL`; the API refuses to start
  with `SEED_DEMO_DATA`, `DEV_LOGIN` or `GOOGLE_DISCOVERY_URL` set.
- Add the production redirect URI (`https://<domain>/api/auth/google/callback`) to the Google client and publish the
  consent screen.
