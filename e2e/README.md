# Google sign-in end-to-end tests

A fake Google (OpenID Connect provider) plus a browser run of the sign-in flows, on their own ports and a throwaway
database. The dev servers (8000 / 5173), `backend/.env`'s values and `backend/techparity.db` are never touched.

| File | What it is |
| --- | --- |
| `fake_idp.py` | OIDC provider on 127.0.0.1:9100: discovery, `/authorize` account picker, `/token` (client secret, single-use 60 s codes, PKCE S256), `/jwks`, `/userinfo`, and a `/_control` API to make tokens misbehave. Stdlib + PyJWT + cryptography. |
| `check_fake_idp.py` | Self-check of the fake IdP over HTTP (happy path verified against `/jwks`, client/PKCE/redirect errors, cancel, every attack mode). |
| `run_e2e.sh` | Starts the IdP, an e2e backend on 8001 and Vite on 5174, runs the self-check and the browser scenarios, stops everything on exit. |
| `sso.e2e.mjs` | Playwright scenarios a–i (below). Uses the Playwright install in `~/workingfile/playwright-automation`. |

## Run

```bash
e2e/run_e2e.sh                         # everything
E2E_ONLY=a,h e2e/run_e2e.sh            # some scenarios
E2E_OUT=/some/dir e2e/run_e2e.sh       # screenshots, results.json and logs/ (default $TMPDIR/techparity-sso-e2e)
E2E_HEADED=1 E2E_KEEP_TMP=1 e2e/run_e2e.sh   # watch the browser; keep the temp sqlite database
```

Needs `backend/.venv` (with PyJWT and cryptography), `frontend/node_modules`, node at `/opt/homebrew/bin/node` (or
`NODE=...`), and ports 9100, 8001 and 5174 free. The script refuses to start if any is taken.

The e2e backend gets every setting explicitly (`ENV=dev`, sqlite in a temp dir, random 48-char `SECRET_KEY`,
`SEED_DEMO_DATA=false`, `GOOGLE_CLIENT_ID=e2e-client`, `GOOGLE_CLIENT_SECRET=e2e-secret`,
`GOOGLE_DISCOVERY_URL` → the fake IdP, `PUBLIC_BASE_URL=http://localhost:5174`, `ADMIN_EMAILS=admin@example.com`,
`DEV_LOGIN=false`, `SCAN_ENGINE=rules`, empty `ANTHROPIC_API_KEY`). `app/config.py` loads `backend/.env` with
`override=False`, so these win over the file; the script prints the resulting settings and aborts if the database is
not the temp one.

## Fake IdP on its own

```bash
backend/.venv/bin/python e2e/fake_idp.py --port 9100        # --mode, --accounts accounts.json, --client-id ...
backend/.venv/bin/python e2e/check_fake_idp.py              # against the running IdP
curl -s localhost:9100/_control                             # mode + recorded authorize/token requests
curl -s -XPOST localhost:9100/_control -d '{"mode":"wrong_aud"}' -H 'content-type: application/json'
```

Accounts on the picker: `alice@`, `bob@`, `carol@`, `admin@` (all verified) and `unverified@example.com`
(`email_verified=false`), plus a free-form "Another account" form; "Cancel" redirects with `error=access_denied`.

Modes (they apply to the next token responses): `normal`, `wrong_aud`, `wrong_iss`, `bad_signature` (signed by a key
not in `/jwks`, same `kid`), `alg_none`, `expired`, `wrong_nonce`, `allow_replay` (codes stay valid after use, so only
the app's single-use state can stop a replayed callback).

## Scenarios

| | |
| --- | --- |
| a | New user: Login → Continue with Google → alice → `/profile?welcome=1`, sets a target role → dashboard. Checks the authorize parameters (code, S256 PKCE, scope, state, nonce, prompt), the token request (code_verifier, client secret, redirect_uri), `tp_session` HttpOnly + SameSite=Lax, not in `document.cookie`, no token in web storage. |
| b | Returning user: `/dashboard` while signed out → Google → back on `/dashboard`; `?next=/tech-search` too. |
| c | admin@ invites bob@ in Admin → Users, bob signs in with Google and gets the invited account (one row). |
| d | admin@ is admin on first sign-in (ADMIN_EMAILS); demoted by another admin, re-login keeps them demoted. |
| e | Cancel → `/login?error=cancelled`; unverified email → `/login?error=unverified_email`; no session, no user row. |
| f | Sign out: no cookie, `/api/auth/me` 401, back + refresh land on login, the old cookie is dead server-side. |
| g | Admin deactivates carol: her open session gets 401/403; signing in again → `/login?error=inactive`. |
| h | Tampered state, replayed code (other browser, same browser, provider allowing reuse), wrong aud, wrong iss, bad signature, alg none, expired, wrong nonce, missing code → `/login?error=failed` with no session; `next=` to another site stays on the app. |
| i | Cookie-carrying PUT/POST with `Origin: http://evil.example` or `null` → 403 (and nothing changes); same request from the app origin works; `/api/auth/dev/login` is off. |

Scenarios run in the order a, b, c, g, d, e, f, h, i, each in fresh browser contexts; each one creates what it needs
and puts back roles it changes, so `E2E_ONLY` works for any subset. Exit code is non-zero if any fails.
