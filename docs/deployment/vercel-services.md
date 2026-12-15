# Vercel backend deployment

This project deploys the FastAPI backend on Vercel Services (Beta). The existing Render
deployment remains an alternative.

The product interface is a separate Lovable application (production URL
`https://enterpriseai.sellinaxie.dev`, source synced to [SellinaXie/enterprise-ai-risk](https://github.com/SellinaXie/enterprise-ai-risk)) that calls this backend at
`https://enterprise-agentic-ai-platform-eight.vercel.app/backend/api/v1/*`. The earlier
Next.js frontend in `frontend/` was archived on 2026-12-14; its last version is on the branch
`archive/nextjs-frontend`.

## Project settings

- Use the repository root as the Vercel Root Directory.
- Select the Services framework. Build/install commands belong to the service in root `vercel.json`.
- Backend: repository root, FastAPI, ASGI entrypoint `app.main:app`.

The platform routes `/backend/*` to FastAPI and removes the `/backend` prefix. No other
paths are served. Browser origins that may call the API are listed in
`CORS_ALLOWED_ORIGINS`.

## Required private configuration

Configure values directly in Vercel, separately for Production and Preview:

- `DATABASE_URL`: a reachable PostgreSQL database with the Alembic schema applied.
- `OPENAI_API_KEY` (or the selected `ANTHROPIC_API_KEY` for chat; embeddings still use OpenAI).
- `AUTH_JWT_ALGORITHM`, either `AUTH_JWKS_URL` or `AUTH_JWT_VERIFICATION_KEY`,
  `AUTH_JWT_ISSUER`, and `AUTH_JWT_AUDIENCE` for the existing token issuer.
- `TRUSTED_HOSTS`: exact custom domains and any additional production aliases.

The Vercel entrypoint enforces production validation and authentication. It adds
the generated deployment host and canonical production host to the exact host allowlist.
It never turns authentication off to make a demo load.

`python -m scripts.check_vercel_settings` runs during the backend build. It
rejects missing/placeholder production configuration without printing secret inputs.
It does not run database migrations or create identities. Apply `alembic upgrade head`
against the intended database through the owner's migration workflow, then verify
readiness. Never run migrations against an unverified production database.

## Verification before production promotion

1. `/backend/health` returns backend JSON with `status: ok`.
2. `/backend/readiness` returns `status: ready`, including database and schema readiness.
3. `/backend/api/v1/session` without a token returns 401, rather than 404.
4. With an existing analyst identity, create and retrieve a synthetic assessment.
5. Verify reviewer access is still role restricted before promoting a tested production build.

## Managed sign-in

The Lovable frontend signs users in with Neon Auth email verification codes and sends a
short-lived JWT to the backend. Production and Preview use separate Neon branches.
Neon Auth currently allows anyone to sign up, so the backend never trusts sign-up alone:
an identity has no workspace role unless its ID is listed in `AUTH_SUBJECT_ROLES`.
FastAPI validates the signature, issuer, audience, expiry and assigned workspace role.

Neon uses EdDSA. Set `AUTH_JWT_ALGORITHM=EdDSA`, `AUTH_JWKS_URL` to the branch's
JWKS endpoint, and both `AUTH_JWT_ISSUER` and `AUTH_JWT_AUDIENCE` to the **origin**
of the branch's auth URL (without its database/auth path). Leave
`AUTH_JWT_VERIFICATION_KEY` unset or empty. `AUTH_SUBJECT_ROLES` is a private JSON
map of provisioned identity IDs to application roles, for example
`{"invited-user-id":["analyst"]}`. Assign the owner's exact identity ID explicitly;
never use first-signup-as-admin or trust Neon's generic `authenticated` role.

Without managed mode, the existing signed bearer-token login remains available
for local development and deployments using their own token issuer.
