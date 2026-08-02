"""Core sporting TTV pipeline orchestrating §§2.1–2.8 factors."""

from __future__ import annotations

from app.engine import factors, positional
from app.schemas.valuation import (
    FactorBreakdown,
    ValuationRequest,
    ValuationResponse,
)


def calculate_sporting_ttv(request: ValuationRequest) -> ValuationResponse:
    """Compute sporting TTV from positional score and adjustment factors.

    Sporting_TTV =
        (league_value_anchor × positional_score)
        × age_multiplier
        × ETI
        × medical_discount
        × versatility_VM
        × human_index
        × contract_factor
        × market_adjuster
    """
    pos_score = positional.positional_score(
        request.position_group,
        defender_metrics=request.defender_metrics,
        attacker_metrics=request.attacker_metrics,
    )
    positional_base = request.league_value_anchor * pos_score

    age_m = factors.age_curve_multiplier(request.age, request.yoy_performance_gain)
    eti = factors.early_trait_index(request.eti)
    medical = factors.medical_discount(request.medical)
    vm = factors.versatility_vm(request.secondary_position_count)
    hi = factors.human_index(request.human_index_score)
    contract = factors.contract_factor(request.contract.remaining_months)
    bias = factors.buyer_wealth_bias(
        request.market.buyer_revenue,
        request.market.average_revenue_league,
    )
    market = factors.market_adjuster(
        request.market.buyer_revenue,
        request.market.average_revenue_league,
    )

    sporting_ttv = (
        positional_base * age_m * eti * medical * vm * hi * contract * market
    )

    breakdown = FactorBreakdown(
        positional_score=pos_score,
        positional_base=positional_base,
        age_multiplier=age_m,
        eti=eti,
        medical_discount=medical,
        versatility_vm=vm,
        human_index=hi,
        contract_factor=contract,
        market_adjuster=market,
        buyer_wealth_bias=bias,
    )
    return ValuationResponse(
        sporting_ttv=sporting_ttv,
        algorithm_version=request.algorithm_version,
        factors=breakdown,
    )
