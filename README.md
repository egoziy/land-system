# Land Investment Research & Management System

Automated system for land flipping research, seller outreach, and deal management.
Built for the land investment business model (CMP-5/CMP-7).

## Features

- **Market Overview** — county scorecard ranked by investment score, pre-loaded with top picks from research
- **Parcel Pipeline** — track parcels from identified → due diligence → outreach → closed
- **Outreach Manager** — generate blind offer letters, track responses, manage pipeline stages
- **Deal Calculator** — MAO calculator, cash flip vs. owner finance profit modeler
- **Add Parcel** — manually add parcels to track

## Quick Start

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Run the dashboard
streamlit run dashboard/app.py
```

The app will open in your browser at http://localhost:8501.
The SQLite database is created automatically at `db/land.db` and seeded with target counties from market research.

## Project Structure

```
land-system/
├── data/
│   └── target_counties.json      # Pre-seeded from CMP-6 research (14 counties)
├── db/
│   ├── models.py                  # SQLAlchemy models (County, Parcel, Outreach, Deal)
│   └── seed.py                   # Database seed script
├── engines/
│   ├── county_research.py        # API integrations (USDA, Census)
│   └── scoring.py                # County scoring model + MAO calculator
├── outreach/
│   ├── letter_templates.py       # Jinja2 blind offer letter templates
│   └── tracker.py                # Outreach pipeline CRM logic
├── dashboard/
│   └── app.py                    # Streamlit multi-page dashboard
├── requirements.txt
└── README.md
```

## Target Counties (Pre-loaded)

From CMP-6 research — ranked by investment score:

| Rank | County | State | STR | Entry Price |
|------|--------|-------|-----|-------------|
| 1 | Paulding County | Ohio | 100% | $3K–$15K |
| 2 | Tuscarawas County | Ohio | 28.95% | $3K–$15K |
| 3 | Brunswick County | NC | 25% | $2K–$8K |
| 4 | Trousdale County | TN | 18% | $3K–$10K |
| 5 | Valencia County | NM | 10% | $500–$3K |
| 6 | Apache County | AZ | 9% | $500–$5K |

## Scoring Model

Counties are scored 0–100 based on:

| Factor | Weight |
|--------|--------|
| Sell-Through Rate | 30% |
| Days on Market | 20% |
| Avg price/acre | 15% |
| Population trend | 15% |
| Property tax rate | 10% |
| Months of supply | 10% |

## MAO Formula

```
Max Allowable Offer = (Market Value × 40%) - (Back Taxes + Closing Costs)
```

## Outreach Pipeline Stages

```
identified → letter_sent → replied → negotiating → closed_won / closed_lost
```

## Next Steps (Phase 2)

- LandWatch scraper (Selenium) for automated parcel discovery
- Automated bulk letter PDF generation
- CSV export for mail merge services (PostcardMania, Click2Mail)
- PropStream / DataTree API integration for owner data
