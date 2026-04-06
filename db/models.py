"""
SQLAlchemy models for the land investment management system.
"""

from datetime import datetime
from sqlalchemy import (
    Column, String, Float, Integer, Boolean, DateTime, Text, ForeignKey, create_engine
)
from sqlalchemy.orm import declarative_base, relationship, Session

Base = declarative_base()


class County(Base):
    __tablename__ = "counties"

    id = Column(Integer, primary_key=True, autoincrement=True)
    state = Column(String(50), nullable=False)
    state_abbr = Column(String(2), nullable=False)
    county = Column(String(100), nullable=False)
    str_pct = Column(Float, default=0)
    dom_days = Column(Integer, default=60)
    months_supply = Column(Float, default=12)
    avg_price_per_acre = Column(Float, default=5000)
    entry_price_min = Column(Float, default=1000)
    entry_price_max = Column(Float, default=10000)
    population_trend = Column(String(20), default="stable")
    property_tax_rate = Column(Float, default=1.0)
    notes = Column(Text, default="")
    avoid = Column(Boolean, default=False)
    score = Column(Float, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    parcels = relationship("Parcel", back_populates="county_ref")

    def __repr__(self):
        return f"<County {self.county}, {self.state} score={self.score}>"


class Parcel(Base):
    __tablename__ = "parcels"

    id = Column(Integer, primary_key=True, autoincrement=True)
    county_id = Column(Integer, ForeignKey("counties.id"), nullable=True)
    apn = Column(String(100), nullable=True)          # Assessor Parcel Number
    address = Column(String(255), nullable=True)
    state = Column(String(50), nullable=False)
    county_name = Column(String(100), nullable=False)
    acres = Column(Float, nullable=True)
    asking_price = Column(Float, nullable=True)
    estimated_value = Column(Float, nullable=True)
    price_per_acre = Column(Float, nullable=True)
    listing_url = Column(String(500), nullable=True)
    source = Column(String(50), default="manual")     # manual, landwatch, zillow, etc.
    zoning = Column(String(50), nullable=True)
    road_access = Column(Boolean, nullable=True)
    in_flood_zone = Column(Boolean, nullable=True)
    back_taxes = Column(Float, default=0)
    owner_name = Column(String(255), nullable=True)
    owner_address = Column(String(500), nullable=True)
    owner_out_of_state = Column(Boolean, nullable=True)
    notes = Column(Text, default="")
    status = Column(String(30), default="identified")  # identified, researching, outreach, negotiating, passed
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    county_ref = relationship("County", back_populates="parcels")
    outreach = relationship("Outreach", back_populates="parcel")

    def __repr__(self):
        return f"<Parcel {self.apn or self.address} {self.acres}ac @ ${self.asking_price}>"


class Outreach(Base):
    __tablename__ = "outreach"

    id = Column(Integer, primary_key=True, autoincrement=True)
    parcel_id = Column(Integer, ForeignKey("parcels.id"), nullable=False)
    stage = Column(String(30), default="identified")
    # stages: identified → letter_sent → replied → negotiating → closed_won → closed_lost
    letter_type = Column(String(30), default="blind_offer")  # blind_offer, follow_up
    sent_at = Column(DateTime, nullable=True)
    replied_at = Column(DateTime, nullable=True)
    offer_amount = Column(Float, nullable=True)
    seller_asking = Column(Float, nullable=True)
    contact_name = Column(String(255), nullable=True)
    contact_phone = Column(String(50), nullable=True)
    contact_email = Column(String(255), nullable=True)
    notes = Column(Text, default="")
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    parcel = relationship("Parcel", back_populates="outreach")

    def __repr__(self):
        return f"<Outreach parcel_id={self.parcel_id} stage={self.stage}>"


class Deal(Base):
    __tablename__ = "deals"

    id = Column(Integer, primary_key=True, autoincrement=True)
    parcel_id = Column(Integer, ForeignKey("parcels.id"), nullable=False)
    status = Column(String(30), default="active")
    # statuses: active, under_contract, closed_purchased, listed, sold, closed_lost
    purchase_price = Column(Float, nullable=True)
    purchase_date = Column(DateTime, nullable=True)
    closing_costs = Column(Float, default=500)
    back_taxes_paid = Column(Float, default=0)
    total_invested = Column(Float, nullable=True)
    sale_price = Column(Float, nullable=True)
    sale_date = Column(DateTime, nullable=True)
    exit_strategy = Column(String(30), default="cash")  # cash, owner_finance
    # Owner finance details
    of_down_payment = Column(Float, nullable=True)
    of_monthly = Column(Float, nullable=True)
    of_months = Column(Integer, nullable=True)
    gross_profit = Column(Float, nullable=True)
    notes = Column(Text, default="")
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def calculate_profit(self):
        if self.exit_strategy == "cash" and self.sale_price and self.total_invested:
            return self.sale_price - self.total_invested
        elif self.exit_strategy == "owner_finance" and self.of_down_payment and self.of_monthly and self.of_months:
            total = self.of_down_payment + (self.of_monthly * self.of_months)
            invested = self.total_invested or 0
            return total - invested
        return None

    def __repr__(self):
        return f"<Deal parcel_id={self.parcel_id} status={self.status}>"


def get_engine(db_path: str = None):
    if db_path is None:
        db_path = str(Path(__file__).parent / "land.db")
    return create_engine(f"sqlite:///{db_path}", echo=False)


def init_db(db_path: str = None):
    engine = get_engine(db_path)
    Base.metadata.create_all(engine)
    return engine


from pathlib import Path
