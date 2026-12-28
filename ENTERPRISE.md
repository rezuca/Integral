# Integral (`∫`) — Enterprise Control Plane

This layer extends **Integral** from a single-node Termux switchboard into a
multi-tenant, tamper-evident AI control plane — modeled on the same boring,
bulletproof invariants behind **OPA**, **Envoy**, **Temporal**, and **SQLite**.

## Control Plane vs. Data Plane

- **Control Plane (`Integral` + `Scar`):** Stateless router nodes running the
  zero-`malloc` pure-integer C11 core (`0.47 ns/plan`), enforcing tenant scope,
  RBAC, taint, budget, idempotency, and policy *before* any worker runs.
- **Data Plane (Worker Pools):** Independently scaled pools for every organ:
  `zeux` (text), `mneme` (memory), `cruor` (voice), `eikon` (image),
  `kinesis` (video), and `kerykon` (external actions).

## Guarantees in `integral_enterprise.py`

1. **Multi-Tenant RBAC:** Per-tenant organ allowlists, role checks
   (`admin`, `operator`, `viewer`), and hard `max_active` ceilings.
2. **Idempotency:** Retrying a request with the same `request_id` returns the
   cached outcome instead of executing an action twice.
3. **Tamper-Evident Audit Ledger:** Every record stores `prev_hash` and its own
   `SHA-256` digest; altering or dropping any historical line breaks `verify()`.
4. **Shadow Mode:** Score candidate policies/models silently beside live traffic
   to catch divergences before rollout.

## Next Production Swaps (When Deploying at Scale)

- Put `integral_server.py` behind **TLS / Envoy** with OIDC/SAML SSO tokens.
- Back `IdempotencyStore` and `HashChainAudit` with **PostgreSQL** or clustered
  **Mneme** for multi-node HA.
- Export traces and Prometheus histograms via **OpenTelemetry**.
- Run worker pools inside isolated **Argon** or **Kubernetes** pods with canary
  rollouts and hard per-tenant GPU/cost quotas.
