# Uthabiti Platform

One Uthabiti account registers a person and controls which applications they can enter. This repository is the FastAPI identity service for that account, plus the Caregiver Network app that uses it.

A person may belong to one application or to several. Joining another application adds a membership on the same identity.

## Applications

| Application | Slug | Where it lives |
| --- | --- | --- |
| Mama Plus | `mama-plus` | Sibling `mamaplus` project. Courses and in-app roles stay there. Login and passwords move here. |
| Collaborative SACCO (Collaborative Circle) | `collaborative-circle` | Sibling `collaborative sacco` project. |
| Network for Women | `network-for-women` | Sibling `nfw-uthabiti` project. Network for Women in Childcare. |
| Caregiver Network | `network` | `network/` in this repository, port 3011. |

Network for Women and the Caregiver Network are different products. They use different slugs.

Mama Plus roles remain `PENDING`, `USER`, `AGENCY`, `INSTRUCTOR`, `ADMIN_ASSISTANT`, and `ADMIN`. The Caregiver Network default role is `MEMBER`.

## Repository layout

- `backend/` — FastAPI identity service. PostgreSQL is the identity database. Access tokens are RS256.
- `network/` — Caregiver Network Next.js app. Register, login, join, and the member home. This folder stores no passwords and no user table.
- `admin/` — Admin console on port 3012. One place to manage people, memberships, sessions, and the audit log for every application.
- `docs/caregiver-network-plan.md` — notes for the caregiver workflow that follows this login.

The identity service and the `network/` app are the build described here. Phone OTP, ID checks, the KES 1,800 fee, CareProtect, training records, and USSD are a later addition on the existing `network` membership.

## How an application recognizes a user

Every application calls this service and checks the access token with the public key from `GET /.well-known/jwks.json`.

| Action | Request |
| --- | --- |
| Register | `POST /api/v1/register` with email and/or phone, password, name, and `application` |
| Log in | `POST /api/v1/login` with identifier, password, and `application` |
| Join another application | `POST /api/v1/applications/{slug}/join` with the bearer token |
| Read the person | `GET /api/v1/me` |

`application` is one of `mama-plus`, `collaborative-circle`, `network-for-women`, or `network`.

The access token is short-lived. Its claims are:

- `sub` — canonical UUID, the id every application stores for the person
- `application` — the application they just entered
- `role` — role inside that application
- `applications` — every application whose membership is `active`

Session lifetime, refresh, and logout are described under Session management.

When an email or phone already belongs to a person, registration returns that existing identity. The application then asks them to log in and join. A correct password with no membership for the requested application returns a join-required result, and that application stays closed until they join.

A suspended membership is left off `applications` and off `GET /api/v1/me`. Suspending one application leaves the others usable. The Admin section is where that control happens for every application.

## Session management

A session is the token pair an application holds after a successful register or login. Each application keeps its own session. Logging in to the Caregiver Network leaves the Mama Plus session untouched. Every session points at the same `sub`.

| Token | Lifetime | Where it lives |
| --- | --- | --- |
| Access token | 15 minutes | Sent as `Authorization: Bearer` on each request. The identity service does not store it. Applications check the RS256 signature with `GET /.well-known/jwks.json`. |
| Refresh token | 30 days | Returned once at register, login, and refresh. The identity service stores only its hash, with the identity id, application, expiry, and the time it was revoked. |

The Caregiver Network keeps the refresh token in an httpOnly cookie. Mama Plus, Collaborative SACCO, and Network for Women keep it in their server-side session.

### Refresh

When the access token expires, the application calls `POST /api/v1/token/refresh` with the refresh token. The service accepts a hash that is still active, revokes that refresh token, and returns a new access token and a new refresh token. The new access token carries the person's memberships as they are at that moment.

The application then discards the previous refresh token and stores the new one. Presenting a refresh token that was already rotated revokes that session, so a copied token cannot keep the person signed in.

### Logout

`POST /api/v1/token/revoke` with the refresh token ends that session. The application then drops its cookie or server-side session. Logout from one application leaves the person's other application sessions in place.

`POST /api/v1/sessions/revoke-all`, with a valid access token, ends every session for that person. The next refresh on any application fails, and the person signs in again.

### Membership changes during a session

Granting, suspending, or restoring a membership is written into the next access token at refresh, and into `GET /api/v1/me` immediately. When the application's own slug is no longer `active`, that application closes the session. A suspension of Mama Plus leaves a Caregiver Network session able to refresh.

## Admin

The admin console is `admin/` on port 3012. It is the single place to manage Mama Plus, Collaborative SACCO, Network for Women, and the Caregiver Network. An administrator signs in with the same identity service. The access token must carry `application=admin` and `role=PLATFORM_ADMIN`.

From the console an administrator can:

- Search people by name, email, phone, or canonical UUID
- See every membership on one person, across all four applications
- Grant a membership, change its role, suspend it, or restore it
- See active sessions for a person, end one application's session, or end every session
- Read the audit log for a person, an application, or a time range

| Action | Request |
| --- | --- |
| List people | `GET /api/v1/admin/people` |
| Read one person | `GET /api/v1/admin/people/{id}` |
| Grant a membership | `POST /api/v1/admin/people/{id}/memberships` with `application` and `role` |
| Change role or status | `PATCH /api/v1/admin/people/{id}/memberships/{slug}` with `role` and `status` |
| End one person's sessions | `POST /api/v1/admin/people/{id}/sessions/revoke` with optional `application` |
| List applications | `GET /api/v1/admin/applications` |
| Read the audit log | `GET /api/v1/admin/audit` |

`status` is `active` or `suspended`. Suspending `mama-plus` removes that slug from the person's next access token and leaves `network`, `collaborative-circle`, and `network-for-women` in place. Every admin change records the administrator's UUID, the person affected, the application, and the action in the audit log.

The first platform administrator is created from the deployment environment when the database is empty. The console then manages further administrators by granting the `PLATFORM_ADMIN` role.

## Logging

The service keeps two records: an audit log of what people and administrators did, and a request log of how the API behaved.

### Audit log

`audit_event` is append-only. A row records the time, the actor, the action, the application, and the person affected. Passwords, refresh tokens, and raw authorization headers are never written there.

| Action | When it is written |
| --- | --- |
| `identity.registered` | A new person is created |
| `identity.login_succeeded` | A password matches and the application opens |
| `identity.login_failed` | The identifier or password is refused |
| `membership.joined` | A person joins an application |
| `membership.granted` | An administrator grants a membership |
| `membership.role_changed` | An administrator changes a role |
| `membership.suspended` | An administrator suspends one application |
| `membership.restored` | An administrator restores one application |
| `session.refreshed` | A refresh token is rotated |
| `session.refresh_reused` | A refresh token that was already rotated is presented |
| `session.revoked` | One application session ends |
| `session.revoked_all` | Every session for a person ends |

Administrators read these rows with `GET /api/v1/admin/audit`, filtered by person, application, action, and time.

### Request log

Each HTTP request writes one JSON line to standard output:

- `request_id`
- `method` and `path`
- `status`
- `duration_ms`
- `identity_id` when the caller is signed in
- `application` when the token or body names one

The line omits passwords, refresh tokens, and authorization headers. A failed login and a reused refresh token are also written at warning level, with the same `request_id` as the audit row, so an operator can connect the audit record to the request.

## Caregiver Network app

`network/` runs on port 3011.

- `network/app/register/page.tsx` registers with `application=network`
- `network/app/login/page.tsx` logs in with `application=network`
- `network/app/join/page.tsx` joins `network` when the password is valid and the membership is missing
- `network/app/page.tsx` is the member home. It requires an active `network` membership and shows the person's other applications from `GET /api/v1/me`
- `network/.env.example` sets `NEXT_PUBLIC_IDENTITY_API_URL` to this FastAPI service

## Register example

```bash
curl -sS -X POST http://127.0.0.1:8000/api/v1/register \
  -H 'Content-Type: application/json' \
  -d '{"email":"person@example.com","password":"choose-a-password","name":"Amina Kariuki","application":"network"}'
```

A successful response includes the access token and the canonical identity. The same email can later join Mama Plus, Collaborative SACCO, or Network for Women without a second account.
