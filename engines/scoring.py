"""
County scoring engine for land investment research.
Weights based on CMP-6 market research criteria.
"""

from dataclasses import dataclass
from typing import Optional


WEIGHTS = {
    "str_pct": 0.30,        # Sell-Through Rate
    "dom_days": 0.20,       # Days on Market (inverted — lower is better)
    "avg_price_per_acre": 0.15,  # Price per acre (inverted — lower = cheaper entry)
    "population_trend": 0.15,   # Population trend (growing > stable > declining)
    "property_tax_rate": 0.10,  # Tax rate (inverted — lower is better)
    "months_supply": 0.10,      # Months of supply (inverted — lower is better)
}

POPULATION_TREND_SCORES = {
    "growing": 100,
    "stable": 60,
    "declining": 10,
}


@dataclass
class ScoringResult:
    county: str
    state: str
    total_score: float
    component_scores: dict
    tier: str  # "beginner", "intermediate", "scaling"
    recommended: bool
    red_flags: list[str]


def _normalize_inverted(value: float, worst: float, best: float) -> float:
    """Normalize where lower value = higher score."""
    if worst == best:
        return 50.0
    score = (worst - value) / (worst - best) * 100
    return max(0.0, min(100.0, score))


def _normalize(value: float, worst: float, best: float) -> float:
    """Normalize where higher value = higher score."""
    if worst == best:
        return 50.0
    score = (value - worst) / (best - worst) * 100
    return max(0.0, min(100.0, score))


def score_county(county_data: dict) -> ScoringResult:
    """Score a county dict from target_counties.json."""
    components = {}

    # STR: higher is better, 100% is best, 1% is worst
    components["str_pct"] = _normalize(county_data.get("str_pct", 0), worst=1.0, best=100.0)

    # DOM: lower is better, 24 days is best, 180+ is worst
    components["dom_days"] = _normalize_inverted(county_data.get("dom_days", 120), worst=180, best=24)

    # Price per acre: lower is better for entry-level (best=500, worst=20000)
    components["avg_price_per_acre"] = _normalize_inverted(
        county_data.get("avg_price_per_acre", 5000), worst=20000, best=500
    )

    # Population trend
    trend = county_data.get("population_trend", "stable")
    components["population_trend"] = POPULATION_TREND_SCORES.get(trend, 50)

    # Property tax rate: lower is better (best=0.3%, worst=2%)
    components["property_tax_rate"] = _normalize_inverted(
        county_data.get("property_tax_rate", 1.0), worst=2.0, best=0.3
    )

    # Months of supply: lower is better (best=2, worst=60)
    components["months_supply"] = _normalize_inverted(
        county_data.get("months_supply", 12), worst=60, best=2
    )

    # Weighted total
    total = sum(components[k] * WEIGHTS[k] for k in WEIGHTS)

    # Determine investment tier based on entry price
    entry_min = county_data.get("entry_price_min", 1000)
    if entry_min <= 1000:
        tier = "beginner"
    elif entry_min <= 5000:
        tier = "intermediate"
    else:
        tier = "scaling"

    # Red flags
    red_flags = []
    if county_data.get("avoid"):
        red_flags.append("Marked as AVOID — oversaturated market")
    if county_data.get("str_pct", 100) < 2:
        red_flags.append("STR below 2% — very weak sell-through")
    if county_data.get("months_supply", 0) > 24:
        red_flags.append(f"Months of supply = {county_data['months_supply']} — severe oversupply")
    if county_data.get("dom_days", 0) > 120:
        red_flags.append(f"DOM = {county_data['dom_days']} days — very slow market")

    recommended = total >= 50 and not county_data.get("avoid") and len(red_flags) == 0

    return ScoringResult(
        county=county_data["county"],
        state=county_data["state"],
        total_score=round(total, 1),
        component_scores={k: round(v, 1) for k, v in components.items()},
        tier=tier,
        recommended=recommended,
        red_flags=red_flags,
    )


def score_all(counties: list[dict]) -> list[ScoringResult]:
    """Score and sort all counties, recommended first."""
    results = [score_county(c) for c in counties]
    return sorted(results, key=lambda r: (-int(r.recommended), -r.total_score))


def mao_calculator(
    market_value: float,
    back_taxes: float = 0.0,
    closing_costs: float = 500.0,
    discount_pct: float = 0.40,
) -> dict:
    """
    Maximum Allowable Offer calculator.
    Formula: (Market Value × discount_pct) - (Back Taxes + Closing Costs)
    """
    mao = (market_value * discount_pct) - (back_taxes + closing_costs)
    cash_flip_sell = market_value * 0.85  # typical cash buyer discount
    owner_finance_down = max(300, market_value * 0.05)
    owner_finance_monthly = market_value * 0.01  # ~1% monthly
    owner_finance_months = 60
    owner_finance_total = owner_finance_down + (owner_finance_monthly * owner_finance_months)

    return {
        "market_value": market_value,
        "max_offer": max(0, round(mao, 2)),
        "gross_profit_cash": round(cash_flip_sell - mao - closing_costs, 2),
        "owner_finance": {
            "down_payment": round(owner_finance_down, 2),
            "monthly": round(owner_finance_monthly, 2),
            "months": owner_finance_months,
            "total_collected": round(owner_finance_total, 2),
            "net_profit": round(owner_finance_total - mao - closing_costs, 2),
        },
    }
