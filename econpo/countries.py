"""Latin America country metadata (Spanish names)."""

LATAM = {
    "ARG": "Argentina", "BOL": "Bolivia", "BRA": "Brasil", "CHL": "Chile", "COL": "Colombia",
    "CRI": "Costa Rica", "DOM": "Rep. Dominicana", "ECU": "Ecuador", "GTM": "Guatemala",
    "HND": "Honduras", "MEX": "México", "NIC": "Nicaragua", "PAN": "Panamá", "PER": "Perú",
    "PRY": "Paraguay", "SLV": "El Salvador", "URY": "Uruguay", "VEN": "Venezuela",
}
LATAM_CODES = list(LATAM)

# Larger economies used for "peer" line charts
PEERS = ["COL", "BRA", "MEX", "CHL", "PER", "ARG"]

# Regional aggregates in the World Bank API
WB_LAC = "LCN"   # Latin America & Caribbean
WB_OECD = "OED"  # OECD members


def name(iso3: str) -> str:
    return LATAM.get(iso3, {"LCN": "América Latina", "OED": "OCDE"}.get(iso3, iso3))
