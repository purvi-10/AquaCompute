# Router Engine Integration Interface Specification (Template)

> **Status:** PENDING TEAMMATE INPUT (`AQUACOMPUTE_ROUTER_MODE=mock` active; `RealRouterClient` raises `MODULE_UNAVAILABLE` until this contract is populated and verified).

## 1. Information Required From Router Teammate
Fill in every section below before replacing `MockRouterClient`:

1. **Purpose:** Describe the workload routing decision objective (e.g., region/cluster selection, carbon/water/latency trade-off).
2. **Execution Model:** In-process Python package import (only allowed inside `app/services/router_client.py` `RealRouterClient`) OR local/remote HTTP service (base URL + auth if any).
3. **Exact Request Fields, Types & Units:**
   - Field name, JSON type, unit, required/optional, valid range/enum.
4. **Exact Response Fields, Types & Units:**
   - Field name, JSON type, unit, nullability.
5. **Backend Output Dependencies & Prohibitions:**
   - Which AquaCompute backend outputs the router consumes (e.g., AWARE `cf.value`, water accounting `total_water.value_litres` when `computed`, GPU power `mean_gpu_power_w`).
   - **Prohibitions:** Router must NEVER treat `gpu_energy.value_kwh` as complete IT/facility energy, must NEVER feed `unconfirmed_basis` or `withdrawal` water into AWARE scarcity calculations, and must NEVER label `SC004` (`illustrative`) outputs as measured Indian data.
6. **Dependencies & Library Versions:** Exact Python/package requirements and compatibility with Python 3.14 (or isolated HTTP service).
7. **Runtime, Timeout & Concurrency:** Expected latency (ms), hard timeout (seconds, mapped to HTTP `504 ROUTER_TIMEOUT`), thread-safety / concurrency limits.
8. **Error Behaviour:** How validation errors vs internal/upstream failures are signalled (mapped to `422` vs `502 ROUTER_BAD_RESPONSE` / `504 ROUTER_TIMEOUT`).
9. **Determinism:** Whether identical inputs produce identical outputs (or seed control).
10. **Three Sample Request & Response Pairs (Including One Failure):**
    - Sample 1 (nominal valid request + response)
    - Sample 2 (edge/multi-region request + response)
    - Sample 3 (invalid input / failure response)
11. **Known Limitations:** Geographic, hardware, or constraint assumptions.
12. **Teammate Contact:** Name, handle/email, repository folder/branch.

---

## 2. Steps to Replace `MockRouterClient` With `RealRouterClient`
1. Complete Section 1 above with the router teammate and commit `docs/router_interface.md`.
2. Update `app/schemas/router.py` if replacing the opaque `{payload: ...}` wrapper with typed fields (bump contract version if breaking).
3. Implement `RealRouterClient.route()` in `app/services/router_client.py` (keep all router-specific imports confined strictly to `RealRouterClient`).
   - Enforce request timeout -> raise `RouterTimeoutError`.
   - Validate router output schema -> raise `RouterBadResponseError` on malformed output.
   - Ensure response always sets `"mock": False`.
4. Set `AQUACOMPUTE_ROUTER_MODE=real` in `.env`.
5. Run `pytest tests/api tests/contract tests/e2e` and `scripts/smoke_test.py` against a live server.
