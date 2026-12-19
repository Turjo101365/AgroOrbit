"""District name spellings. Canonical names are the current official ones (as in dataset 2). No heavy imports."""

ALIASES = {"Barisal": "Barishal", "Bogra": "Bogura", "Nawabganj": "Chapainawabganj", "Chapai Nawabganj": "Chapainawabganj",
           "Chittagong": "Chattogram", "Comilla": "Cumilla", "Gaibanda": "Gaibandha", "Jessore": "Jashore",
           "Jhalakhati": "Jhalakathi", "Jhalokati": "Jhalakathi", "Jhalokathi": "Jhalakathi", "Maulvibazar": "Moulvibazar",
           "Netrokona": "Netrakona", "Brahamanbaria": "Brahmanbaria", "Coxs Bazar": "Cox's Bazar",
           "Cox'S Bazar": "Cox's Bazar", "Khagrachari": "Khagrachhari", "Kishoregonj": "Kishoreganj",
           "Narshingdi": "Narsingdi", "Sirajgonj": "Sirajganj", "Panchagar": "Panchagarh"}
_FOLDED = {k.lower(): v for k, v in ALIASES.items()}


def canon(name: str) -> str:
    """Canonical spelling for a district name; unknown names come back trimmed and unchanged."""
    name = " ".join(name.split())
    return ALIASES.get(name) or _FOLDED.get(name.lower()) or name
