"""
County research engine — pulls data from free public APIs.

Sources:
- USDA ERS land value data (https://www.ers.usda.gov/data-products/land-values/)
- US Census Bureau population estimates API
- Pre-seeded county data from CMP-6 research
"""

import json
import os
import requests
from pathlib import Path
from typing import Optional


DATA_DIR = Path(__file__).parent.parent / "data"
COUNTIES_FILE = DATA_DIR / "target_counties.json"

# Census Bureau API (no key required for basic queries)
CENSUS_POPULATION_URL = (
    "https://api.census.gov/data/2022/acs/acs5"
    "?get=NAME,B01003_001E"
    "&for=county:{county_fips}"
    "&in=state:{state_fips}"
)

# USDA ERS — state-level land values (free, no auth)
USDA_LAND_VALUES_URL = (
    "https://api.ers.usda.gov/data/arms/farmlandValues"
    "?api_key=DEMO_KEY&year=2023&state={state_abbr}"
)


def load_target_counties() -> list[dict]:
    """Load pre-seeded county data from CMP-6 research."""
    with open(COUNTIES_FILE) as f:
        return json.load(f)


def save_target_counties(counties: list[dict]):
    """Persist updated county data."""
    with open(COUNTIES_FILE, "w") as f:
        json.dump(counties, f, indent=2)


def fetch_usda_land_values(state_abbr: str) -> Optional[float]:
    """
    Fetch USDA ERS state-level land value ($/acre).
    Returns avg $/acre or None on failure.
    """
    try:
        url = f"https://api.ers.usda.gov/data/arms/farmlandValues?api_key=DEMO_KEY&year=2023&state={state_abbr}"
        resp = requests.get(url, timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            # USDA ERS returns nested data — extract value per acre
            items = data.get("data", [])
            if items:
                return float(items[0].get("value", 0))
    except Exception:
        pass
    return None


def fetch_census_population(state_fips: str, county_fips: str, census_api_key: str = "") -> Optional[int]:
    """
    Fetch county population from Census ACS 5-year estimates.
    Returns population int or None on failure.
    """
    try:
        key_param = f"&key={census_api_key}" if census_api_key else ""
        url = (
            f"https://api.census.gov/data/2022/acs/acs5"
            f"?get=NAME,B01003_001E"
            f"&for=county:{county_fips}"
            f"&in=state:{state_fips}"
            f"{key_param}"
        )
        resp = requests.get(url, timeout=10)
        if resp.status_code == 200:
            rows = resp.json()
            if len(rows) > 1:
                return int(rows[1][1])  # [header_row, data_row][population_col]
    except Exception:
        pass
    return None


def enrich_county_with_api_data(county: dict) -> dict:
    """
    Attempt to enrich a county record with live API data.
    Falls back to existing data on any failure.
    """
    enriched = county.copy()

    # Try USDA land values
    usda_value = fetch_usda_land_values(county.get("state_abbr", ""))
    if usda_value and usda_value > 0:
        enriched["usda_avg_price_per_acre"] = usda_value

    return enriched


def get_county_summary(county: dict) -> str:
    """Return a human-readable summary of a county."""
    avoid = " ⚠️ AVOID" if county.get("avoid") else ""
    return (
        f"{county['county']}, {county['state']}{avoid}\n"
        f"  Entry: ${county['entry_price_min']:,}–${county['entry_price_max']:,} | "
        f"STR: {county['str_pct']}% | "
        f"DOM: {county['dom_days']} days | "
        f"Supply: {county['months_supply']} mo\n"
        f"  Notes: {county['notes']}"
    )


def filter_by_budget(counties: list[dict], budget: float) -> list[dict]:
    """Return counties where entry_price_min <= budget."""
    return [c for c in counties if c.get("entry_price_min", 0) <= budget and not c.get("avoid")]


def get_recommended_counties(budget: Optional[float] = None) -> list[dict]:
    """
    Return recommended counties, optionally filtered by budget.
    Excludes counties marked avoid=True.
    """
    counties = load_target_counties()
    if budget:
        return filter_by_budget(counties, budget)
    return [c for c in counties if not c.get("avoid")]


if __name__ == "__main__":
    counties = get_recommended_counties()
    print(f"\n{'='*60}")
    print(f"RECOMMENDED TARGET COUNTIES ({len(counties)} total)")
    print(f"{'='*60}\n")
    for c in counties:
        print(get_county_summary(c))
        print()
