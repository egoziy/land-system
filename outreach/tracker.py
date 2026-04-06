"""
Outreach pipeline tracker — CRM logic for seller outreach.
"""

from datetime import datetime
from typing import Optional
from sqlalchemy.orm import Session

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from db.models import Outreach, Parcel, get_engine


PIPELINE_STAGES = [
    "identified",
    "letter_sent",
    "replied",
    "negotiating",
    "closed_won",
    "closed_lost",
]

STAGE_LABELS = {
    "identified": "Identified",
    "letter_sent": "Letter Sent",
    "replied": "Replied",
    "negotiating": "Negotiating",
    "closed_won": "Closed (Won)",
    "closed_lost": "Closed (Lost)",
}


def get_pipeline_summary(session: Session) -> dict:
    """Return counts per stage."""
    from sqlalchemy import func
    rows = (
        session.query(Outreach.stage, func.count(Outreach.id))
        .group_by(Outreach.stage)
        .all()
    )
    summary = {stage: 0 for stage in PIPELINE_STAGES}
    for stage, count in rows:
        summary[stage] = count
    return summary


def add_to_pipeline(
    session: Session,
    parcel_id: int,
    stage: str = "identified",
    notes: str = "",
) -> Outreach:
    """Add a parcel to the outreach pipeline."""
    outreach = Outreach(
        parcel_id=parcel_id,
        stage=stage,
        notes=notes,
    )
    session.add(outreach)
    session.commit()
    session.refresh(outreach)
    return outreach


def advance_stage(
    session: Session,
    outreach_id: int,
    new_stage: str,
    notes: str = "",
    contact_name: str = None,
    contact_phone: str = None,
    contact_email: str = None,
    offer_amount: float = None,
    seller_asking: float = None,
) -> Outreach:
    """Move an outreach record to the next stage."""
    outreach = session.get(Outreach, outreach_id)
    if not outreach:
        raise ValueError(f"Outreach {outreach_id} not found")

    outreach.stage = new_stage
    if notes:
        outreach.notes = (outreach.notes or "") + f"\n[{datetime.utcnow().strftime('%Y-%m-%d')}] {notes}"
    if new_stage == "letter_sent":
        outreach.sent_at = datetime.utcnow()
    if new_stage == "replied":
        outreach.replied_at = datetime.utcnow()
    if contact_name:
        outreach.contact_name = contact_name
    if contact_phone:
        outreach.contact_phone = contact_phone
    if contact_email:
        outreach.contact_email = contact_email
    if offer_amount:
        outreach.offer_amount = offer_amount
    if seller_asking:
        outreach.seller_asking = seller_asking

    session.commit()
    session.refresh(outreach)
    return outreach


def get_active_pipeline(session: Session) -> list[dict]:
    """Return all non-closed outreach records with parcel info."""
    records = (
        session.query(Outreach, Parcel)
        .join(Parcel, Outreach.parcel_id == Parcel.id)
        .filter(Outreach.stage.notin_(["closed_won", "closed_lost"]))
        .order_by(Outreach.updated_at.desc())
        .all()
    )
    result = []
    for o, p in records:
        result.append({
            "outreach_id": o.id,
            "parcel_id": p.id,
            "apn": p.apn,
            "address": p.address or p.apn,
            "county": p.county_name,
            "state": p.state,
            "acres": p.acres,
            "asking_price": p.asking_price,
            "stage": o.stage,
            "stage_label": STAGE_LABELS.get(o.stage, o.stage),
            "sent_at": o.sent_at,
            "replied_at": o.replied_at,
            "contact_name": o.contact_name,
            "offer_amount": o.offer_amount,
            "seller_asking": o.seller_asking,
            "notes": o.notes,
            "updated_at": o.updated_at,
        })
    return result
