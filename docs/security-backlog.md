# Security & hardening backlog

A living list of known vulnerabilities, risks, and "tackle later" items surfaced
during development. Keep it updated as items are found or resolved — move things from
**Open** to **Resolved** rather than deleting them, so there's a record.

**Severity:** 🔴 high · 🟠 medium · 🟡 low
**Status:** `open` · `accepted` (known, deliberately deferred) · `done`

_Last updated: 2026-07-02_

---

## Open

### 🟠 Unauthenticated data disclosure on `GET /api/instance`
- **Status:** `accepted` (fine for LAN-only; revisit before exposing to the internet)
- The login page is public, so this endpoint exposes server name, version, and live
  garden stats (water use today, active zones, avg moisture) to anyone who can reach it.
  Watering timestamps can hint at presence/occupancy.
- **Fix when needed:** gate the `stats` block behind auth (keep name/version public), or
  drop stats from the pre-auth page. See `backend/app/routers/instance.py`.

### 🟠 Login rate limit is per-edge, not per-client, behind Docker NAT
- **Status:** `open` (mitigated when fronted by a trusted proxy)
- nginx `limit_req` keys on `$binary_remote_addr`, but with Docker's published port that
  resolves to the gateway IP for all external clients — so the limit throttles total
  login rate rather than per-attacker. Still defeats basic brute-force.
- **Now:** `frontend/nginx.conf` enables `real_ip` (`set_real_ip_from 172.16.0.0/12` +
  `X-Forwarded-For`), so behind a trusted reverse proxy the real client IP is recovered for
  logs **and** rate limiting. Direct-to-port traffic still appears as the Docker gateway.
- **Still to do:** firewall port 80 so only the proxy can reach it (else `X-Forwarded-For`
  is forgeable), and narrow `set_real_ip_from` to the proxy's exact address.

### 🟠 No account lockout / backoff on repeated failures
- **Status:** `open`
- Protection today is IP-rate-limiting only (`frontend/nginx.conf`). A distributed
  attacker isn't slowed per-account.
- **Fix:** track failed attempts per user and add temporary lockout / exponential
  backoff in the `UserManager` (`backend/app/auth/users.py`).

### 🟡 Email verification not enforced
- **Status:** `accepted`
- `is_verified` exists but login uses `active=True`, not `verified=True`; the verify
  router isn't mounted. New users can log in unverified.
- **Fix:** mount the verify router + email transport and switch protection to
  `verified=True` if/when self-signup is opened up.

### 🟡 Seeded admin is not a fastapi-users superuser
- **Status:** `open`
- `role='admin'` is the app's own RBAC, but `is_superuser=false`, so the built-in
  user-management routes (`GET/PATCH/DELETE /api/users/{id}`) are inaccessible.
- **Fix:** decide whether app `role` or `is_superuser` governs those routes; set
  `is_superuser=true` for admins, or replace the fastapi-users user router with
  role-checked endpoints.

### 🟡 No TLS / HTTPS termination
- **Status:** `open` (required before any non-local deployment)
- Cookies are `Secure`-capable (`AUTH_COOKIE_SECURE`) but nothing terminates TLS yet.
- **Fix:** terminate HTTPS at nginx (or an upstream proxy) and set
  `AUTH_COOKIE_SECURE=true`.

### 🟡 No HSTS header
- **Status:** `open` (needs TLS first)
- CSP / X-Frame-Options / X-Content-Type-Options / Referrer-Policy are now set (see Resolved),
  but `Strict-Transport-Security` is intentionally not — it only makes sense once HTTPS terminates
  in front. Add it together with the TLS work.

### 🟡 Tokens stored in plaintext in the DB
- **Status:** `open`
- `invite.token` is stored raw (schema comment already flags: "consider storing a hash
  at hardening"). Anyone with DB read access can use pending invite links.
- **Fix:** store a hash of invite/reset tokens, compare on use. See `db/init/01_schema.sql`.

### 🟡 First visitor of a new install becomes the admin
- **Status:** `accepted`
- `POST /api/setup` is public while there are no accounts, so whoever opens a new server first owns
  it. It closes for good with the first account. The README says to do this before exposing the server.
- **Fix:** if installs ever start out public, require a one-time code printed in the backend log.

### 🟡 Default dev `POSTGRES_PASSWORD=changeme`
- **Status:** `accepted` (kept to match the initialized volume)
- **Fix:** rotate before any real deployment (requires a DB volume re-init, since the
  password is set at first init). See `.env` / `docker-compose.yml`.

### 🟡 CSRF relies solely on `SameSite=Lax`
- **Status:** `accepted`
- Adequate for same-origin + Lax cookies today, but no anti-CSRF token for
  state-changing requests.
- **Fix:** if cross-site contexts are ever introduced, add CSRF tokens.

### 🟡 `JWT_SECRET` provisioning for deploys
- **Status:** `open`
- `.env` is gitignored and never committed, so deploy environments must supply
  `JWT_SECRET` out-of-band (CI secret, host env, secrets manager). The app fails fast
  without it — make sure the pipeline provides it.

---

## Resolved

- 🟠 **Every new install had an admin with a publicly known password** and a known invite token —
  both moved to `db/dev/demo.sql`, which refuses to load once any account exists. New installs create
  their own admin at `/setup`. `done` 2026-12-22.
- 🟠 **Password reset could stall the server and flood a mailbox** — the email is sent from a
  worker thread (`backend/app/auth/users.py`), so a slow mail server no longer blocks sign-ins or
  reveals by its delay that an account exists. nginx limits `/api/auth/forgot-password` to 5 at
  once, then 1 per 12 s, with the same per-edge caveat as the login limit. `done` 2026-12-22.
- 🟡 **The API container ran as root** — it now runs as an unprivileged user, with a pinned `uv`
  version (`backend/Dockerfile`). `done` 2026-12-22.
- 🟡 **No automated tests for the auth flow** — pytest covers the backend and Vitest the route
  guard and ended sessions (`frontend/tests/`). The nginx limits are still checked by hand.
  `done` 2026-12-22.
- 🟠 **Postgres and the API were open to the local network** — both ports are now published on
  `127.0.0.1` only (`docker-compose.yml`), so port 8000 can't be used to skip the nginx login
  rate limit. Other apps reach the API through nginx at `/api`. `done` 2026-12-22.
- 🟠 **Trefle API key in error responses** — errors now carry only the HTTP status or error type
  (`backend/app/integrations/trefle.py`). `done` 2026-12-22.
- 🟠 **Last admin could delete their own account; gardens could lose their owner** —
  self-delete is refused for the last admin and for the only owner of a shared garden. Ownership
  can be transferred in Settings → Gardens. When an admin removes an owner, that admin takes over
  the garden. `done` 2026-12-22.
- 🟡 **Any garden owner could rename the server** — now app admins only. `done` 2026-12-22.
- 🟡 **`fetchMe` masked server errors as "logged out"** — only a 401 signs the user out; other
  failures show a message. `done` 2026-12-22.
- 🟠 **Password reset was a dead end** — `UserManager.on_after_forgot_password`
  (`backend/app/auth/users.py`) now emails the reset link via `send_or_raise` (failures are
  logged, never raised, so a bad SMTP config can't leak account existence through a 500).
  `/forgot-password` and `/reset-password` are fastapi-users' stock router (mounted in
  `backend/app/app.py`); the seeded dev admin email was changed to `admin@waterthingy.dev` so
  it passes stock `EmailStr` validation (`.local`/`.test` are reserved TLDs `EmailStr`
  rejects). New pages `/forgot-password` and `/reset-password` (`frontend/src/views/`),
  sharing the login page's chrome via a new `LoginShell.vue` component; the "Forgot
  password?" link on the login page now goes there instead of being a no-op. `done` 2026-07-02.
- 🟡 **Account self-delete leaves orphaned gardens** — both self-delete
  (`DELETE /api/auth/account`) and admin-initiated delete (`DELETE /api/admin/users/{id}`)
  now call `prune_orphaned_gardens()` (`backend/app/routers/_garden.py`) right after the
  cascade, deleting any garden left with zero members. `done` 2026-07-02.
- 🟡 **No HTTP security headers** — `frontend/nginx.conf` now sends `Content-Security-Policy`
  (scoped to self + Google Fonts + Open-Meteo + remote images), `X-Frame-Options: DENY`,
  `X-Content-Type-Options: nosniff`, and `Referrer-Policy` on the HTML responses. HSTS still
  pending TLS (kept open above). `done` 2026-06-29.
- 🔴 **`/api/users/me` 500 on `.local` emails** — `EmailStr` rejected the reserved TLD on
  output; widened `UserRead.email` to `str` (input still validated). `done` 2026-06-21.
- 🟠 **No login rate limiting** — nginx `limit_req` on `/api/auth/login`. `done` 2026-06-21.
- 🔴 **Forgeable tokens via default `JWT_SECRET`** — removed the dev fallback; app now
  fails fast if unset, secret provided via `.env`/compose. `done` 2026-06-21.
- 🟡 **"Remember me" non-functional** — custom login route now issues a 30-day persistent
  session when checked. `done` 2026-06-21.
