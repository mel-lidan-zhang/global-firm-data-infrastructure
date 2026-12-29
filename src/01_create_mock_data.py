"""Create the mock input files in data/mock_data/.

Synthetic demonstration dataset: every firm name and number is made up
and does not represent a real firm.

Run from any directory:  python src/01_create_mock_data.py
"""

from pathlib import Path
import pandas as pd


# Paths are relative to the repository root, not the current directory
ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "mock_data"
DATA.mkdir(parents=True, exist_ok=True)


#-----------------------------------------
# CREATE FINANCIAL RAW DATA
#-----------------------------------------

financial = pd.DataFrame({
    "firm_name": [
        "Demo Firm 1", "Demo Firm 1",
        "Demo Firm 2", "Demo Firm 2",
        "Demo Parent A", "Demo Parent A",
        "Demo Parent B", "Demo Parent B",
        "Demo Parent C", "Demo Parent C"
    ],
    "country": [
        "US", "US",
        "DE", "DE",
        "CN", "CN",
        "US", "US",
        "MX", "MX"
    ],
    "year": [
        2020, 2021,
        2020, 2021,
        2020, 2021,
        2020, 2021,
        2020, 2021
    ],
    "reporting_scope": [
        "consolidated", "consolidated",
        "unconsolidated", "unconsolidated",
        "consolidated", "consolidated",
        "consolidated", "consolidated",
        "consolidated", "consolidated"
    ],
    "profit": [
        100, 80,
        105, 130,
        400, 420,
        700, 730,
        900, 950
    ],
    "tax": [
        25, 18,
        28, 35,
        80, 90,
        140, 150,
        180, 190
    ],
    "assets": [
        500, 520,
        900, 1100,
        10000, 10500,
        30000, 32000,
        60000, 65000
    ]
})


financial.to_csv(DATA / "financial.csv", index=False)

print("Wrote:", (DATA / "financial.csv").relative_to(ROOT).as_posix())


#-----------------------------------------
# CREATE OWNERSHIP RAW DATA
#-----------------------------------------

ownership = pd.DataFrame({
    "parent_name": ["Demo Parent A", "Demo Parent A", "Demo Parent B", "Demo Parent C", "Demo Parent C"],
    "subsidiary_name": ["Demo Firm 1", "Demo Firm 1", "Demo Firm 1", "Demo Firm 2", "Demo Firm 2"],
    "parent_country": ["CN", "CN", "US", "MX", "MX"],
    "subsidiary_country": ["US", "US", "US", "DE", "DE"],
    "year": [2020, 2021, 2021, 2020, 2021],
    "ownership_share": [0.75, 0.60, 0.40, 0.80, 0.80]
})

ownership.to_csv(DATA / "ownership.csv", index=False)

print("Wrote:", (DATA / "ownership.csv").relative_to(ROOT).as_posix())
