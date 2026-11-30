"""Latin America country metadata."""

LATAM = {
    "ARG": "Argentina", "BOL": "Bolivia", "BRA": "Brazil", "CHL": "Chile", "COL": "Colombia",
    "CRI": "Costa Rica", "DOM": "Dominican Rep.", "ECU": "Ecuador", "GTM": "Guatemala",
    "HND": "Honduras", "MEX": "Mexico", "NIC": "Nicaragua", "PAN": "Panama", "PER": "Peru",
    "PRY": "Paraguay", "SLV": "El Salvador", "URY": "Uruguay", "VEN": "Venezuela",
}
LATAM_CODES = list(LATAM)

# Larger economies used for "peer" line charts
PEERS = ["COL", "BRA", "MEX", "CHL", "PER", "ARG"]

# Regional aggregates in the World Bank API
WB_LAC = "LCN"   # Latin America & Caribbean
WB_OECD = "OED"  # OECD members

FLAGS = {
    "ARG": "🇦🇷", "BOL": "🇧🇴", "BRA": "🇧🇷", "CHL": "🇨🇱", "COL": "🇨🇴", "CRI": "🇨🇷",
    "DOM": "🇩🇴", "ECU": "🇪🇨", "GTM": "🇬🇹", "HND": "🇭🇳", "MEX": "🇲🇽", "NIC": "🇳🇮",
    "PAN": "🇵🇦", "PER": "🇵🇪", "PRY": "🇵🇾", "SLV": "🇸🇻", "URY": "🇺🇾", "VEN": "🇻🇪",
}


def name(iso3: str) -> str:
    return LATAM.get(iso3, {"LCN": "Latin America", "OED": "OECD"}.get(iso3, iso3))
