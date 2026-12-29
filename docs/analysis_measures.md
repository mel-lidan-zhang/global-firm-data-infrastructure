# Analysis measures

Definitions of the measures in `src/ownership_metrics.py`. They are computed from two
pipeline outputs: the version 2 panel and `outputs/ownership_links.csv`. All data is
synthetic, so the values demonstrate the method and are not findings.

## Terms

| Term | Definition |
|---|---|
| Master ID | A firm has one if it appears in the financial module |
| Majority owner | A parent holding more than 50% of a firm. A firm has at most one |
| Ultimate owner | The firm reached by following majority owners upward, until a firm has no majority owner or its majority owner has no master ID |
| Group | An ultimate owner and the firms it controls |
| Cluster | A set of firms connected to each other by ownership links (a weakly connected component of the ownership graph) |

## Measures

| Function | Unit | Measure | Definition |
|---|---|---|---|
| `concentration` | subsidiary-year | `n_owners` | Number of recorded owners |
| | | `top_share` | Largest single stake |
| | | `recorded_share` | Sum of recorded stakes |
| | | `hhi` | Sum of squared stakes. 1 = one owner holds everything. Unrecorded stakes add nothing, so it is a lower bound |
| | | `has_majority_owner` | `top_share` above 50%. Exactly 50% is not a majority |
| `ultimate_owners` | controlled firm-year | `ultimate_owner_*` | ID (empty if the owner has no master ID), name and country of the ultimate owner |
| | | `chain_length` | Number of majority links between the firm and its ultimate owner |
| `ownership_status` | firm-year | `status` | `foreign-owned`: ultimate owner in another country. `domestic-owned`: ultimate owner in the same country. `group head`: no majority owner, controls at least one firm. `standalone`: no majority owner, controls no firm |
| `group_summary` | group-year | `n_controlled`, `n_foreign` | Firms controlled; of these, firms outside the owner's country |
| | | `n_countries`, `n_sectors` | Countries and sectors the group is present in, owner included |
| | | `max_chain` | Longest chain of majority links in the group |
| `network_summary` | year | `clusters`, `largest_cluster` | Number of clusters and size of the largest. `min_share` sets which links count |
| | | `share_cross_border` | Share of links whose two ends are in different countries |
| | | `longest_chain` | Longest path of links from an owner down |
| | | `circular_ownership` | True if the links contain a loop |
| `firm_level_table` | firm | `return_on_assets` | Total profit / total assets over the firm's years |
| | | `effective_tax_rate` | Total tax / total profit over years with a profit and a recorded tax |
| | | `status` | Ownership status in the firm's last year in the panel |
| `permutation_test` | two groups of firms | gap, p-value | Difference in medians, and how often shuffled labels give a gap at least as large (two-sided, 5,000 shuffles) |

## How the ultimate owner is found

Each pass replaces every firm's owner by that owner's own majority owner, using one merge
for all firms. The number of passes equals the longest chain, not the number of firms. If
chains have not ended after 20 passes, the function stops with an error, because that means
the links contain a loop.

## Choices that change results

- **The control threshold.** 50% is a convention. A lower threshold creates more and longer
  chains, and a firm could then have two "controlling" owners.
- **Direct parent or ultimate owner.** On the mock data the foreign/domestic label differs
  between the two for 21% of controlled firm-years.
- **Which links form the network.** With every stake counted, the mock network is one large
  cluster. With majority stakes only, it splits into 20.
- **Firm or firm-year.** Group comparisons use one row per firm, because years of the same
  firm are not independent.

## Limits

- Control through several minority stakes, voting agreements or indirect holdings that add up
  is not detected.
- A chain ends at an owner without a master ID, even if that owner is itself controlled.
- Concentration uses recorded stakes only.
