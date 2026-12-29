
## Logic for version 1 and version 2 
- Inputs (financial.csv, ownership.csv are synthetic)
- Unit of observation (firm-year spine)
- Name standardization logic
- Master ID construction rule
- Ownership mapping (subsidiary and parent → master IDs)
- Ownership collapse rule (top parent by share)
- Parent financial merge (parent_* columns)
- QA checks (match rates, firm-year uniqueness)

## Outputs 
- `outputs/firm_panel_financial.csv`: master firm-year panel; version1(v1) builds the financial spine, ownership intergration is added in version2(v2)
- `outputs/firm_panel_with_ownership_parent_fin.csv`: Extends the financial panel by integrating ownership relationships and parent-level financial information.
