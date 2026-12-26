# Fundscope Pro authentication foundation

## Status and scope

The current implementation adds email/password sign-up, sign-in, password reset, session persistence, sign-out, and a protected API identity check using the existing Supabase project.

Public research pages remain public. Email/password authentication is implemented. The server-owned platform role event ledger and protected data-steward review API are implemented in code; private portfolios, watchlists, advisor-client records and tenant data remain unavailable until object-level ownership and authorization policies are implemented and tested.

## Architecture

- The React/Vite browser uses the pinned `@supabase/supabase-js` client and only the Supabase project URL plus publishable key.
- The browser stores and refreshes the user's Supabase Auth session through the SDK.
- Protected FastAPI routes use a Bearer token and verify it against the project's `/auth/v1/user` endpoint. The API uses the server-only `SUPABASE_SERVICE_ROLE_KEY` as the `apikey` header; the user's token remains in the Authorization header.
- The API verifier makes a live Auth request for each protected request. This supports both symmetric and asymmetric project signing-key configurations without embedding or handling the JWT signing secret. A future optimization may use short-lived local JWKS verification if the project's asymmetric signing configuration is confirmed and token revocation behavior is addressed.
- The `/api/v1/auth/me` route returns the verified user UUID/email plus roles derived from the server-owned `platform_role_events` ledger. It never returns or trusts user-editable metadata as authorization.
- User-editable `user_metadata` is never used for authorization. Platform roles and tenant membership must come from server-owned records and policies.
- Anonymous Supabase sessions are rejected for account features.

## Environment variables

### Frontend (public values only)

Copy `.env.example` to `.env` locally and set:

- `VITE_SUPABASE_URL`
- `VITE_SUPABASE_PUBLISHABLE_KEY`
- `VITE_API_BASE_URL`

The first two values are already configured in Vercel for all three built-in environments; the local `.env` file is still needed for local development.

The Supabase publishable key is designed for browser use. Never put `SUPABASE_SERVICE_ROLE_KEY`, database credentials, or Supabase secret keys in any `VITE_*` variable.

### Backend (server-only)

Render already has the project `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY` configured. Keep the service-role key server-side and do not copy it into GitHub source, frontend variables, or browser requests.

## Deployment configuration already prepared

The Vercel project `fundscope-pro` now has `VITE_SUPABASE_URL` and `VITE_SUPABASE_PUBLISHABLE_KEY` configured for Production, Preview and Development. Both are public frontend values; no service-role or database secret was added to Vercel browser configuration. A new Vercel deployment is still required before the production site uses these settings.

## Supabase Dashboard setup required before live sign-up

In the Supabase project `fundscope-pro`:

1. Under **Authentication → Providers**, confirm Email is enabled. Keep email confirmation enabled for public account creation.
2. Under **Authentication → URL Configuration**, set the Site URL to `https://fundscope-pro.vercel.app`.
3. Add these Redirect URLs:
   - `https://fundscope-pro.vercel.app/**`
   - `http://localhost:5173/**`
   - `https://*-fundscopepro.vercel.app/**` for this Vercel team's preview deployments.
4. Before opening public registration broadly, configure a custom SMTP provider under **Authentication → SMTP Settings** and test confirmation and password-reset delivery. Supabase's built-in email sender is rate-limited and best-effort; it is for evaluation, not public launch.
5. Set a minimum password length of at least 12 characters in Auth password policy if that control is available for the project. The UI already enforces 12 characters on sign-up and password reset.

The Site URL and redirect allow-list are security controls. Do not use a wildcard covering arbitrary external domains.

## Validation checklist

- A visitor can browse the public research pages without signing in.
- Sign-up sends a confirmation email and does not claim the account is ready until Supabase returns a session or the user confirms and signs in.
- Sign-in and sign-out update the visible account state.
- Password reset returns to the configured application origin and allows a new password to be set.
- `GET /api/v1/auth/me` returns 401 without a token, 401 for an invalid/expired token, 503 if the Auth service is unavailable, and a minimal identity for a valid token.
- The server never returns the service-role key, user metadata, or app metadata.
- No portfolio, advisor, or client record endpoint is considered protected merely because the frontend hides it; every future private API must require verified identity and explicit object-level authorization.

## Remaining security work

- The role event ledger supports `advisor`, `researcher`, `data_steward` and `platform_admin`; grant/revoke events are immutable and require a reason. `GET /api/v1/admin/platform-roles/{user_id}` and `POST /api/v1/admin/platform-roles` require an existing `platform_admin`; both verify the target with the Supabase Auth Admin API and reject anonymous or unconfirmed accounts. The GET endpoint returns active roles and a bounded audit history; POST records a grant/revoke event. The final platform administrator cannot be revoked.
- The reconciliation reviewer API is protected by a server-side any-of role guard for `data_steward` or `platform_admin`; every future private resource still needs separate object/tenant ownership checks.
- Create tenant-membership and advisor-client relationship records before enabling advisor workspace APIs.
- Implement object-level authorization for portfolio owners and advisor-client relationships.
- Define least-privilege DB roles and RLS policies before any private user-data tables are exposed through Supabase Data API.
- Add session revocation/session-age controls and MFA policy for privileged advisor/data-steward accounts.
- Add audit events for account, role, portfolio, and advisor-client access.
- Configure CAPTCHA and review Auth rate limits before public registration at scale.
- Do not treat a signed-in session as permission to access another user's data.
