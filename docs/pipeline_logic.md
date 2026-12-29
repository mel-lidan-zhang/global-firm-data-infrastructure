# Pipeline logic

The rules applied by `src/02_build_panel.py`, in order. All inputs are synthetic.

## Unit of observation

One row per firm-year. A firm is a `master_firm_id`.

## Version 1: financial panel

| Step | Rule |
|---|---|
| Required columns | `firm_name`, `country`, `sector`, `year`, `reporting_scope` must exist, or the run stops with an error |
| Name standardization | `firm_name_std` = trimmed, lowercased, repeated whitespace collapsed to one space. The original is kept as `firm_name_raw` |
| Reporting scope | Keep rows where `reporting_scope` is `consolidated` or `unconsolidated` |
| Core variables | Drop rows with missing `profit` or `assets`. A column named `asset` is renamed to `assets` |
| Master ID | `master_firm_id` = one integer per (`country`, `firm_name_std`), numbered in sort order from 1. A firm whose rows are all dropped gets no ID |

Output: `outputs/firm_panel_financial.csv`, sorted by `master_firm_id` and `year`.

## Ownership links

| Step | Rule |
|---|---|
| Required columns | `parent_name`, `subsidiary_name`, `parent_country`, `subsidiary_country`, `year`, `ownership_share` must exist |
| Duplicates | One link per parent, subsidiary and year. Repeats are counted in the QA report and dropped |
| ID mapping | Subsidiary and parent are each matched to `master_firm_id` on (country, standardized name). Left merges checked as many-to-one |

Output: `outputs/ownership_links.csv`, one row per link and year. `sub_master_firm_id` or
`parent_master_firm_id` is empty when that firm is not in the financial module.

## Version 2: top parent and parent financials

| Step | Rule |
|---|---|
| Top parent | For each subsidiary-year, keep the link with the largest `ownership_share` as `top_parent_name` (standardized), `top_parent_country`, `top_parent_share` and `parent_master_firm_id`. If two shares are equal, the parent whose name sorts first is kept |
| Parent count | `parent_count` = number of recorded parents for that subsidiary-year, matched or not |
| Merge to panel | Ownership features join the version 1 panel on (`master_firm_id`, `year`). Left merge checked as one-to-one, so the row count cannot grow |
| Parent financials | The parent's same-year `profit`, `tax` and `assets` are added as `parent_profit`, `parent_tax` and `parent_assets`. Left merge checked as many-to-one |

Output: `outputs/firm_panel_with_ownership_parent_fin.csv`.

Firms with no ownership link have empty parent columns. Links whose subsidiary is not in the
financial module are left out of the panel. If a top parent is not in the financial module,
its name, country and share are kept and its ID and financials are empty. A top parent is the
largest recorded owner; it controls the firm only if its share is above 50%.

Whole numbers (IDs, counts, money amounts in the mock data) are stored as integers even when
some values are missing.

## QA report

`outputs/qa_report.csv` holds every count below. On the mock data:

| Section | Check | Value |
|---|---|---|
| financial | rows in input | 669 |
| financial | distinct firm names as typed | 197 |
| financial | distinct firm names after standardization | 145 |
| financial | rows dropped: reporting scope not valid | 8 |
| financial | rows dropped: profit or assets missing | 22 |
| financial | rows in panel (firm-years) | 639 |
| financial | firms in panel | 145 |
| financial | firm-years with tax missing | 17 |
| ownership | links in input | 890 |
| ownership | duplicate links | 0 |
| ownership | links with subsidiary matched to a master ID | 840 |
| ownership | links with parent matched to a master ID | 660 |
| ownership | links with both matched | 630 |
| panel | duplicate firm-years | 0 |
| panel | firm-years with a recorded parent | 497 |
| panel | firm-years with parent matched to a master ID | 472 |
| panel | firm-years with parent financials | 413 |

The run stops with an error if a firm-year is duplicated or if a merge changes the row count.

## Known limits

See "What this demo does not do" in the [README](../README.md).
