"""Phase 5 tests: water accounting equations, boundary checks, and real CSV tests."""

from __future__ import annotations

import math
from pathlib import Path

import pandas as pd
import pytest

from app.config import get_settings
from app.errors import UnknownScenarioError, ValidationDomainError
from app.services.water_service import WaterService, load_water_scenarios


def _write_synthetic_csv(tmp_path: Path, rows: list[dict]) -> Path:
    p = tmp_path / "infra.csv"
    pd.DataFrame(rows).to_csv(p, index=False)
    return p


def test_illustrative_full_calculation(tmp_path: Path) -> None:
    csv_path = _write_synthetic_csv(
        tmp_path,
        [
            {
                "scenario_id": "SYN_ILLUS",
                "location": "Illustrative Demo",
                "country": None,
                "basin_id": None,
                "WUE_L_per_kWh": 0.5,
                "WUE_metric_type": "illustrative_assumption",
                "PUE": 1.5,
                "grid_WCF_L_per_kWh": 2.0,
                "factor_year": None,
                "WUE_source": "demo",
                "PUE_source": "demo",
                "WCF_source": "demo",
                "geographic_scope": "not applicable",
                "measurement_boundary": "Site (direct) water only. Excludes indirect electricity-generation water.",
                "data_status": "illustrative",
                "notes": "demo",
            }
        ],
    )
    svc = WaterService(load_water_scenarios(csv_path))
    res = svc.account_water("SYN_ILLUS", 10.0, "illustrative_demo")

    assert res["inputs"]["derived_from_gpu_prediction"] is False
    assert res["facility_energy"]["status"] == "illustrative"
    assert math.isclose(res["facility_energy"]["value_kwh"], 15.0)
    assert res["site_water"]["status"] == "illustrative"
    assert math.isclose(res["site_water"]["value_litres"], 5.0)
    assert res["indirect_water"]["status"] == "illustrative"
    assert math.isclose(res["indirect_water"]["value_litres"], 30.0)
    assert res["total_water"]["status"] == "illustrative"
    assert math.isclose(res["total_water"]["value_litres"], 35.0)
    assert res["site_withdrawal"] is None


def test_unconfirmed_basis_and_null_wcf_and_null_pue(tmp_path: Path) -> None:
    csv_path = _write_synthetic_csv(
        tmp_path,
        [
            {
                "scenario_id": "UNCONF",
                "location": "Test",
                "country": "US",
                "WUE_L_per_kWh": 0.4,
                "WUE_metric_type": "unconfirmed",
                "PUE": 1.2,
                "grid_WCF_L_per_kWh": None,
                "geographic_scope": "state",
                "measurement_boundary": "Site (direct) water only. Excludes indirect electricity-generation water.",
                "data_status": "published",
            },
            {
                "scenario_id": "NULL_PUE",
                "location": "Test",
                "country": "US",
                "WUE_L_per_kWh": 0.4,
                "WUE_metric_type": "consumption",
                "PUE": None,
                "grid_WCF_L_per_kWh": 1.5,
                "geographic_scope": "state",
                "measurement_boundary": "Site (direct) water only. Excludes indirect electricity-generation water.",
                "data_status": "published",
            },
        ],
    )
    svc = WaterService(load_water_scenarios(csv_path))

    r1 = svc.account_water("UNCONF", 10.0, "full_it_equipment")
    assert r1["site_water"]["status"] == "unconfirmed_basis"
    assert r1["indirect_water"]["status"] == "unavailable"
    assert r1["indirect_water"]["value_litres"] is None
    assert r1["total_water"]["status"] == "unavailable"
    assert r1["total_water"]["value_litres"] is None

    r2 = svc.account_water("NULL_PUE", 10.0, "full_it_equipment")
    assert r2["facility_energy"]["status"] == "unavailable"
    assert r2["indirect_water"]["status"] == "unavailable"
    assert r2["total_water"]["status"] == "unavailable"


def test_withdrawal_basis_and_no_double_counting_and_rejections(tmp_path: Path) -> None:
    csv_path = _write_synthetic_csv(
        tmp_path,
        [
            {
                "scenario_id": "WITHDRAW",
                "location": "Test",
                "country": "US",
                "WUE_L_per_kWh": 0.6,
                "WUE_metric_type": "withdrawal",
                "PUE": 1.2,
                "grid_WCF_L_per_kWh": 1.5,
                "geographic_scope": "state",
                "measurement_boundary": "Site (direct) water only. Excludes indirect electricity-generation water.",
                "data_status": "published",
            },
            {
                "scenario_id": "INCLUDES_IND",
                "location": "Test",
                "country": "US",
                "WUE_L_per_kWh": 2.0,
                "WUE_metric_type": "consumption",
                "PUE": 1.2,
                "grid_WCF_L_per_kWh": 1.5,
                "geographic_scope": "state",
                "measurement_boundary": "Total water boundary includes indirect electricity-generation water.",
                "data_status": "published",
            },
        ],
    )
    svc = WaterService(load_water_scenarios(csv_path))

    rw = svc.account_water("WITHDRAW", 10.0, "full_it_equipment")
    assert rw["site_withdrawal"] is not None
    assert math.isclose(rw["site_withdrawal"]["value_litres"], 6.0)
    assert rw["site_water"]["status"] == "unavailable"
    assert rw["total_water"]["status"] == "unavailable"

    ri = svc.account_water("INCLUDES_IND", 10.0, "full_it_equipment")
    assert ri["site_water"]["status"] == "computed"
    assert math.isclose(ri["site_water"]["value_litres"], 20.0)
    assert ri["indirect_water"]["status"] == "unavailable"
    assert ri["total_water"]["status"] == "computed"
    assert math.isclose(ri["total_water"]["value_litres"], 20.0)

    with pytest.raises(ValidationDomainError) as exc_b:
        svc.account_water("INCLUDES_IND", 10.0, "gpu_only")
    assert exc_b.value.code == "IT_ENERGY_BOUNDARY_REJECTED"

    with pytest.raises(UnknownScenarioError):
        svc.account_water("DOES_NOT_EXIST", 10.0, "full_it_equipment")


def test_real_infrastructure_csv_scenarios() -> None:
    settings = get_settings()
    if settings.infrastructure_csv_path is None:
        pytest.skip("Real infrastructure_water_factors CSV not present.")

    svc = WaterService(load_water_scenarios(settings.infrastructure_csv_path))
    scenarios = svc.list_scenarios()
    ids = [s["scenario_id"] for s in scenarios]
    assert ids == ["SC001", "SC002", "SC003", "SC004"]

    # SC001: unconfirmed WUE, null WCF
    sc1 = svc.account_water("SC001", 100.0, "full_it_equipment")
    assert sc1["site_water"]["status"] == "unconfirmed_basis"
    assert sc1["indirect_water"]["status"] == "unavailable"
    assert sc1["total_water"]["status"] == "unavailable"

    # SC004: illustrative demo scenario
    sc4 = svc.account_water("SC004", 10.0, "illustrative_demo")
    assert sc4["total_water"]["status"] == "illustrative"
    assert math.isclose(sc4["total_water"]["value_litres"], 26.0)  # 10*0.8 + 10*1.2*1.5 = 8 + 18 = 26
