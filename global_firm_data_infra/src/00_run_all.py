
# STATUS: Financial data loaded and schema validated.
# DATE: [2/3/2026] - [2/10/2026]
# Manipulate Financial Dataset

from pathlib import Path
import pandas as pd
import os

# to define current working directory
os.chdir(r"U:\global_firm_data_infra")
# print(Path.cwd())
ROOT = Path.cwd()
# ROOT = Path(__file__).resolve().parents[1]


#print(Path.cwd())
DATA = ROOT / "data" / "mock_data"
#print(DATA)


#-----------------------------------------
# DEF
#-----------------------------------------

def standardize_firm_name(series):
    return(
        series.astype(str)
        .str.strip()
        .str.lower()
        .str.replace(r"\s+", " ", regex=True)        
        )

#-----------------------------------------
# ClEAN FINANCIAL DATA - version 1
#-----------------------------------------

# load financial dataset
financial = pd.read_csv(DATA / "financial.csv")
#print(financial.head())
#print(financial.columns)


# Validate variables exist in dataset
required_cols = {"firm_name", "country", "year", "reporting_scope"}
missing = required_cols - set(financial.columns)
if missing: 
    raise ValueError(f"Missing required columns: {sorted(missing)}")


# Standardize firm names
financial["firm_name_raw"] = financial["firm_name"]
financial["firm_name_std"] = standardize_firm_name(financial["firm_name"])
print(financial[["firm_name_raw","firm_name_std"]].head())


# Apply rules for consolidation
valid_scopes = {"consolidated", "unconsolidated"}
financial = financial[financial["reporting_scope"].isin(valid_scopes)].copy()
#print(financial["reporting_scope"].value_counts())


# Required non-missing core vars 
required_core = [c for c in ["profit", "assets", "asset"] if c in financial.columns]

# normalize asset -> assets
if "asset" in financial.columns and "assets" not in financial.columns: 
    financial = financial.rename(columns={"asset": "assets"})

financial = financial.dropna(subset=required_core)

print("Rows after filters:", len(financial))


# create a synthetic master firm id
financial["master_firm_id"] = financial.groupby(
    ["country", "firm_name_std"]
).ngroup() + 1
print(financial[["master_firm_id","country", "firm_name_raw", "year"]].sort_values(["master_firm_id","year"]))


# first output file 
OUT = ROOT / "outputs"
OUT.mkdir(exist_ok=True)

panel_cols = ["master_firm_id", "country", "year", "firm_name_raw", "firm_name_std", "reporting_scope", "profit", "tax", "assets"]
panel = financial[panel_cols].sort_values(["master_firm_id", "year"]).reset_index(drop=True)

panel.to_csv(OUT / "firm_panel_financial.csv", index=False)
print("Wrote outputs/firm_panel_v1.csv")
print(panel.head())


#-----------------------------------------
# ClEAN OWNERSHIP DATA 
#-----------------------------------------

ownership = pd.read_csv(DATA / "ownership.csv")
#print(ownership.head())
#print(ownership.columns)

# Validate variables exist in dataset
required_own = {"parent_name", "subsidiary_name", "parent_country", "subsidiary_country", "year", "ownership_share"}
missing_own = required_own - set(ownership.columns)
if missing_own: 
    raise ValueError(f"ownership.csv missing_own columns: {sorted(missing_own)}")


# Standardize names
ownership["parent_name_raw"] = ownership["parent_name"]
ownership["parent_name_std"] = standardize_firm_name(ownership["parent_name"])
ownership["subsidiary_name_std"] = standardize_firm_name(ownership["subsidiary_name"])



#-----------------------------------------
# MERGE - version 2 
#-----------------------------------------

# merge the ownership with id_map for both parent and subsidiary

id_map = financial[["country", "firm_name_std", "master_firm_id"]].drop_duplicates()

ownership_sub = ownership.merge(
    id_map, 
    left_on= ["subsidiary_country", "subsidiary_name_std"], 
    right_on= ["country", "firm_name_std"], 
    how="left",
    validate="m:1"
).rename(columns={"master_firm_id" :"sub_master_firm_id"}).drop(columns=["country", "firm_name_std"])


ownership_both = ownership_sub.merge(
    id_map, 
    left_on= ["parent_country", "parent_name_std"], 
    right_on= ["country", "firm_name_std"], 
    how="left",
    validate="m:1"
).rename(columns={"master_firm_id" : "parent_master_firm_id"}).drop(columns=["country", "firm_name_std"])


sub_match_rate = ownership_sub["sub_master_firm_id"].notna().mean()
par_match_rate = ownership_both["parent_master_firm_id"].notna().mean()

print(f"Ownership match rate to sub_master_firm_id: {sub_match_rate:.1%}")
print(f"Ownership match rate to parent_master_firm_id: {par_match_rate:.1%}")




# collapse ownership to avoid row explosions - find the top (largest) parent firm for each subsidiary in each year
own_top = (
    ownership_both.dropna(subset=["sub_master_firm_id"])
    .sort_values(["sub_master_firm_id", "year", "ownership_share"], ascending=[True, True, False])
    .groupby(["sub_master_firm_id", "year"], as_index=False)
    .first()
    [["sub_master_firm_id", "year", "parent_master_firm_id", "parent_name", "ownership_share"]]
    .rename(columns={
        "parent_name":"top_parent_name",
        "ownership_share": "top_parent_share"
        })
)


# unique owners by country-year pair
own_counts = (
    ownership_both.dropna(subset=["sub_master_firm_id"])
    .groupby(["sub_master_firm_id", "year"],as_index=False)
    .agg(parent_count=("parent_master_firm_id", "nunique"))
    )

# unique owners for all datasets
own_counts_all = (
    ownership_both.dropna(subset=["sub_master_firm_id"])
    .agg(parent_count=("parent_master_firm_id", "nunique"))
    )


# add this subsidiary feature into the dataset
own_features = own_top.merge(own_counts, on=["sub_master_firm_id", "year"], how="left")



parent_fin = financial[["master_firm_id", "year", "profit", "tax", "assets"]].copy()
parent_fin = parent_fin.rename(columns={
    "master_firm_id": "parent_master_firm_id", 
    "profit": "parent_profit", 
    "tax": "parent_tax",
    "assets": "parent_assets"
})


# DESIGN: merge ownership data into financial data
# DESIGN: financial data for both owner and subsidiaries. 
panel_v2 = panel.merge(
    own_features, 
    left_on=["master_firm_id", "year"], 
    right_on=["sub_master_firm_id", "year"], 
    how="left", 
    validate="1:1"
).drop(columns=["sub_master_firm_id"])
    
    
panel_v2 = panel_v2.merge(
    parent_fin, 
    on=["parent_master_firm_id", "year"], 
    how = "left", 
    validate= "m:1"
)  


out_path = OUT / "firm_panel_with_ownership_parent_fin.csv"
panel_v2.to_csv(out_path, index=False)
print(f"Wrote: {out_path}")




#-----------------------------------------
# QA and CHECKS
#-----------------------------------------

# Ensure one row per subsidiary-year
assert panel_v2.duplicated(subset=["master_firm_id", "year"]).sum() == 0, \
    "Duplicate firm-year rows detected!"
print("Firm-year uniqueness verified.")


parent_coverage = panel_v2["parent_master_firm_id"].notna().mean()
print(f"Parent coverage rate in panel: {parent_coverage:.1%}")


parent_fin_coverage = panel_v2["parent_profit"].notna().mean()
print(f"Parent financial coverage rate: {parent_fin_coverage:.1%}")

print("\n---Data Summary---")
print("Number of firms:", panel_v2["master_firm_id"].nunique())
print("Number of firm_year:", len(panel_v2))
print("Average parent share:", panel_v2["top_parent_share"].mean())


# mark those greater than 50% ownership
panel_v2["is_controlled"] = panel_v2["top_parent_share"] >0.5


















