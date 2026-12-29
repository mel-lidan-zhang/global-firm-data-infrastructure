# Pipeline logic

The rules applied by `src/02_build_panel.py`, in order. All inputs are synthetic.

## Unit of observation

One row per firm-year. A firm is a `master_firm_id`.

## Version 1: financial panel

| Step | Rule |
|---|---|
| Required columns | `firm_name`, `country`, `year`, `reporting_scope` must exist, or the run stops with an error |
| Name standardization | `firm_name_std` = trimmed, lowercased, repeated whitespace collapsed to one space. The original is kept as `firm_name_raw` |
| Reporting scope | Keep rows where `reporting_scope` is `consolidated` or `unconsolidated` |
| Core variables | Drop rows with missing `profit` or `assets`. A column named `asset` is renamed to `assets` |
| Master ID | `master_firm_id` = one integer per (`country`, `firm_name_std`), numbered in sort order from 1 |

Output: `outputs/firm_panel_financial.csv`, sorted by `master_firm_id` and `year`.

## Version 2: ownership and parent financials

| Step | Rule |
|---|---|
| Required columns | `parent_name`, `subsidiary_name`, `parent_country`, `subsidiary_country`, `year`, `ownership_share` must exist |
| ID mapping | Subsidiary and parent are each matched to `master_firm_id` on (country, standardized name). Left merges checked as many-to-one |
| Top parent | For each subsidiary-year, keep the link with the largest `ownership_share` as `top_parent_name`, `top_parent_share` and `parent_master_firm_id` |
| Parent count | `parent_count` = number of distinct matched parents for that subsidiary-year |
| Merge to panel | Ownership features join the version 1 panel on (`master_firm_id`, `year`). Left merge checked as one-to-one, so the row count cannot grow |
| Parent financials | The parent's same-year `profit`, `tax` and `assets` are added as `parent_profit`, `parent_tax` and `parent_assets`. Left merge checked as many-to-one |

Output: `outputs/firm_panel_with_ownership_parent_fin.csv`.

Firms with no ownership link have empty parent columns. Links whose subsidiary is not in the
financial module are dropped. If a top parent is not in the financial module, its name and
share are kept and its ID and financials are empty.

## Checks

| Check | On the mock data |
|---|---|
| Share of ownership links whose subsidiary matches a master ID | 100.0% |
| Share of ownership links whose parent matches a master ID | 100.0% |
| No duplicate (`master_firm_id`, `year`) in version 2 (assertion) | passes |
| Share of firm-years with a parent | 40.0% (4 of 10) |
| Share of firm-years with parent financials | 40.0% (4 of 10) |

## Known limits

See "What this demo does not do" in the [README](../README.md).
