"""Combined independent analysis endpoint (/api/v1/analysis/combined)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from app.dependencies import get_aware_service, get_energy_service, get_water_service
from app.errors import ModuleUnavailableError, ValidationDomainError
from app.schemas.analysis import (
    CombinedAnalysisRequest,
    CombinedAnalysisResponse,
    CombinedSection,
    IntegrityBlock,
)
from app.services.aware_service import AwareService
from app.services.energy_service import EnergyService
from app.services.water_service import WaterService

router = APIRouter(prefix="/analysis", tags=["analysis"])


@router.post("/combined", response_model=CombinedAnalysisResponse)
def combined_analysis(
    body: CombinedAnalysisRequest,
    request: Request,
    energy_svc: EnergyService = Depends(get_energy_service),
    water_svc: WaterService = Depends(get_water_service),
    aware_svc: AwareService = Depends(get_aware_service),
) -> CombinedAnalysisResponse:
    # 1. GPU energy section (from workload + duration_seconds only)
    if (body.workload is None) ^ (body.duration_seconds is None):
        raise ValidationDomainError(
            "VALIDATION_ERROR",
            "Both 'workload' and 'duration_seconds' must be provided together when requesting GPU energy.",
        )

    if body.workload is None:
        gpu_section = CombinedSection(status="not_requested", result=None)
    else:
        try:
            energy_res = energy_svc.estimate_gpu_energy(body.workload, body.duration_seconds)  # type: ignore[arg-type]
            gpu_section = CombinedSection(status="predicted", result=energy_res)
        except ModuleUnavailableError as exc:
            gpu_section = CombinedSection(status="unavailable", result={"reason": exc.message})

    # 2. Water accounting section (strictly from body.water, NEVER from gpu_energy)
    water_res = None
    if body.water is None:
        water_section = CombinedSection(status="not_requested", result=None)
    else:
        try:
            water_res = water_svc.account_water(
                scenario_id=body.water.scenario_id,
                it_energy_kwh=body.water.it_energy_kwh,
                it_energy_boundary=body.water.it_energy_boundary,
            )
            tot_status = water_res["total_water"]["status"]
            sec_status = tot_status if tot_status in ("computed", "illustrative") else "unavailable"
            if sec_status == "unavailable" and water_res["site_water"]["status"] == "unconfirmed_basis":
                sec_status = "unconfirmed_basis"
            water_section = CombinedSection(status=sec_status, result=water_res)
        except ModuleUnavailableError as exc:
            water_section = CombinedSection(status="unavailable", result={"reason": exc.message})

    # 3. Scarcity section (from location + water_res.total_water ONLY when total_water is computed or illustrative)
    if body.location is None:
        scarcity_section = CombinedSection(status="not_requested", result=None)
    elif body.water is None:
        scarcity_section = CombinedSection(
            status="unavailable",
            result={"reason": "Water accounting section was not requested; no water total is available for scarcity characterization."},
        )
    elif water_res is None:
        scarcity_section = CombinedSection(
            status="unavailable",
            result={"reason": "Water accounting module is unavailable; cannot characterize scarcity."},
        )
    else:
        tot = water_res["total_water"]
        if tot["status"] not in ("computed", "illustrative") or tot["value_litres"] is None:
            scarcity_section = CombinedSection(
                status="unavailable",
                result={
                    "reason": (
                        f"Total water consumption status is '{tot['status']}': "
                        f"{tot.get('reason') or 'cannot perform AWARE characterization without confirmed or illustrative water consumption.'}"
                    )
                },
            )
        else:
            water_basis = "illustrative_demo" if tot["status"] == "illustrative" else "confirmed_consumption"
            try:
                scarcity_res = aware_svc.characterize(
                    water_consumed_litres=float(tot["value_litres"]),
                    water_basis=water_basis,
                    location=body.location.model_dump(),
                )
                scarcity_section = CombinedSection(
                    status=scarcity_res["status"],
                    result=scarcity_res,
                )
            except ModuleUnavailableError as exc:
                scarcity_section = CombinedSection(status="unavailable", result={"reason": exc.message})

    return CombinedAnalysisResponse(
        gpu_energy=gpu_section,
        water=water_section,
        scarcity=scarcity_section,
        integrity=IntegrityBlock(
            gpu_energy_used_in_water_calculation=False,
            gpu_energy_is_complete_it_energy=False,
        ),
        request_id=request.state.request_id,
    )
