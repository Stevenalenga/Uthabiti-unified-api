# Plan: Uthabiti Caregiver Network — Module 1 (Identity & Membership Engine) and One Identity Architecture

Status: plan only, nothing implemented. Field and event names are assumptions inferred from two architecture diagrams.

## 1. Starting point

- The repo has one Express file, `x.js`, and a pg pool in `db.js`.
- The only table is `users (id, email, password, created_at)`.
- Auth is JWT (HS256, `JWT_SECRET`) carrying only `userId`. There is no role or session model.
- Nothing is modular, tested or migrated. The five app folders (`mamaplus`, `collaborative-sacco`, `nfw-uthabiti`, `utbmain`, `cac-uthabiti`) are empty in this checkout.

## 2. Scope from the diagrams

**Diagram 1 — Module 1: Identity & Membership Engine**

- API gateway and identity access layer.
- Domain services: Identity, Onboarding & Verification, Membership & Billing, CareProtect Integration.
- Shared infrastructure: relational database, event bus, secrets and encryption, audit logging.
- Canonical data model, a 7-step onboarding workflow, a verification status model, event-driven triggers, a membership state machine, and security/privacy/governance.

**Diagram 2 — One Identity Architecture**

- **Channels:** Caregiver Portal (mobile/web), Parent App (mobile), Fellow Portal (web), USSD (`*123#`), Admin Console (web).
- **Gateway:** authentication, rate limiting, tenant routing, access control. MFA is required at login.
- **Global Identity Platform** with four capability groups:
  - Authentication & Access: password plus MFA, JWT signed with RS256, RBAC.
  - Identity Registry: canonical UUID, account linking, duplicate detection.
  - Identity Resolution: matching rules, merge/link, audit trail.
  - Identity Management: profile management, tenant memberships, role assignment.
- **Identity database:** dedicated PostgreSQL with encryption at rest, restricted access and audit logging.
- **Domain services:** Onboarding & Verification, Membership & Billing (KES 1,800 per year), CareProtect Integration, Training & Caregiver Services.
- **Event bus:** transactional outbox, idempotent consumers.
- **Integration layer:** payment, insurance, verification and notification providers.
- **Security and governance:** data protection, privacy and consent, access control, monitoring and alerts, compliance (Kenya DPA, IRA).
- **Registration workflow:** 8 steps, ending in "Verified Member with Coverage".

## 3. Architecture decisions

- Build a **modular monolith** first. The identity module has a stable public contract so it can be extracted as its own service later.
- Domain services reference people only by canonical identity UUID, never by email or `users.id`.
- Modules communicate through the transactional outbox and event bus. Consumers are idempotent.
- Each existing app becomes a **tenant** of the identity platform. A caregiver, parent or fellow can hold a tenant membership and role per app.
- **Auth tokens:**
  - Move from HS256 to RS256. The platform signs tokens and publishes a JWKS endpoint. Apps verify with the public key and no longer share a secret.
  - Claims: `sub` (UUID), tenant, roles, MFA level.
  - Short-lived access tokens, refresh-token rotation and revocation.
  - Keep `/api/login` working during migration by issuing the old HS256 token alongside the new one.
- Keep `/api/register`, `/api/login` and `/api/profile` backward-compatible for legacy apps. `x.js` becomes a thin bootstrap.

**Proposed layout**

```text
src/gateway/          auth, RBAC, rate limiting, tenant routing, consent checks
src/identity/         auth, registry, resolution, management
src/modules/onboarding/
src/modules/membership/
src/modules/careprotect/
src/modules/training/
src/integrations/     payment, insurance, verification, notification adapters
src/shared/           db, outbox, audit, crypto, config
```

## 4. Phased delivery

### Phase 0 — Foundations

- Migration tool (e.g. `node-pg-migrate`), test stack (Vitest/Jest plus Supertest).
- Config validation, structured logging, `.env.example` with no secrets.
- Transactional outbox table and event dispatcher; append-only `audit_event` writer.
- RS256 key management (key files or secrets manager, `kid` rotation).

### Phase 1 — Identity data model

| Table | Purpose |
|---|---|
| `identity` | Canonical UUID, status |
| `identity_credential` | Password hash, MFA secret |
| `identity_attribute` | Phone, national ID, etc.; encrypted, hashed for lookup, verified flag |
| `identity_link` | Links accounts and legacy `users` rows |
| `tenant`, `tenant_membership` | Identity to tenant, with role |
| `identity_merge_log` | Merge history |
| `otp_challenge` | Phone/MFA OTPs |
| `audit_event` | Actor, action, entity, before/after, timestamp |

Migrate existing `users` rows into `identity` and keep an `identity_link` to the old id.

Domain tables (from diagram 1): `caregiver`, `consent_item`, `consent_record`, `verification_case`, `membership`, `payment` (unique idempotency key), `coverage`, plus foreign keys, status indexes, and one active membership per caregiver.

### Phase 2 — Global Identity Platform

- **Authentication:** password login then MFA (SMS OTP, TOTP later); RS256 issuance and JWKS; refresh and revoke; RBAC middleware.
- **Registry and resolution:** deterministic matching on normalized phone and national ID with a confidence score; duplicate detection at registration; merge/link with full audit trail; manual review queue for ambiguous matches.
- **Management:** profile, tenant memberships and role assignment via admin endpoints.

### Phase 3 — Gateway and channels

- Auth, rate limiting, tenant routing and access control in one place.
- Web and mobile use the REST API. USSD uses a stateless session handler with OTP/PIN.
- Role-scoped route sets for the Parent App, Fellow Portal and Admin Console.

### Phase 4 — Registration workflow (8 steps)

Explicit, resumable workflow with state stored per identity.

1. Start registration (benefits and requirements; no data stored).
2. Verify phone (OTP with attempt and rate limits).
3. One identity: match or create the UUID via resolution.
4. Complete profile (personal details and versioned, audited consent).
5. Verification (ID and background checks).
6. Pay membership (KES 1,800 per year via secure channel).
7. Activate membership (annual term starts).
8. Enroll in CareProtect (confirm coverage).

End state: **Verified Member with Coverage**.

### Phase 5 — Onboarding & Verification service

- Collect evidence, run background checks through a provider adapter, make the eligibility decision.
- Verification status model: `NOT_STARTED → IN_PROGRESS → PENDING_EXTERNAL_RESULT → PARTIAL_RETURN → APPROVED | REJECTED → EXPIRED/RENEWABLE`.
- Provider webhooks are signature-verified and idempotent.
- Rejections can be reviewed or appealed.

### Phase 6 — Membership & Billing service

- State machine: `PENDING_PAYMENT → PAYMENT_CONFIRMED → MEMBERSHIP_ACTIVE → COVERAGE_PENDING → COVERAGE_ACTIVE`.
- Exception paths: payment failure, verification revoked, insurer rejection, renewal overdue, cancellation, refund.
- M-Pesa STK push first, then cards and banks.
- Idempotent callbacks, reconciliation, annual renewal scheduler with grace period, refunds.

### Phase 7 — CareProtect Integration service

- Enrollment request, insurer confirmation, coverage management.
- Retry with backoff and effective-date sync.
- Insurer rejection feeds back into the membership state.

### Phase 8 — Training & Caregiver Services

- Training records, skills development, network services.
- Minimal first version: a skills and training-record model keyed by identity UUID.
- Consumes `MembershipActivated` and `CoverageEnrolled`; likely fed by the Fellow Portal.

### Phase 9 — Integration layer

- Define adapter interfaces first: Payments, Insurance, Verification (ID and background), Notifications (SMS, email, in-app).
- Ship mock or sandbox implementations; swap in real vendors later.

### Phase 10 — Security, privacy and governance (applied throughout)

- **Data protection:** field-level encryption, encryption at rest, data minimization.
- **Privacy and consent:** explicit and auditable.
- **Access control:** roles and permissions; restricted DB roles for the identity store.
- **Monitoring and alerts:** failed-login and OTP-abuse detection, anomaly alerts on audit events.
- **Compliance:** Kenya DPA (retention, subject access, deletion via anonymize/soft-delete instead of the current hard delete) and IRA requirements for insurance data.
- **Hardening:** rate limiting, helmet, input validation on all routes; remove the committed credentials from the README; review the `app.listen('::')` binding.

### Phase 11 — Quality and operations

- Unit tests for state machines and matching rules.
- Integration tests with mocked providers; webhook replay tests; token and JWKS rotation tests; migration test for existing `users`.
- OpenAPI docs, seed data, dev `docker-compose` with Postgres.
- Update the README and the Windows-incompatible `start-unified.sh`.

## 5. Domain events and triggers (assumed names)

`CaregiverRegistered`, `ConsentRecorded`, `IdentityVerified`, `BackgroundCheckCompleted`, `EligibilityApproved`, `PaymentConfirmed`, `MembershipActivated`, `CoverageEnrolled`.

The "Key Technical Triggers" table from diagram 1 is implemented as event handlers. For example, payment confirmed plus verification approved leads to membership activation. Notifications go through the SMS adapter.

## 6. Open questions

1. Is RS256 with a JWKS endpoint acceptable, with a transition period for existing HS256 tokens?
2. Do the five existing apps get adapted to the new token and tenant model? Their folders are empty here and would need restoring first.
3. Which MFA channel at launch: SMS OTP only, or also an authenticator app?
4. What are the duplicate-matching keys and the merge policy (automatic or human-approved)?
5. Is the Parent App an authenticated identity, or does it act on behalf of a caregiver?
6. USSD scope: registration and payment, or read-only status?
7. Which providers come first: M-Pesa, the insurer, ID/background vendor, SMS gateway?
8. Is the fee fixed at KES 1,800 per year, and how do renewals and grace periods work?
9. What are the Kenya DPA and IRA retention rules?
10. Should this live inside this repo (and `x.js`) or in a new service?

## 7. Suggested order

Phase 0 → 1 → 2 (identity foundation) → 3 → 4 with 5 (end-to-end registration with mocked providers) → 6 → 7 → 8 → 9. Phase 10 applies throughout.

**First milestone:** a user registers, verifies their phone and resolves to one UUID, logs in with MFA, and gets an RS256 token that a second app accepts.
