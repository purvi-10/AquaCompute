# Known Issues & Limitations

1. **Router Engine Is Mocked (`mock: true`):** `POST /api/v1/router/route` uses `MockRouterClient` echoing the payload until the router teammate completes `docs/router_interface.md`. Setting `AQUACOMPUTE_ROUTER_MODE=real` raises `503 MODULE_UNAVAILABLE`.
2. **No Verified Indian Infrastructure Factors:** `infrastructure_water_factors (3).csv` contains no Indian PUE, WUE, or grid WCF. Real scenarios `SC001`–`SC003` return `site_water.status="unconfirmed_basis"` and `total_water.status="unavailable"`; full end-to-end water + scarcity math is demonstrated using `SC004` (`illustrative`).
3. **Small OFAT Training Sample (32 Sessions):** Only 2 GPU architectures (`H100`, `B200`) and 2 tasks (`image_generation`, `llm_text_generation`) in 15-minute windows are covered; out-of-domain inputs are rejected (`422`), and durations > 900 s emit an unverified steady-power warning.
4. **Python 3.14 Runtime & Windows Sandbox Sockets:** Host environment runs Python 3.14.7 (all required libraries verified); `uvicorn` and `TestClient` require running outside the restricted sandbox on Windows because loopback socket creation is blocked in the sandbox.
5. **Starlette TestClient Deprecation Warning:** Starlette 1.10 emits a deprecation warning when using `httpx` instead of `httpx2` in `TestClient` (runtime FastAPI/uvicorn unaffected).
