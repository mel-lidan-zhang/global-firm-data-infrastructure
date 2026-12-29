"""Build the firm-year panels from the mock inputs.

Version 1: clean the financial module and assign a master firm ID.
Version 2: add each firm's top parent and that parent's financials.

Reads  data/mock_data/financial.csv and data/mock_data/ownership.csv
Writes outputs/firm_panel_financial.csv
       outputs/firm_panel_with_ownership_parent_fin.csv
       outputs/ownership_links.csv   every ownership link, with master IDs
       outputs/qa_report.csv         row counts and match rates of this run

Run from any directory:  python src/02_build_panel.py
"""

from pathlib import Path
import pandas as pd


# Paths are relative to the repository root, not the current directory
ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "mock_data"
OUT = ROOT / "outputs"

# Every check is recorded here and written to outputs/qa_report.csv at the end
qa = []

def record(section, check, value):
    qa.append({"section": section, "check": check, "value": value})
    print(f"[{section}] {check}: {value}")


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

def keep_whole_numbers(df):
    """Whole numbers stay whole (Int64) even when some values are missing."""
    numeric = df.select_dtypes("number").columns
    df[numeric] = df[numeric].convert_dtypes()
    return df

#-----------------------------------------
# CLEAN FINANCIAL DATA - version 1
#-----------------------------------------

# load financial dataset
financial = keep_whole_numbers(pd.read_csv(DATA / "financial.csv"))
record("financial", "rows in input", len(financial))


# Validate variables exist in dataset
required_cols = {"firm_name", "country", "sector", "year", "reporting_scope"}
missing = required_cols - set(financial.columns)
if missing:
    raise ValueError(f"Missing required columns: {sorted(missing)}")


# Standardize firm names
financial["firm_name_raw"] = financial["firm_name"]
financial["firm_name_std"] = standardize_firm_name(financial["firm_name"])
record("financial", "distinct firm names as typed", int(financial[["country", "firm_name_raw"]].drop_duplicates().shape[0]))
record("financial", "distinct firm names after standardization", int(financial[["country", "firm_name_std"]].drop_duplicates().shape[0]))


# Apply rules for consolidation
valid_scopes = {"consolidated", "unconsolidated"}
n_before = len(financial)
financial = financial[financial["reporting_scope"].isin(valid_scopes)].copy()
record("financial", "rows dropped: reporting scope not valid", n_before - len(financial))


# normalize asset -> assets
if "asset" in financial.columns and "assets" not in financial.columns:
    financial = financial.rename(columns={"asset": "assets"})

# Required non-missing core vars
required_core = [c for c in ["profit", "assets"] if c in financial.columns]
n_before = len(financial)
financial = financial.dropna(subset=required_core)
record("financial", "rows dropped: profit or assets missing", n_before - len(financial))


# create a synthetic master firm id
financial["master_firm_id"] = financial.groupby(
    ["country", "firm_name_std"]
).ngroup() + 1


# first output file
OUT.mkdir(exist_ok=True)

panel_cols = ["master_firm_id", "country", "sector", "year", "firm_name_raw", "firm_name_std", "reporting_scope", "profit", "tax", "assets"]
panel = financial[panel_cols].sort_values(["master_firm_id", "year"]).reset_index(drop=True)

record("financial", "rows in panel (firm-years)", len(panel))
record("financial", "firms in panel", int(panel["master_firm_id"].nunique()))
record("financial", "firm-years with tax missing", int(panel["tax"].isna().sum()))

out_path_v1 = OUT / "firm_panel_financial.csv"
panel.to_csv(out_path_v1, index=False)
print("Wrote:", out_path_v1.relative_to(ROOT).as_posix())


#-----------------------------------------
# CLEAN OWNERSHIP DATA
#-----------------------------------------

ownership = keep_whole_numbers(pd.read_csv(DATA / "ownership.csv"))

# Validate variables exist in dataset
required_own = {"parent_name", "subsidiary_name", "parent_country", "subsidiary_country", "year", "ownership_share"}
missing_own = required_own - set(ownership.columns)
if missing_own:
    raise ValueError(f"ownership.csv missing columns: {sorted(missing_own)}")


# Standardize names
ownership["parent_name_std"] = standardize_firm_name(ownership["parent_name"])
ownership["subsidiary_name_std"] = standardize_firm_name(ownership["subsidiary_name"])

# One link per parent, subsidiary and year
link_key = ["year", "subsidiary_country", "subsidiary_name_std", "parent_country", "parent_name_std"]
record("ownership", "links in input", len(ownership))
record("ownership", "duplicate links", int(ownership.duplicated(subset=link_key).sum()))
ownership = ownership.drop_duplicates(subset=link_key, keep="first")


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

# IDs are whole numbers; Int64 keeps them whole when some are missing
for col in ["sub_master_firm_id", "parent_master_firm_id"]:
    ownership_both[col] = ownership_both[col].astype("Int64")


sub_matched = ownership_both["sub_master_firm_id"].notna()
par_matched = ownership_both["parent_master_firm_id"].notna()

record("ownership", "links with subsidiary matched to a master ID", int(sub_matched.sum()))
record("ownership", "links with parent matched to a master ID", int(par_matched.sum()))
record("ownership", "links with both matched", int((sub_matched & par_matched).sum()))
print(f"Ownership match rate to sub_master_firm_id: {sub_matched.mean():.1%}")
print(f"Ownership match rate to parent_master_firm_id: {par_matched.mean():.1%}")


# second output file: the full link table, for analysis of the ownership network
links_cols = ["year", "sub_master_firm_id", "parent_master_firm_id", "subsidiary_name_std", "parent_name_std",
              "subsidiary_country", "parent_country", "ownership_share"]
links_out = ownership_both[links_cols].sort_values(
    ["year", "subsidiary_country", "subsidiary_name_std", "ownership_share", "parent_name_std"],
    ascending=[True, True, True, False, True]
).reset_index(drop=True)

out_path_links = OUT / "ownership_links.csv"
links_out.to_csv(out_path_links, index=False)
print("Wrote:", out_path_links.relative_to(ROOT).as_posix())


# collapse ownership to avoid row explosions - find the top (largest) parent firm for each subsidiary in each year
# (equal shares: the parent whose name sorts first is kept, so the result does not depend on row order)
own_top = (
    ownership_both.dropna(subset=["sub_master_firm_id"])
    .sort_values(["sub_master_firm_id", "year", "ownership_share", "parent_name_std"], ascending=[True, True, False, True])
    # keep the whole top row: groupby().first() would skip missing values column
    # by column and could pair one parent's name with another parent's ID
    .drop_duplicates(subset=["sub_master_firm_id", "year"], keep="first")
    [["sub_master_firm_id", "year", "parent_master_firm_id", "parent_name_std", "parent_country", "ownership_share"]]
    .rename(columns={
        "parent_name_std":"top_parent_name",
        "parent_country": "top_parent_country",
        "ownership_share": "top_parent_share"
        })
)


# number of recorded parents per subsidiary-year (matched or not)
own_counts = (
    ownership_both.dropna(subset=["sub_master_firm_id"])
    .groupby(["sub_master_firm_id", "year"],as_index=False)
    .agg(parent_count=("parent_name_std", "size"))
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

panel_v2["parent_count"] = panel_v2["parent_count"].astype("Int64")


out_path_v2 = OUT / "firm_panel_with_ownership_parent_fin.csv"
panel_v2.to_csv(out_path_v2, index=False)
print("Wrote:", out_path_v2.relative_to(ROOT).as_posix())


#-----------------------------------------
# QA and CHECKS
#-----------------------------------------

# Ensure one row per firm-year
n_duplicates = int(panel_v2.duplicated(subset=["master_firm_id", "year"]).sum())
record("panel", "duplicate firm-years", n_duplicates)
assert n_duplicates == 0, "Duplicate firm-year rows detected!"
assert len(panel_v2) == len(panel), "Row count changed in the merge!"
print("Firm-year uniqueness verified.")

record("panel", "firm-years with a recorded parent", int(panel_v2["top_parent_name"].notna().sum()))
record("panel", "firm-years with parent matched to a master ID", int(panel_v2["parent_master_firm_id"].notna().sum()))
record("panel", "firm-years with parent financials", int(panel_v2["parent_profit"].notna().sum()))

parent_coverage = panel_v2["parent_master_firm_id"].notna().mean()
print(f"Parent coverage rate in panel: {parent_coverage:.1%}")

parent_fin_coverage = panel_v2["parent_profit"].notna().mean()
print(f"Parent financial coverage rate: {parent_fin_coverage:.1%}")

print("\n---Data Summary---")
print("Number of firms:", panel_v2["master_firm_id"].nunique())
print("Number of firm_year:", len(panel_v2))
print("Average parent share:", round(panel_v2["top_parent_share"].mean(), 4))


out_path_qa = OUT / "qa_report.csv"
pd.DataFrame(qa).to_csv(out_path_qa, index=False)
print("Wrote:", out_path_qa.relative_to(ROOT).as_posix())
