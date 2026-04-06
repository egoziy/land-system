"""
Seed the database with county data from CMP-6 research.
Run once on first setup.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from db.models import County, init_db
from engines.scoring import score_county
from sqlalchemy.orm import Session


def seed_counties(db_path: str = None):
    engine = init_db(db_path)
    data_file = Path(__file__).parent.parent / "data" / "target_counties.json"

    with open(data_file) as f:
        counties_data = json.load(f)

    with Session(engine) as session:
        existing = session.query(County).count()
        if existing > 0:
            print(f"Database already has {existing} counties. Skipping seed.")
            return

        for c in counties_data:
            result = score_county(c)
            county = County(
                state=c["state"],
                state_abbr=c["state_abbr"],
                county=c["county"],
                str_pct=c["str_pct"],
                dom_days=c["dom_days"],
                months_supply=c["months_supply"],
                avg_price_per_acre=c["avg_price_per_acre"],
                entry_price_min=c["entry_price_min"],
                entry_price_max=c["entry_price_max"],
                population_trend=c["population_trend"],
                property_tax_rate=c["property_tax_rate"],
                notes=c["notes"],
                avoid=c.get("avoid", False),
                score=result.total_score,
            )
            session.add(county)

        session.commit()
        print(f"Seeded {len(counties_data)} counties.")


if __name__ == "__main__":
    seed_counties()
    print("Database initialized and seeded.")
