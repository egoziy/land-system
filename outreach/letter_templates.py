"""
Jinja2-based letter templates for seller outreach.
Generates blind offer letters for land sellers.
"""

from datetime import date
from jinja2 import Template


BLIND_OFFER_TEMPLATE = Template("""
{{ sender_name }}
{{ sender_address }}
{{ sender_city_state_zip }}
{{ today }}

RE: Your property at {{ property_address_or_apn }}
{{ county_name }} County, {{ state }}

Dear Property Owner,

My name is {{ sender_name }}, and I am a real estate investor interested in purchasing land in {{ county_name }} County.

I came across your property — APN: {{ apn }} — and I am writing to express my interest in making you a cash offer.

I understand you may not be actively looking to sell, but I wanted to reach out directly because:

✓ I pay CASH — no bank financing delays
✓ I cover ALL closing costs
✓ We can close in as little as 30 days, or on your timeline
✓ No real estate agent commissions

My initial offer for your property is approximately: **${{ "{:,.0f}".format(offer_amount) }}**

This is a preliminary offer based on limited information. If you are interested in discussing further, I am happy to learn more about the property and potentially adjust.

To respond, please:
- Call or text: {{ sender_phone }}
- Email: {{ sender_email }}

If this property is not something you wish to sell at this time, I completely understand. Please feel free to discard this letter.

Thank you for your time. I look forward to the possibility of working with you.

Sincerely,

{{ sender_name }}
{{ sender_phone }}
{{ sender_email }}

P.S. — If you know of anyone else looking to sell land in {{ county_name }} County, I would appreciate the referral!
""".strip())


FOLLOW_UP_TEMPLATE = Template("""
{{ sender_name }}
{{ sender_address }}
{{ sender_city_state_zip }}
{{ today }}

RE: Follow-up — Your property {{ property_address_or_apn }}
{{ county_name }} County, {{ state }}

Dear Property Owner,

I am following up on a letter I sent you recently regarding your property (APN: {{ apn }}).

I understand you may be busy, so I wanted to reach out one more time. I am still very interested in purchasing your property for cash and covering all closing costs.

My offer of approximately ${{ "{:,.0f}".format(offer_amount) }} still stands.

If you have any questions or would like to discuss, please don't hesitate to contact me:

{{ sender_name }}
Phone/Text: {{ sender_phone }}
Email: {{ sender_email }}

Sincerely,
{{ sender_name }}
""".strip())


def generate_letter(
    template_type: str,
    apn: str,
    county_name: str,
    state: str,
    offer_amount: float,
    sender_name: str,
    sender_address: str,
    sender_city_state_zip: str,
    sender_phone: str,
    sender_email: str,
    property_address_or_apn: str = None,
) -> str:
    """Generate an outreach letter from template."""
    context = {
        "apn": apn,
        "county_name": county_name,
        "state": state,
        "offer_amount": offer_amount,
        "sender_name": sender_name,
        "sender_address": sender_address,
        "sender_city_state_zip": sender_city_state_zip,
        "sender_phone": sender_phone,
        "sender_email": sender_email,
        "property_address_or_apn": property_address_or_apn or f"APN {apn}",
        "today": date.today().strftime("%B %d, %Y"),
    }

    if template_type == "blind_offer":
        return BLIND_OFFER_TEMPLATE.render(**context)
    elif template_type == "follow_up":
        return FOLLOW_UP_TEMPLATE.render(**context)
    else:
        raise ValueError(f"Unknown template type: {template_type}")


def generate_bulk_letters(parcels: list[dict], sender_info: dict, template_type: str = "blind_offer") -> list[dict]:
    """
    Generate letters for a list of parcel dicts.
    Each parcel dict needs: apn, county_name, state, asking_price (for MAO calculation).
    Returns list of {parcel_id, letter_text} dicts.
    """
    results = []
    for p in parcels:
        # MAO: 40% of asking price as initial offer estimate
        offer = (p.get("asking_price") or p.get("estimated_value") or 5000) * 0.35
        letter = generate_letter(
            template_type=template_type,
            apn=p.get("apn", "N/A"),
            county_name=p.get("county_name", ""),
            state=p.get("state", ""),
            offer_amount=offer,
            property_address_or_apn=p.get("address", p.get("apn", "N/A")),
            **sender_info,
        )
        results.append({
            "parcel_id": p.get("id"),
            "apn": p.get("apn"),
            "county": p.get("county_name"),
            "offer_amount": offer,
            "letter_text": letter,
        })
    return results
