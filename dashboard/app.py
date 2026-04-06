"""
Land Investment Research & Management System — Streamlit Dashboard
Run with: streamlit run dashboard/app.py
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

import json
import streamlit as st
import pandas as pd
from datetime import datetime

from db.models import init_db, County, Parcel, Outreach, Deal, get_engine
from db.seed import seed_counties
from engines.scoring import score_county, score_all, mao_calculator
from engines.county_research import load_target_counties, get_recommended_counties
from outreach.tracker import (
    get_pipeline_summary, get_active_pipeline,
    add_to_pipeline, advance_stage, PIPELINE_STAGES, STAGE_LABELS
)
from outreach.letter_templates import generate_letter
from sqlalchemy.orm import Session


# ─── App config ──────────────────────────────────────────────────────────────

st.set_page_config(
    page_title="Land Investment System",
    page_icon="🏞️",
    layout="wide",
    initial_sidebar_state="expanded",
)

DB_PATH = str(Path(__file__).parent.parent / "db" / "land.db")


@st.cache_resource
def get_db():
    engine = init_db(DB_PATH)
    seed_counties(DB_PATH)
    return engine


engine = get_db()


# ─── Sidebar navigation ───────────────────────────────────────────────────────

st.sidebar.title("🏞️ Land Investor")
st.sidebar.markdown("---")
page = st.sidebar.radio(
    "Navigate",
    ["Market Overview", "Parcel Pipeline", "Outreach Manager", "Deal Calculator", "Add Parcel"],
    label_visibility="collapsed",
)
st.sidebar.markdown("---")
st.sidebar.caption(f"DB: {DB_PATH}")


# ─── Helper ──────────────────────────────────────────────────────────────────

def fmt_usd(v):
    if v is None:
        return "—"
    return f"${v:,.0f}"


def fmt_pct(v):
    if v is None:
        return "—"
    return f"{v:.1f}%"


# ═════════════════════════════════════════════════════════════════════════════
# PAGE 1: Market Overview
# ═════════════════════════════════════════════════════════════════════════════

if page == "Market Overview":
    st.title("🏞️ Market Overview")
    st.markdown("County scorecard based on CMP-6 research — ranked by investment score.")

    raw_counties = load_target_counties()
    scored = score_all(raw_counties)

    # Summary stats
    recommended = [r for r in scored if r.recommended]
    col1, col2, col3 = st.columns(3)
    col1.metric("Total Counties", len(scored))
    col2.metric("Recommended", len(recommended))
    col3.metric("Avoid", len([r for r in scored if not r.recommended]))

    st.markdown("---")

    # Filter controls
    col_a, col_b, col_c = st.columns(3)
    with col_a:
        show_avoid = st.checkbox("Show 'Avoid' counties", value=False)
    with col_b:
        min_score = st.slider("Min score", 0, 100, 30)
    with col_c:
        budget_filter = st.number_input("Max entry price ($)", min_value=0, value=0, step=500)

    # Build dataframe
    rows = []
    for r in scored:
        county_data = next((c for c in raw_counties if c["county"] == r.county and c["state"] == r.state), {})
        if not show_avoid and county_data.get("avoid"):
            continue
        if r.total_score < min_score:
            continue
        if budget_filter > 0 and county_data.get("entry_price_min", 0) > budget_filter:
            continue
        rows.append({
            "County": r.county,
            "State": r.state,
            "Score": r.total_score,
            "STR %": county_data.get("str_pct"),
            "DOM (days)": county_data.get("dom_days"),
            "Mo. Supply": county_data.get("months_supply"),
            "Avg $/acre": county_data.get("avg_price_per_acre"),
            "Entry Min": county_data.get("entry_price_min"),
            "Entry Max": county_data.get("entry_price_max"),
            "Tier": r.tier.title(),
            "Recommended": "✅" if r.recommended else ("⚠️ Avoid" if county_data.get("avoid") else "❌"),
            "Red Flags": ", ".join(r.red_flags) if r.red_flags else "None",
        })

    df = pd.DataFrame(rows)

    def color_score(val):
        if val >= 70:
            return "background-color: #d4edda"
        elif val >= 50:
            return "background-color: #fff3cd"
        else:
            return "background-color: #f8d7da"

    if not df.empty:
        styled = df.style.applymap(color_score, subset=["Score"])
        st.dataframe(styled, use_container_width=True, height=500)

        # Download
        csv = df.to_csv(index=False)
        st.download_button("Download CSV", csv, "county_scorecard.csv", "text/csv")
    else:
        st.info("No counties match current filters.")

    # County detail expander
    st.markdown("---")
    st.subheader("County Detail")
    county_options = [f"{r.county}, {r.state}" for r in scored if show_avoid or not next(
        (c for c in raw_counties if c["county"] == r.county), {}).get("avoid")]
    selected = st.selectbox("Select county", county_options)
    if selected:
        sel_name = selected.split(", ")[0]
        sel_state = ", ".join(selected.split(", ")[1:])
        result = next((r for r in scored if r.county == sel_name), None)
        raw = next((c for c in raw_counties if c["county"] == sel_name), {})
        if result:
            col_x, col_y = st.columns(2)
            with col_x:
                st.metric("Investment Score", f"{result.total_score}/100")
                st.metric("Tier", result.tier.title())
                st.write("**Component Scores:**")
                for k, v in result.component_scores.items():
                    st.progress(int(v), text=f"{k.replace('_', ' ').title()}: {v:.0f}")
            with col_y:
                st.write("**Market Data:**")
                st.write(f"- STR: {raw.get('str_pct')}%")
                st.write(f"- DOM: {raw.get('dom_days')} days")
                st.write(f"- Months of supply: {raw.get('months_supply')}")
                st.write(f"- Avg price/acre: {fmt_usd(raw.get('avg_price_per_acre'))}")
                st.write(f"- Entry range: {fmt_usd(raw.get('entry_price_min'))} – {fmt_usd(raw.get('entry_price_max'))}")
                st.write(f"- Property tax rate: {raw.get('property_tax_rate')}%")
                if result.red_flags:
                    st.warning("⚠️ Red flags: " + " | ".join(result.red_flags))
                st.info(raw.get("notes", ""))


# ═════════════════════════════════════════════════════════════════════════════
# PAGE 2: Parcel Pipeline
# ═════════════════════════════════════════════════════════════════════════════

elif page == "Parcel Pipeline":
    st.title("📋 Parcel Pipeline")

    with Session(engine) as session:
        parcels = session.query(Parcel).order_by(Parcel.updated_at.desc()).all()
        parcel_data = [
            {
                "ID": p.id,
                "APN": p.apn or "—",
                "Address": p.address or "—",
                "County": p.county_name,
                "State": p.state,
                "Acres": p.acres,
                "Asking": fmt_usd(p.asking_price),
                "Est. Value": fmt_usd(p.estimated_value),
                "$/acre": fmt_usd(p.price_per_acre),
                "Status": p.status,
                "Road Access": "✅" if p.road_access else ("❌" if p.road_access is False else "?"),
                "Flood Zone": "⚠️" if p.in_flood_zone else ("✅" if p.in_flood_zone is False else "?"),
                "Notes": p.notes[:80] + "..." if p.notes and len(p.notes) > 80 else (p.notes or ""),
            }
            for p in parcels
        ]

    if parcel_data:
        df = pd.DataFrame(parcel_data)
        st.dataframe(df, use_container_width=True, height=400)
        st.metric("Total Parcels", len(parcel_data))
    else:
        st.info("No parcels yet. Use **Add Parcel** to get started.")

    # Outreach pipeline summary
    st.markdown("---")
    st.subheader("Outreach Pipeline")
    with Session(engine) as session:
        summary = get_pipeline_summary(session)

    cols = st.columns(len(PIPELINE_STAGES))
    for i, stage in enumerate(PIPELINE_STAGES):
        cols[i].metric(STAGE_LABELS[stage], summary.get(stage, 0))

    # Active pipeline table
    with Session(engine) as session:
        active = get_active_pipeline(session)

    if active:
        st.markdown("---")
        st.subheader("Active Outreach")
        active_df = pd.DataFrame(active)[
            ["apn", "county", "state", "acres", "asking_price", "stage_label", "sent_at", "replied_at", "contact_name", "offer_amount"]
        ]
        active_df.columns = ["APN", "County", "State", "Acres", "Asking", "Stage", "Letter Sent", "Replied", "Contact", "Offer"]
        st.dataframe(active_df, use_container_width=True)

        # Stage advance form
        st.markdown("---")
        st.subheader("Advance Pipeline Stage")
        outreach_id = st.number_input("Outreach ID", min_value=1, step=1)
        new_stage = st.selectbox("Move to stage", PIPELINE_STAGES)
        advance_notes = st.text_input("Notes")
        if st.button("Update Stage"):
            with Session(engine) as session:
                try:
                    advance_stage(session, int(outreach_id), new_stage, advance_notes)
                    st.success(f"Updated outreach {outreach_id} to '{new_stage}'")
                    st.rerun()
                except Exception as e:
                    st.error(str(e))


# ═════════════════════════════════════════════════════════════════════════════
# PAGE 3: Outreach Manager
# ═════════════════════════════════════════════════════════════════════════════

elif page == "Outreach Manager":
    st.title("✉️ Outreach Manager")
    st.markdown("Generate blind offer letters and track responses.")

    st.subheader("Sender Information")
    with st.form("sender_info"):
        col1, col2 = st.columns(2)
        with col1:
            sender_name = st.text_input("Your Name", value="[Your Name]")
            sender_address = st.text_input("Street Address", value="[Your Address]")
            sender_city_state_zip = st.text_input("City, State ZIP", value="[City, State ZIP]")
        with col2:
            sender_phone = st.text_input("Phone / Text", value="[Your Phone]")
            sender_email = st.text_input("Email", value="[Your Email]")
        submitted = st.form_submit_button("Save Sender Info")
        if submitted:
            st.session_state["sender_info"] = {
                "sender_name": sender_name,
                "sender_address": sender_address,
                "sender_city_state_zip": sender_city_state_zip,
                "sender_phone": sender_phone,
                "sender_email": sender_email,
            }
            st.success("Sender info saved for this session.")

    st.markdown("---")
    st.subheader("Generate Letter")

    with st.form("letter_gen"):
        col_a, col_b = st.columns(2)
        with col_a:
            apn = st.text_input("APN (Assessor Parcel Number)", value="12-345-678")
            county_name = st.text_input("County", value="Paulding County")
            state = st.text_input("State", value="Ohio")
            property_address = st.text_input("Property Address (optional)", value="")
        with col_b:
            market_value = st.number_input("Est. Market Value ($)", min_value=100.0, value=8000.0, step=500.0)
            offer_pct = st.slider("Offer % of market value", 20, 50, 35)
            letter_type = st.selectbox("Letter Type", ["blind_offer", "follow_up"])
        gen_btn = st.form_submit_button("Generate Letter")

    if gen_btn:
        offer_amt = market_value * (offer_pct / 100)
        sender = st.session_state.get("sender_info", {
            "sender_name": "[Your Name]",
            "sender_address": "[Your Address]",
            "sender_city_state_zip": "[City, State ZIP]",
            "sender_phone": "[Your Phone]",
            "sender_email": "[Your Email]",
        })
        letter = generate_letter(
            template_type=letter_type,
            apn=apn,
            county_name=county_name,
            state=state,
            offer_amount=offer_amt,
            property_address_or_apn=property_address or apn,
            **sender,
        )
        st.subheader("Generated Letter")
        st.text_area("Letter Text (copy to use)", letter, height=500)
        st.download_button("Download as .txt", letter, f"letter_{apn.replace('-','_')}.txt")
        st.info(f"Offer amount: {fmt_usd(offer_amt)} ({offer_pct}% of {fmt_usd(market_value)})")


# ═════════════════════════════════════════════════════════════════════════════
# PAGE 4: Deal Calculator
# ═════════════════════════════════════════════════════════════════════════════

elif page == "Deal Calculator":
    st.title("🧮 Deal Calculator")
    st.markdown("MAO calculator, cash flip and owner-finance profit modeler.")

    col1, col2 = st.columns(2)
    with col1:
        market_value = st.number_input("Estimated Market Value ($)", min_value=100.0, value=8000.0, step=500.0)
        back_taxes = st.number_input("Back Taxes Owed ($)", min_value=0.0, value=0.0, step=100.0)
        closing_costs = st.number_input("Closing Costs ($)", min_value=0.0, value=500.0, step=50.0)
        discount_pct = st.slider("Discount % (MAO formula)", 20, 60, 40) / 100
    with col2:
        st.empty()

    result = mao_calculator(market_value, back_taxes, closing_costs, discount_pct)

    st.markdown("---")
    st.subheader("Results")
    r1, r2, r3 = st.columns(3)
    r1.metric("Max Allowable Offer (MAO)", fmt_usd(result["max_offer"]))
    r2.metric("Cash Flip Gross Profit", fmt_usd(result["gross_profit_cash"]))
    r3.metric("Owner Finance Total Collected", fmt_usd(result["owner_finance"]["total_collected"]))

    st.markdown("---")
    col_cash, col_of = st.columns(2)

    with col_cash:
        st.subheader("Cash Flip")
        cash_sell = market_value * 0.85
        st.write(f"- **Buy at:** {fmt_usd(result['max_offer'])}")
        st.write(f"- **Sell for (cash, ~85%):** {fmt_usd(cash_sell)}")
        st.write(f"- **Closing costs:** {fmt_usd(closing_costs)}")
        gross = cash_sell - result["max_offer"] - closing_costs
        st.metric("Net Profit (cash flip)", fmt_usd(gross))

    with col_of:
        st.subheader("Owner Finance")
        of = result["owner_finance"]
        st.write(f"- **Buy at:** {fmt_usd(result['max_offer'])}")
        st.write(f"- **Down payment:** {fmt_usd(of['down_payment'])}")
        st.write(f"- **Monthly payment:** {fmt_usd(of['monthly'])}")
        st.write(f"- **Term:** {of['months']} months")
        st.write(f"- **Total collected:** {fmt_usd(of['total_collected'])}")
        st.metric("Net Profit (owner finance)", fmt_usd(of["net_profit"]))

    st.markdown("---")
    st.subheader("Profitability Table — Budget Scenarios")

    scenarios = []
    for buy_price in [500, 1000, 2500, 5000, 10000, 20000]:
        r = mao_calculator(buy_price / 0.35, 0, 500, 0.40)
        scenarios.append({
            "Buy Price": fmt_usd(buy_price),
            "Sell (cash ~85%)": fmt_usd(buy_price / 0.35 * 0.85),
            "Cash Profit": fmt_usd(buy_price / 0.35 * 0.85 - buy_price - 500),
            "OF Total": fmt_usd(r["owner_finance"]["total_collected"]),
            "OF Net": fmt_usd(r["owner_finance"]["net_profit"]),
        })
    st.dataframe(pd.DataFrame(scenarios), use_container_width=True)


# ═════════════════════════════════════════════════════════════════════════════
# PAGE 5: Add Parcel
# ═════════════════════════════════════════════════════════════════════════════

elif page == "Add Parcel":
    st.title("➕ Add Parcel")
    st.markdown("Manually add a parcel to research/track.")

    with st.form("add_parcel"):
        col1, col2 = st.columns(2)
        with col1:
            apn = st.text_input("APN *", placeholder="12-345-678-000")
            address = st.text_input("Address", placeholder="123 Rural Road, Paulding OH")
            state = st.text_input("State *", value="Ohio")
            county_name = st.text_input("County *", value="Paulding County")
        with col2:
            acres = st.number_input("Acres", min_value=0.0, value=1.0, step=0.1)
            asking_price = st.number_input("Asking Price ($)", min_value=0.0, value=5000.0)
            estimated_value = st.number_input("Estimated Market Value ($)", min_value=0.0, value=5000.0)
            price_per_acre = st.number_input("Price/Acre ($)", min_value=0.0, value=0.0)

        col3, col4 = st.columns(2)
        with col3:
            road_access = st.selectbox("Road Access", ["Unknown", "Yes", "No"])
            in_flood_zone = st.selectbox("In Flood Zone", ["Unknown", "No", "Yes"])
        with col4:
            owner_name = st.text_input("Owner Name", placeholder="John Smith")
            owner_address = st.text_input("Owner Mailing Address")
            owner_out_of_state = st.selectbox("Owner Out of State", ["Unknown", "Yes", "No"])

        back_taxes = st.number_input("Back Taxes ($)", min_value=0.0, value=0.0)
        listing_url = st.text_input("Listing URL", placeholder="https://www.landwatch.com/...")
        notes = st.text_area("Notes")
        add_to_outreach = st.checkbox("Automatically add to outreach pipeline", value=True)

        submitted = st.form_submit_button("Add Parcel")

    if submitted and apn and state and county_name:
        ppa = price_per_acre if price_per_acre > 0 else (asking_price / acres if acres > 0 else None)
        with Session(engine) as session:
            parcel = Parcel(
                apn=apn,
                address=address or None,
                state=state,
                county_name=county_name,
                acres=acres or None,
                asking_price=asking_price or None,
                estimated_value=estimated_value or None,
                price_per_acre=ppa,
                road_access={"Yes": True, "No": False}.get(road_access),
                in_flood_zone={"Yes": True, "No": False}.get(in_flood_zone),
                owner_name=owner_name or None,
                owner_address=owner_address or None,
                owner_out_of_state={"Yes": True, "No": False}.get(owner_out_of_state),
                back_taxes=back_taxes,
                listing_url=listing_url or None,
                notes=notes,
                source="manual",
                status="identified",
            )
            session.add(parcel)
            session.flush()

            if add_to_outreach:
                add_to_pipeline(session, parcel.id, stage="identified", notes="Added via dashboard")

            session.commit()
            parcel_id = parcel.id

        st.success(f"Parcel added! ID: {parcel_id} — {apn}, {county_name}, {state}")
        if add_to_outreach:
            st.info("Added to outreach pipeline at 'Identified' stage.")
    elif submitted:
        st.warning("Please fill in APN, State, and County at minimum.")
