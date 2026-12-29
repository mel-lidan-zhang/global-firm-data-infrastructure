# Global Firm Data Infrastructure (Mini)

A small, runnable demo of how I build a firm-year panel from separate data modules,
in the style of commercial firm databases such as Orbis, and what the panel can then be
used for. The pipeline cleans a financial module, assigns a master firm ID, links each firm
to its largest parent from an ownership module and attaches that parent's financials. A
short notebook then measures ownership concentration, traces control chains to ultimate
owners and compares foreign-owned with domestic-owned firms.

**All data here is synthetic.** The repository contains no Orbis data and no IMF code or
documents (see [Data policy](#data-policy)). Every number and chart demonstrates a method;
none is a finding about real firms.

## Quick start

```bash
git clone https://github.com/mel-lidan-zhang/global-firm-data-infrastructure.git
cd global-firm-data-infrastructure
pip install -r requirements.txt

python src/00_run_all.py        # create the mock inputs, build the panels
python -m pytest                # 17 tests
jupyter lab notebooks/ownership_analysis.ipynb
```

The pipeline needs only pandas. The notebook adds networkx and matplotlib. The scripts find
the repository folder themselves, so they run from any directory.

Tested from a clean clone with Python 3.11 (pandas 2.0.3, matplotlib 3.7.5, networkx 3.0) and
Python 3.13 (pandas 3.1.2, matplotlib 3.11.2, networkx 3.7). Both write identical CSV files,
pass the tests and run the notebook. The chart images are not byte-identical across
matplotlib versions.

## What the pipeline does

```
01_create_mock_data.py
    writes data/mock_data/financial.csv and data/mock_data/ownership.csv

02_build_panel.py
    financial.csv --> standardize names, filter, assign master_firm_id
                  --> outputs/firm_panel_financial.csv                       (version 1)

    ownership.csv --> map subsidiary and parent to master_firm_id
                  --> outputs/ownership_links.csv                            (all links)
                  --> keep the largest parent per subsidiary-year
                  --> merge onto version 1 and add the parent's financials
                  --> outputs/firm_panel_with_ownership_parent_fin.csv       (version 2)

    every row count and match rate --> outputs/qa_report.csv
```

`00_run_all.py` runs the two scripts in order. Each can also be run on its own.

The steps in `02_build_panel.py`:

1. **Check the inputs.** Stop with an error that names the column if a key column is missing.
2. **Standardize firm names.** Trim, lowercase and collapse repeated spaces. The raw name is kept.
3. **Filter.** Keep rows whose reporting scope is `consolidated` or `unconsolidated`, and
   drop rows with missing profit or assets.
4. **Assign a master firm ID.** One integer per (country, standardized name).
5. **Map ownership links to master IDs**, for the subsidiary and for the parent, and write
   the full link table.
6. **Collapse ownership before merging.** Keep the parent with the largest share for each
   subsidiary-year and count the parents, so the merge cannot multiply rows.
7. **Merge** the ownership features and the parent's same-year profit, tax and assets onto
   the panel. Each merge declares its expected shape (`validate="1:1"` or `"m:1"`) and fails
   if the keys are not unique.
8. **Check the result.** Assert one row per firm-year, and record every row count and match
   rate in the QA report.

More detail on each rule is in [docs/pipeline_logic.md](docs/pipeline_logic.md).

## Inputs

Both files are written by `src/01_create_mock_data.py` from a fixed random seed, so they are
the same on every machine.

| File | Rows | Content |
|---|---|---|
| `data/mock_data/financial.csv` | 669 | 145 made-up firms, 2018-2022: name, country, sector, year, reporting scope, profit, tax, assets |
| `data/mock_data/ownership.csv` | 890 | Parent-subsidiary links by year, with the ownership share |

The generator builds business groups up to three levels deep, standalone firms, minority
co-owners and takeovers. It also plants data problems on purpose, so the checks have
something to find: name variants, missing values, an invalid reporting scope, firms that
enter late or exit early, and owners or subsidiaries with no financial data.

Two design choices keep the mock data from being mistaken for evidence:

- Country codes are `XA` to `XF`. These are ISO 3166 user-assigned codes and never stand for
  a real country.
- Size, profit margin and tax rate are drawn from the same distributions for every firm.
  The generator builds in no relation between a firm's financials and its ownership,
  country or sector.

## Outputs

| File | Rows | Content |
|---|---|---|
| `outputs/firm_panel_financial.csv` | 639 | Version 1: one row per firm-year with `master_firm_id` and the cleaned financials |
| `outputs/firm_panel_with_ownership_parent_fin.csv` | 639 | Version 2: version 1 plus `parent_master_firm_id`, `top_parent_name`, `top_parent_country`, `top_parent_share`, `parent_count`, `parent_profit`, `parent_tax`, `parent_assets` |
| `outputs/ownership_links.csv` | 890 | Every ownership link with the master IDs of both ends (empty where a firm is not in the financial module) |
| `outputs/qa_report.csv` | 17 | Row counts, dropped rows and match rates of the run |
| `outputs/figures/` | 6 | Charts saved by the notebook |

All of these are committed, so you can read them without running anything. Running the
pipeline regenerates the same CSV files.

Selected columns of version 2 for one firm:

| master_firm_id | year | country | top_parent_name | top_parent_country | top_parent_share | parent_count | parent_profit |
|---|---|---|---|---|---|---|---|
| 113 | 2018 | XF | demo group 03 holdings | XE | 0.63 | 2 | 28 |
| 113 | 2019 | XF | demo group 03 holdings | XE | 0.63 | 2 | 55 |
| 113 | 2020 | XF | demo group 03 holdings | XE | 0.63 | 2 | 33 |
| 113 | 2021 | XF | demo group 08 holdings | XD | 0.63 | 2 | 5242 |
| 113 | 2022 | XF | demo group 08 holdings | XD | 0.63 | 2 | 4753 |

This firm has two recorded owners every year. The panel keeps the larger one, and the
firm-year stays a single row. In 2021 the firm is taken over by another group, and the
parent's financials switch with it.

The run prints each check as it goes and ends with:

```
[panel] duplicate firm-years: 0
Firm-year uniqueness verified.
[panel] firm-years with a recorded parent: 497
[panel] firm-years with parent matched to a master ID: 472
[panel] firm-years with parent financials: 413
Parent coverage rate in panel: 73.9%
Parent financial coverage rate: 64.6%

---Data Summary---
Number of firms: 145
Number of firm_year: 639
Average parent share: 0.8023
```

These numbers describe the mock data only. They are not research results.

## Analysis

[notebooks/ownership_analysis.ipynb](notebooks/ownership_analysis.ipynb) works through five
questions on the pipeline outputs and explains each step. GitHub shows it with its outputs.

| Section | Question | Measures |
|---|---|---|
| 1. Data quality and coverage | How much of the input survives, and what is missing by year? | Rows lost per rule, match rates, panel balance |
| 2. Ownership concentration | How concentrated is ownership of each firm? | Number of owners, largest stake, sum of squared stakes (HHI), majority owner yes/no |
| 3. Control chains and network | Who is at the top of the chain? | Ultimate owner, chain length, group size, clusters, cross-border links, circular ownership |
| 4. Multinational structure | Where and in which sectors do groups control firms? | Countries and sectors per group, owner-by-firm matrices |
| 5. Foreign vs domestic | Do foreign-owned firms differ from domestic-owned ones? | Medians by ownership status, permutation test at firm level |

The measures are functions in `src/ownership_metrics.py`, defined in
[docs/analysis_measures.md](docs/analysis_measures.md) and tested in `tests/` on a network
small enough to check by hand.

Coverage: where rows are lost between the inputs and the panel.

![Share of rows that pass each step of the pipeline, on synthetic data](outputs/figures/1_coverage.png)

Control chains: the largest group in the last year, traced through majority links.

![Control chain of the largest synthetic group](outputs/figures/4_control_chain.png)

Section 5 is a check of the method on data with a known answer. The generator builds in no
difference between foreign-owned and domestic-owned firms, and the test finds none
(p = 0.27 for return on assets, p = 0.14 for the effective tax rate).

## Repository layout

```
├── README.md
├── requirements.txt
├── data/mock_data/              synthetic inputs
├── docs/                        pipeline rules and definitions of the measures
├── notebooks/                   ownership_analysis.ipynb
├── outputs/                     panels, link table, QA report, figures
├── src/
│   ├── 00_run_all.py            runs 01 then 02
│   ├── 01_create_mock_data.py   writes the mock inputs
│   ├── 02_build_panel.py        builds the panels, the link table and the QA report
│   ├── ownership_metrics.py     measures used by the notebook
│   └── charts.py                charts used by the notebook
└── tests/                       17 tests: measures on a hand-checked network, pipeline checks
```

## What this demo does not do

- **Two modules only.** It covers financial and ownership data. There is no M&A or
  investment module.
- **Exact name matching.** Firms match on country plus the standardized name. There is no
  fuzzy matching and no handling of legal-form suffixes such as "Ltd" or "GmbH".
- **No de-duplication of firm-years.** A repeated firm-year in the financial input stops
  the run with a merge error; it is not resolved.
- **IDs are not stable across updates.** `master_firm_id` follows the sort order of
  (country, standardized name). The same input always gives the same IDs, but adding a firm
  can shift them.
- **Control means a stake above 50%.** Ultimate owners are traced through majority links
  only. Control through several minority stakes or voting agreements is not detected, and
  a chain ends at any owner that is not in the financial module.
- **Small and in memory.** It runs pandas on a few hundred rows, with no chunking or
  parallel processing.
- **No findings.** The analysis runs on generated data. It shows that the methods work,
  including that they find no effect where none was built in.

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
internal IMF codebase. Firm names, identifiers, country codes and values are made up and do
not represent real firms or countries.
