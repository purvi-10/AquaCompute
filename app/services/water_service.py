"""Water accounting engine reading infrastructure water/energy factors from CSV."""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd

from app.errors import ModuleUnavailableError, UnknownScenarioError, ValidationDomainError

logger = logging.getLogger("aquacompute.water_service")

ALLOWED_IT_BOUNDARIES = ("full_it_equipment", "illustrative_demo")


def _clean_opt_str(val: Any) -> str | None:
    if pd.isna(val):
        return None
    s = str(val).strip()
    return s if s else None


def _clean_opt_float(val: Any) -> float | None:
    if pd.isna(val):
        return None
    f = float(val)
    return f if math.isfinite(f) else None


def _classify_boundary(boundary: str | None) -> str:
    if not boundary:
        return "unrecognised"
    low = boundary.lower()
    if "excludes indirect" in low or "site (direct) water only" in low or "arithmetic demonstration" in low:
        return "site_only"
    if "includes indirect" in low or "includes_indirect" in low:
        return "includes_indirect"
    return "unrecognised"


@dataclass
class LoadedWaterData:
    """Loaded infrastructure scenarios table."""

    available: bool
    scenarios: dict[str, dict[str, Any]]
    error_reason: str | None = None


def load_water_scenarios(csv_path: Path | None) -> LoadedWaterData:
    """Load infrastructure_water_factors CSV once at startup."""
    if csv_path is None or not csv_path.is_file():
        reason = f"Infrastructure water factors CSV not found: {csv_path}"
        logger.warning("Water module unavailable: %s", reason)
        return LoadedWaterData(available=False, scenarios={}, error_reason=reason)

    try:
        df = pd.read_csv(csv_path)
    except Exception as exc:
        reason = f"Failed to read infrastructure CSV: {exc}"
        logger.error("Water module unavailable: %s", reason)
        return LoadedWaterData(available=False, scenarios={}, error_reason=reason)

    required = {
        "scenario_id",
        "location",
        "WUE_L_per_kWh",
        "WUE_metric_type",
        "PUE",
        "grid_WCF_L_per_kWh",
        "geographic_scope",
        "measurement_boundary",
        "data_status",
    }
    missing = required - set(df.columns)
    if missing:
        reason = f"Infrastructure CSV missing required columns: {sorted(missing)}"
        logger.error("Water module unavailable: %s", reason)
        return LoadedWaterData(available=False, scenarios={}, error_reason=reason)

    scenarios: dict[str, dict[str, Any]] = {}
    for _, row in df.iterrows():
        sid = str(row["scenario_id"]).strip()
        year_val = _clean_opt_float(row.get("factor_year"))
        reporting_period = str(int(year_val)) if year_val is not None else None
        scenarios[sid] = {
            "scenario_id": sid,
            "location": _clean_opt_str(row["location"]),
            "country": _clean_opt_str(row.get("country")),
            "basin_id": int(row["basin_id"]) if pd.notna(row.get("basin_id")) else None,
            "wue_l_per_kwh": _clean_opt_float(row["WUE_L_per_kWh"]),
            "wue_metric_type": _clean_opt_str(row["WUE_metric_type"]),
            "pue": _clean_opt_float(row["PUE"]),
            "grid_wcf_l_per_kWh": _clean_opt_float(row["grid_WCF_L_per_kWh"]),
            "data_status": _clean_opt_str(row["data_status"]),
            "geographic_scope": _clean_opt_str(row["geographic_scope"]),
            "reporting_period": reporting_period,
            "boundary": _clean_opt_str(row["measurement_boundary"]),
            "source": {
                "wue_source": _clean_opt_str(row.get("WUE_source")),
                "pue_source": _clean_opt_str(row.get("PUE_source")),
                "wcf_source": _clean_opt_str(row.get("WCF_source")),
            },
            "notes": _clean_opt_str(row.get("notes")),
        }

    logger.info("Loaded %d water accounting scenarios from %s", len(scenarios), csv_path.name)
    return LoadedWaterData(available=True, scenarios=scenarios)


class WaterService:
    """Computes facility energy, site water, indirect water, and total water consumption."""

    def __init__(self, data: LoadedWaterData) -> None:
        self.data = data

    @property
    def is_ready(self) -> bool:
        return bool(self.data.available)

    def _require_ready(self) -> dict[str, dict[str, Any]]:
        if not self.is_ready:
            raise ModuleUnavailableError("water", self.data.error_reason or "Water scenarios not loaded.")
        return self.data.scenarios

    def list_scenarios(self) -> list[dict[str, Any]]:
        scenarios = self._require_ready()
        out = []
        for s in scenarios.values():
            out.append(
                {
                    "scenario_id": s["scenario_id"],
                    "location": s["location"],
                    "country": s["country"],
                    "data_status": s["data_status"],
                    "geographic_scope": s["geographic_scope"],
                    "reporting_period": s["reporting_period"],
                    "boundary": s["boundary"],
                    "source": s["source"],
                    "wue_metric_type": s["wue_metric_type"],
                    "wue_l_per_kwh": s["wue_l_per_kwh"],
                    "pue": s["pue"],
                    "grid_wcf_l_per_kwh": s["grid_wcf_l_per_kWh"],
                }
            )
        return out

    def account_water(
        self,
        scenario_id: str,
        it_energy_kwh: float,
        it_energy_boundary: str,
    ) -> dict[str, Any]:
        scenarios = self._require_ready()

        if it_energy_boundary not in ALLOWED_IT_BOUNDARIES:
            raise ValidationDomainError(
                "IT_ENERGY_BOUNDARY_REJECTED",
                f"it_energy_boundary must be one of {list(ALLOWED_IT_BOUNDARIES)}; got '{it_energy_boundary}'. "
                "GPU-component energy must never be passed into water accounting.",
                {"it_energy_boundary": it_energy_boundary, "allowed": list(ALLOWED_IT_BOUNDARIES)},
            )

        if isinstance(it_energy_kwh, bool) or not isinstance(it_energy_kwh, (int, float)):
            raise ValidationDomainError(
                "VALIDATION_ERROR",
                "it_energy_kwh must be a positive number.",
                {"it_energy_kwh": it_energy_kwh},
            )
        e_it = float(it_energy_kwh)
        if not math.isfinite(e_it) or e_it <= 0.0:
            raise ValidationDomainError(
                "VALIDATION_ERROR",
                "it_energy_kwh must be strictly greater than 0.",
                {"it_energy_kwh": it_energy_kwh},
            )

        if scenario_id not in scenarios:
            raise UnknownScenarioError(scenario_id)

        sc = scenarios[scenario_id]
        wue = sc["wue_l_per_kwh"]
        pue = sc["pue"]
        wcf = sc["grid_wcf_l_per_kWh"]
        wue_type = (sc["wue_metric_type"] or "").strip().lower()
        data_status = (sc["data_status"] or "").strip().lower()
        boundary_kind = _classify_boundary(sc["boundary"])

        is_illustrative = (
            data_status == "illustrative"
            or wue_type == "illustrative_assumption"
            or it_energy_boundary == "illustrative_demo"
        )
        calc_status = "illustrative" if is_illustrative else "computed"
        warnings: list[str] = []
        if is_illustrative:
            warnings.append(
                "Illustrative scenario or illustrative IT energy boundary: results are for demonstration only, not measured values."
            )

        # 1. Facility energy: E_facility = E_IT * PUE
        if pue is None:
            facility_energy = {
                "status": "unavailable",
                "value_kwh": None,
                "formula": "it_energy_kwh * PUE",
                "reason": "PUE is null/unavailable for this scenario.",
            }
            e_fac: float | None = None
        else:
            e_fac = e_it * pue
            facility_energy = {
                "status": calc_status,
                "value_kwh": round(e_fac, 6),
                "formula": "it_energy_kwh * PUE",
                "reason": None,
            }

        # 2. Site water & optional site withdrawal
        site_withdrawal = None
        if wue is None:
            site_water = {
                "status": "unavailable",
                "value_litres": None,
                "formula": "it_energy_kwh * WUE_site",
                "reason": "WUE_L_per_kWh is null/unavailable for this scenario.",
            }
        elif wue_type == "withdrawal":
            w_with = e_it * wue
            site_withdrawal = {
                "status": calc_status,
                "value_litres": round(w_with, 6),
                "formula": "it_energy_kwh * WUE_withdrawal",
                "reason": None,
            }
            site_water = {
                "status": "unavailable",
                "value_litres": None,
                "formula": "it_energy_kwh * WUE_site",
                "reason": "WUE_metric_type is 'withdrawal', not consumption; reported separately in site_withdrawal.",
            }
            warnings.append("WUE is withdrawal-based; withdrawal is reported separately and never counted as water consumption.")
        elif boundary_kind == "unrecognised":
            w_site = e_it * wue
            site_water = {
                "status": "unconfirmed_basis",
                "value_litres": round(w_site, 6),
                "formula": "it_energy_kwh * WUE_site",
                "reason": "Measurement boundary is unrecognised; treated as unconfirmed basis (not confirmed consumption).",
            }
            warnings.append("Measurement boundary unrecognised; site water marked unconfirmed_basis and excluded from consumption total.")
        elif wue_type not in ("consumption", "confirmed_consumption", "illustrative_assumption"):
            w_site = e_it * wue
            site_water = {
                "status": "unconfirmed_basis",
                "value_litres": round(w_site, 6),
                "formula": "it_energy_kwh * WUE_site",
                "reason": f"WUE_metric_type is '{sc['wue_metric_type']}' (not confirmed consumption).",
            }
            warnings.append(
                f"Site water basis is '{sc['wue_metric_type']}' (not confirmed consumption); total consumption water is unavailable."
            )
        else:
            w_site = e_it * wue
            site_water = {
                "status": calc_status,
                "value_litres": round(w_site, 6),
                "formula": "it_energy_kwh * WUE_site",
                "reason": None,
            }

        # 3. Indirect water: W_indirect = E_facility * WCF (unless boundary already includes indirect)
        if boundary_kind == "includes_indirect":
            indirect_water = {
                "status": "unavailable",
                "value_litres": None,
                "formula": "facility_energy_kwh * grid_WCF_L_per_kWh",
                "reason": "Scenario boundary states WUE already includes indirect water; WCF is not added to avoid double counting.",
            }
            warnings.append("WUE boundary includes indirect water; grid WCF not added.")
        elif e_fac is None:
            indirect_water = {
                "status": "unavailable",
                "value_litres": None,
                "formula": "facility_energy_kwh * grid_WCF_L_per_kWh",
                "reason": "Facility energy is unavailable because PUE is null.",
            }
        elif wcf is None:
            indirect_water = {
                "status": "unavailable",
                "value_litres": None,
                "formula": "facility_energy_kwh * grid_WCF_L_per_kWh",
                "reason": "grid_WCF_L_per_kWh is null/unavailable (missing WCF is never zero).",
            }
        else:
            w_ind = e_fac * wcf
            indirect_water = {
                "status": calc_status,
                "value_litres": round(w_ind, 6),
                "formula": "facility_energy_kwh * grid_WCF_L_per_kWh",
                "reason": None,
            }

        # 4. Total water consumption: W_total = W_site + W_indirect
        if boundary_kind == "includes_indirect" and site_water["status"] in ("computed", "illustrative"):
            total_water = {
                "status": site_water["status"],
                "value_litres": site_water["value_litres"],
                "formula": "site_water_litres (boundary already includes indirect water)",
                "reason": None,
            }
        elif site_water["status"] in ("computed", "illustrative") and indirect_water["status"] in ("computed", "illustrative"):
            w_tot = float(site_water["value_litres"]) + float(indirect_water["value_litres"])
            total_water = {
                "status": calc_status,
                "value_litres": round(w_tot, 6),
                "formula": "site_water_litres + indirect_water_litres",
                "reason": None,
            }
        else:
            reasons = [
                r
                for r in (site_water.get("reason"), indirect_water.get("reason"))
                if r is not None
            ]
            total_water = {
                "status": "unavailable",
                "value_litres": None,
                "formula": "site_water_litres + indirect_water_litres",
                "reason": "; ".join(reasons) if reasons else "Dependent site or indirect water is unavailable.",
            }

        return {
            "inputs": {
                "it_energy_kwh": e_it,
                "it_energy_boundary": it_energy_boundary,
                "derived_from_gpu_prediction": False,
            },
            "scenario": {
                "scenario_id": sc["scenario_id"],
                "location": sc["location"],
                "country": sc["country"],
                "data_status": sc["data_status"],
                "geographic_scope": sc["geographic_scope"],
                "reporting_period": sc["reporting_period"],
                "boundary": sc["boundary"],
                "source": sc["source"],
            },
            "facility_energy": facility_energy,
            "site_water": site_water,
            "indirect_water": indirect_water,
            "total_water": total_water,
            "site_withdrawal": site_withdrawal,
            "warnings": warnings,
        }
