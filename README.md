# Global Firm Data Infrastructure (Mini)

A small, runnable demo of how I build a firm-year panel from separate data modules,
in the style of commercial firm databases such as Orbis. It cleans a financial module,
assigns a master firm ID, links each firm to its largest parent from an ownership module,
and attaches that parent's financials.

**All data here is synthetic.** The repository contains no Orbis data and no IMF code or
documents (see [Data policy](#data-policy)).

## Quick start

```bash
git clone https://github.com/mel-lidan-zhang/global-firm-data-infrastructure.git
cd global-firm-data-infrastructure
pip install -r requirements.txt
python src/00_run_all.py
```

The only dependency is pandas. The scripts find the repository folder themselves, so they
run from any directory. Tested with pandas 2.0.3 (Python 3.11), 2.2.3 (Python 3.12) and
3.0.5 (Python 3.13); all three write identical files.

## What the pipeline does

```
01_create_mock_data.py
    writes data/mock_data/financial.csv and data/mock_data/ownership.csv

02_build_panel.py
    financial.csv --> standardize names, filter, assign master_firm_id
                  --> outputs/firm_panel_financial.csv                       (version 1)

    ownership.csv --> map subsidiary and parent to master_firm_id
                  --> keep the largest parent per subsidiary-year
                  --> merge onto version 1 and add the parent's financials
                  --> outputs/firm_panel_with_ownership_parent_fin.csv       (version 2)
```

`00_run_all.py` runs the two scripts in order. Each can also be run on its own.

The steps in `02_build_panel.py`:

1. **Check the inputs.** Stop with an error that names the column if a key column is missing.
2. **Standardize firm names.** Trim, lowercase and collapse repeated spaces. The raw name is kept.
3. **Filter.** Keep rows whose reporting scope is `consolidated` or `unconsolidated`, and
   drop rows with missing profit or assets.
4. **Assign a master firm ID.** One integer per (country, standardized name).
5. **Map ownership links to master IDs**, for the subsidiary and for the parent, and print
   the share of links that match.
6. **Collapse ownership before merging.** Keep the parent with the largest share for each
   subsidiary-year and count the parents, so the merge cannot multiply rows.
7. **Merge** the ownership features and the parent's same-year profit, tax and assets onto
   the panel. Each merge declares its expected shape (`validate="1:1"` or `"m:1"`) and fails
   if the keys are not unique.
8. **Check the result.** Assert one row per firm-year and print coverage rates.

More detail on each rule is in [docs/pipeline_logic.md](docs/pipeline_logic.md).

## Inputs

Both files are written by `src/01_create_mock_data.py`.

| File | Rows | Content |
|---|---|---|
| `data/mock_data/financial.csv` | 10 | 5 made-up firms x 2 years (2020-2021): name, country, year, reporting scope, profit, tax, assets |
| `data/mock_data/ownership.csv` | 5 | Parent-subsidiary links by year, with the ownership share |

## Outputs

| File | Rows | Content |
|---|---|---|
| `outputs/firm_panel_financial.csv` | 10 | Version 1: one row per firm-year with `master_firm_id` and the cleaned financials |
| `outputs/firm_panel_with_ownership_parent_fin.csv` | 10 | Version 2: version 1 plus `parent_master_firm_id`, `top_parent_name`, `top_parent_share`, `parent_count`, `parent_profit`, `parent_tax`, `parent_assets` |

Both files are committed, so you can read them without running anything. Running the
pipeline regenerates the same files.

Selected columns of version 2:

| master_firm_id | country | year | firm_name_raw | profit | top_parent_name | top_parent_share | parent_count | parent_profit |
|---|---|---|---|---|---|---|---|---|
| 1 | CN | 2020 | Demo Parent A | 400 |  |  |  |  |
| 1 | CN | 2021 | Demo Parent A | 420 |  |  |  |  |
| 2 | DE | 2020 | Demo Firm 2 | 105 | Demo Parent C | 0.8 | 1.0 | 900.0 |
| 2 | DE | 2021 | Demo Firm 2 | 130 | Demo Parent C | 0.8 | 1.0 | 950.0 |
| 3 | MX | 2020 | Demo Parent C | 900 |  |  |  |  |
| 3 | MX | 2021 | Demo Parent C | 950 |  |  |  |  |
| 4 | US | 2020 | Demo Firm 1 | 100 | Demo Parent A | 0.75 | 1.0 | 400.0 |
| 4 | US | 2021 | Demo Firm 1 | 80 | Demo Parent A | 0.6 | 2.0 | 420.0 |
| 5 | US | 2020 | Demo Parent B | 700 |  |  |  |  |
| 5 | US | 2021 | Demo Parent B | 730 |  |  |  |  |

In 2021 Demo Firm 1 has two parents (A with 60%, B with 40%). The panel keeps A as the top
parent and records `parent_count = 2`, and the firm-year stays a single row.

The run ends with these checks:

```
Ownership match rate to sub_master_firm_id: 100.0%
Ownership match rate to parent_master_firm_id: 100.0%
Firm-year uniqueness verified.
Parent coverage rate in panel: 40.0%
Parent financial coverage rate: 40.0%

---Data Summary---
Number of firms: 5
Number of firm_year: 10
Average parent share: 0.7375
```

These numbers describe the mock data only. They are not research results.

## Repository layout

```
├── README.md
├── requirements.txt
├── data/mock_data/     synthetic inputs
├── docs/               pipeline_logic.md: the rules behind each step
├── outputs/            the two panels the pipeline writes
└── src/
    ├── 00_run_all.py            runs 01 then 02
    ├── 01_create_mock_data.py   writes the mock inputs
    └── 02_build_panel.py        builds version 1 and version 2
```

## What this demo does not do

- **Two modules only.** It covers financial and ownership data. There is no M&A or
  investment module.
- **Exact name matching.** Firms match on country plus the standardized name. There is no
  fuzzy matching and no handling of legal-form suffixes such as "Ltd" or "GmbH".
- **No de-duplication.** A repeated firm-year in the financial input stops the run with a
  merge error; it is not resolved.
- **IDs are not stable across updates.** `master_firm_id` follows the sort order of
  (country, standardized name). The same input always gives the same IDs, but adding a firm
  can shift them.
- **Direct parents only.** It keeps the largest direct parent per year and does not trace
  ownership chains to an ultimate owner.
- **Small and in memory.** It runs pandas on a few rows, with no chunking or parallel
  processing.

## Background

This demo is a scaled-down illustration of a workflow built for large corporate databases
(100M+ entities, multi-decade coverage). In the original production environment, the raw
modules were extracted from relational databases using SQL under licensed access, and these
steps were executed under strict memory and system constraints, requiring staged processing
and repeated validation across data vintages.

None of that scale handling is implemented here. This repository starts from small CSV files
so that it stays portable and the logic is easy to read. What it shows is the order of work:
validate inputs, build one ID, collapse before merging, declare the shape of every merge, and
check the result.

## Data policy

This repository contains only **synthetic data** created for demonstration.
It does **not** include Orbis data, Orbis-derived extracts, Orbis identifiers, or IMF internal
code or documentation.

The code is a clean-room re-creation for demonstration purposes and does not replicate any
internal IMF codebase. Firm names, identifiers and values are made up and do not represent
real firms.
