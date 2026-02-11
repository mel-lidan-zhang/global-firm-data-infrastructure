# Global Firm Data Infrastructure (Mini)

**Goal:** Demonstrate an ORBIS-style pipeline that harmonizes multi-module firm data (financial, ownership, M&A, investment)
into research-ready panel datasets. This repo uses **synthetic/mock data** and contains **no ORBIS or IMF proprietary data**.

## What this repo shows
- A reproducible pipeline structure for multi-module firm data harmonization
- A minimal entity resolution strategy (handling name variants + duplicates)
- Construction of a firm-year panel (2009–2024 logic, shown on mock years)
- Dataset “versions” tailored to different research questions (tax / M&A / investment)

## Modules (inputs)
- `financial.csv`: firm-year financials
- `ownership.csv`: parent–subsidiary links
- `mna.csv`: deal events (acquirer–target–year)
- `investment.csv`: investment flows/events

## Outputs 
- `outputs/firm_panel_financial.csv`: master firm-year panel; version1(v1) builds the financial spine, ownership intergration is added in version2(v2)
- `outputs/firm_panel_with_ownership_parent_fin.csv`: Extends the financial panel by integrating ownership relationships and parent-level financial information.

## python scrips
- python src/00_run_all.py


## Compliance / Data policy
This repository contains only **synthetic data** created for demonstration.
It does **not** include ORBIS data, ORBIS-derived extracts, ORBIS identifiers, or IMF internal code/documentation.

## Design considerations for scale
Although this repository uses small synthetic datasets for demonstration,
the pipeline is explicitly designed for large-scale corporate databases
(100M+ entities, multi-decade coverage).

Key scale-related considerations include:
- Avoiding memory-intensive joins in favor of staged merges
- Stable master firm identifiers across updates
- Modular scripts to allow chunking and parallel execution
- Clear separation between raw inputs, intermediate states, and final panels


In the original production environment, these steps were executed under strict memory and system constraints, requiring staged processing and repeated validation across data vintages.

Implementation in this repository is a clean-room re-creation for demonstration purposes and does not replicate any internal IMF codebase.

In large-scale corporate databases, firm identifiers often encode basic metadata (e.g. country of incorporation) either explicitly or implicitly.
In this demonstration, identifiers are fully synthetic and numeric, but the pipeline is designed to accommodate country-specific entity systems and ensure identifier stability across modules and time.

## Upstream data ingestion (not shown in this repo)

In the production environment, raw financial, ownership, M&A, and investment data
were extracted from relational databases using SQL under licensed access.

This repository intentionally starts from CSV inputs to:
- abstract away vendor- and infrastructure-specific details
- focus on harmonization, entity resolution, and panel construction logic
- ensure the code is fully portable and reproducible

The CSV files in `data/mock_data/` represent the output of such upstream ingestion steps.
