# create financial mock data

# Synthetic demonstration dataset.
# Values are illustrative only and do not represent real firms.

from pathlib import Path
import pandas as pd


# to define current working directory
# os.chdir(r"U:\global_firm_data_infra")
# print(Path.cwd())



ROOT = Path.cwd()
#print(Path.cwd())
DATA = ROOT / "data" / "mock_data"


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

print("Saved to:", DATA / "financial.csv")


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

print("Saved to:", DATA / "ownership.csv")