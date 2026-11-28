# Integration Issues Log

| Date | Area | Issue | Status | Resolution / Notes |
|---|---|---|---|---|
| 2026-11-25 | Router Engine | Teammate router contract `docs/router_interface.md` not yet supplied; `POST /api/v1/router/route` runs in `mock` mode (`mock: true`). | Open (Mock Active) | Template provided in `docs/router_interface.md`; swap via `RealRouterClient` and `AQUACOMPUTE_ROUTER_MODE=real`. |
| 2026-11-25 | Infrastructure Data | `infrastructure_water_factors (3).csv` has no verified Indian PUE/WUE/WCF (`SC001`–`SC003` are US/Americas unconfirmed WUE + null WCF; `SC004` is illustrative). | Documented | API cleanly surfaces `unconfirmed_basis` and `unavailable` totals rather than inventing Indian factors. |
| 2026-11-25 | Windows Sandbox | Local loopback socket creation (`uvicorn` / `TestClient`) is blocked inside the restricted sandbox. | Mitigated | Run `uvicorn`, `smoke_test.py`, and API tests outside the restricted sandbox (`BypassSandbox: true` / normal PowerShell terminal). |
