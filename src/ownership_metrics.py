"""Ownership measures built on the pipeline outputs.

Inputs are the tables written by 02_build_panel.py:
- panel: one row per firm-year (outputs/firm_panel_with_ownership_parent_fin.csv)
- links: one row per parent, subsidiary and year (outputs/ownership_links.csv)

Definitions used throughout
- Majority owner: a parent holding more than 50% of a firm. A firm can have
  at most one.
- Ultimate owner: the firm reached by following majority owners upward until
  a firm has no majority owner, or its majority owner has no master ID.
- A firm "has a master ID" if it appears in the financial module.

Every function takes DataFrames and returns a DataFrame. None reads or
writes files except load_outputs().
"""

from pathlib import Path
import networkx as nx
import numpy as np
import pandas as pd


CONTROL_THRESHOLD = 0.5
STATUS_ORDER = ["foreign-owned", "domestic-owned", "group head", "standalone"]


def load_outputs(root):
    """Read the pipeline outputs. IDs are whole numbers with missing values allowed."""
    out = Path(root) / "outputs"
    panel = pd.read_csv(out / "firm_panel_with_ownership_parent_fin.csv")
    links = pd.read_csv(out / "ownership_links.csv")
    qa = pd.read_csv(out / "qa_report.csv")
    panel["parent_master_firm_id"] = panel["parent_master_firm_id"].astype("Int64")
    for col in ["sub_master_firm_id", "parent_master_firm_id"]:
        links[col] = links[col].astype("Int64")
    return panel, links, qa


#-----------------------------------------
# CONCENTRATION
#-----------------------------------------

def concentration(links):
    """Ownership concentration, one row per subsidiary-year.

    n_owners        number of recorded owners
    top_share       largest single stake
    recorded_share  sum of recorded stakes (below 1 if some owners are not recorded)
    hhi             sum of squared stakes: 1 = one owner holds everything,
                    close to 0 = many small owners. Unrecorded stakes add
                    nothing, so this is a lower bound.
    has_majority_owner   True if top_share is above the control threshold
    """
    owned = links.dropna(subset=["sub_master_firm_id"]).copy()
    owned["share_squared"] = owned["ownership_share"] ** 2
    out = (
        owned.groupby(["sub_master_firm_id", "year"], as_index=False)
        .agg(
            n_owners=("ownership_share", "size"),
            top_share=("ownership_share", "max"),
            recorded_share=("ownership_share", "sum"),
            hhi=("share_squared", "sum"),
        )
        .rename(columns={"sub_master_firm_id": "master_firm_id"})
    )
    out["has_majority_owner"] = out["top_share"] > CONTROL_THRESHOLD
    return out


#-----------------------------------------
# CONTROL CHAINS
#-----------------------------------------

def majority_links(links):
    """Links where the parent holds more than the control threshold."""
    majority = links[links["ownership_share"] > CONTROL_THRESHOLD]
    majority = majority.dropna(subset=["sub_master_firm_id"])
    if majority.duplicated(subset=["sub_master_firm_id", "year"]).any():
        raise ValueError("A firm has two majority owners in the same year: shares sum to more than 1.")
    return majority


def ultimate_owners(links, max_steps=20):
    """Follow majority owners upward, one row per controlled firm-year.

    Each pass replaces a firm's owner by that owner's own majority owner,
    for all firms at once (one merge per level, no row-by-row loop).

    ultimate_owner_id       master ID of the ultimate owner; missing if the
                            chain ends at an owner outside the financial module
    ultimate_owner_name     its standardized name
    ultimate_owner_country  its country
    chain_length            number of majority links between firm and ultimate owner
    """
    majority = majority_links(links)
    chain = majority[["year", "sub_master_firm_id", "parent_master_firm_id", "parent_name_std", "parent_country"]].rename(columns={
        "sub_master_firm_id": "master_firm_id",
        "parent_master_firm_id": "ultimate_owner_id",
        "parent_name_std": "ultimate_owner_name",
        "parent_country": "ultimate_owner_country",
    })
    chain["chain_length"] = 1

    # lookup: for a given owner, who is that owner's majority owner?
    one_level_up = majority[["year", "sub_master_firm_id", "parent_master_firm_id", "parent_name_std", "parent_country"]].rename(columns={
        "sub_master_firm_id": "ultimate_owner_id",
        "parent_master_firm_id": "next_id",
        "parent_name_std": "next_name",
        "parent_country": "next_country",
    })

    for _ in range(max_steps):
        step = chain.merge(one_level_up, on=["year", "ultimate_owner_id"], how="left", validate="m:1")
        moves_up = step["next_name"].notna()
        if not moves_up.any():
            return chain.reset_index(drop=True)
        step.loc[moves_up, "ultimate_owner_id"] = step.loc[moves_up, "next_id"]
        step.loc[moves_up, "ultimate_owner_name"] = step.loc[moves_up, "next_name"]
        step.loc[moves_up, "ultimate_owner_country"] = step.loc[moves_up, "next_country"]
        step.loc[moves_up, "chain_length"] += 1
        chain = step.drop(columns=["next_id", "next_name", "next_country"])

    raise ValueError(f"Chains did not end within {max_steps} steps: check the links for circular ownership.")


def ownership_status(panel, ultimate):
    """Classify every firm-year of the panel by who controls it.

    foreign-owned    ultimate owner is in another country
    domestic-owned   ultimate owner is in the same country
    group head       no majority owner, and ultimate owner of at least one firm
    standalone       no majority owner, and controls no firm
    """
    status = panel[["master_firm_id", "year", "country"]].merge(
        ultimate, on=["master_firm_id", "year"], how="left", validate="1:1"
    )
    heads = ultimate.dropna(subset=["ultimate_owner_id"])[["ultimate_owner_id", "year"]].drop_duplicates()
    heads = heads.rename(columns={"ultimate_owner_id": "master_firm_id"})
    status = status.merge(heads, on=["master_firm_id", "year"], how="left", validate="1:1", indicator="head_match")

    is_head = status["head_match"] == "both"
    controlled = status["ultimate_owner_name"].notna()
    foreign = status["ultimate_owner_country"] != status["country"]
    status["status"] = "standalone"
    status.loc[is_head, "status"] = "group head"
    status.loc[controlled & ~foreign, "status"] = "domestic-owned"
    status.loc[controlled & foreign, "status"] = "foreign-owned"
    status["chain_length"] = status["chain_length"].fillna(0).astype(int)
    return status.drop(columns=["head_match"])


#-----------------------------------------
# GROUPS
#-----------------------------------------

def group_summary(panel, ultimate):
    """Describe each group, one row per ultimate owner and year.

    A group is an ultimate owner plus the firms it controls. Only firms with
    a master ID are counted, because country and sector come from the panel.

    n_controlled   firms controlled, the owner itself not counted
    n_foreign      controlled firms located outside the owner's country
    n_countries    countries the group is present in, owner's country included
    n_sectors      sectors of the controlled firms and, if known, of the owner
    max_chain      longest chain of majority links in the group
    """
    firms = panel.drop_duplicates(subset="master_firm_id")[["master_firm_id", "country", "sector"]]
    members = ultimate.merge(firms, on="master_firm_id", how="left", validate="m:1")
    members["is_foreign"] = members["country"] != members["ultimate_owner_country"]

    owner_sector = firms.rename(columns={"master_firm_id": "ultimate_owner_id", "sector": "owner_sector"})
    members = members.merge(owner_sector[["ultimate_owner_id", "owner_sector"]], on="ultimate_owner_id", how="left", validate="m:1")

    rows = []
    group_key = ["year", "ultimate_owner_name", "ultimate_owner_country"]
    for (year, owner, owner_country), group in members.groupby(group_key):
        sectors = set(group["sector"].dropna()) | set(group["owner_sector"].dropna())
        rows.append({
            "year": year,
            "ultimate_owner_name": owner,
            "ultimate_owner_country": owner_country,
            "owner_has_master_id": bool(group["ultimate_owner_id"].notna().all()),
            "n_controlled": len(group),
            "n_foreign": int(group["is_foreign"].sum()),
            "n_countries": len(set(group["country"]) | {owner_country}),
            "n_sectors": len(sectors),
            "max_chain": int(group["chain_length"].max()),
        })
    out = pd.DataFrame(rows)
    out["is_multinational"] = out["n_foreign"] > 0
    return out.sort_values(["year", "n_controlled", "ultimate_owner_name"], ascending=[True, False, True]).reset_index(drop=True)


#-----------------------------------------
# NETWORK
#-----------------------------------------

def build_graph(links, year, min_share=0.0):
    """Directed graph for one year: an edge runs from parent to subsidiary.

    Nodes are (country, standardized name), so owners without a master ID
    are part of the network too. Links at or below min_share are left out.
    """
    graph = nx.DiGraph()
    for row in links[(links["year"] == year) & (links["ownership_share"] > min_share)].itertuples():
        parent = (row.parent_country, row.parent_name_std)
        sub = (row.subsidiary_country, row.subsidiary_name_std)
        graph.add_edge(parent, sub, share=row.ownership_share)
    return graph


def network_summary(links, min_share=0.0):
    """Network measures, one row per year, using links above min_share.

    cluster: a set of firms connected to each other by ownership links
    (a weakly connected component of the graph). With min_share=0 any stake
    connects two firms; with min_share=0.5 only majority stakes do.
    """
    rows = []
    for year in sorted(links["year"].unique()):
        graph = build_graph(links, year, min_share)
        clusters = [len(c) for c in nx.weakly_connected_components(graph)]
        cross_border = sum(1 for parent, sub in graph.edges if parent[0] != sub[0])
        acyclic = nx.is_directed_acyclic_graph(graph)
        rows.append({
            "year": year,
            "firms_in_network": graph.number_of_nodes(),
            "links": graph.number_of_edges(),
            "cross_border_links": cross_border,
            "share_cross_border": cross_border / graph.number_of_edges(),
            "clusters": len(clusters),
            "largest_cluster": max(clusters),
            "max_owners_of_one_firm": max(d for _, d in graph.in_degree()),
            "max_subsidiaries_of_one_owner": max(d for _, d in graph.out_degree()),
            "longest_chain": nx.dag_longest_path_length(graph) if acyclic else None,
            "circular_ownership": not acyclic,
        })
    return pd.DataFrame(rows)


#-----------------------------------------
# COMPARING GROUPS OF FIRMS
#-----------------------------------------

def firm_level_table(panel, status):
    """One row per firm, so that years of the same firm are not treated as independent.

    status               status in the firm's last year in the panel
    mean_assets          average total assets
    return_on_assets     total profit / total assets over the firm's years
    effective_tax_rate   total tax / total profit, over years with a profit and
                         a recorded tax; missing if there is no such year
    """
    data = panel.merge(status[["master_firm_id", "year", "status"]], on=["master_firm_id", "year"], validate="1:1")
    data = data.sort_values(["master_firm_id", "year"])

    taxed = data[(data["profit"] > 0) & data["tax"].notna()]
    etr = taxed.groupby("master_firm_id").agg(tax=("tax", "sum"), taxed_profit=("profit", "sum"))
    etr["effective_tax_rate"] = etr["tax"] / etr["taxed_profit"]

    firms = data.groupby("master_firm_id").agg(
        country=("country", "first"),
        sector=("sector", "first"),
        status=("status", "last"),
        n_years=("year", "size"),
        mean_assets=("assets", "mean"),
        total_profit=("profit", "sum"),
        total_assets=("assets", "sum"),
    )
    firms["return_on_assets"] = firms["total_profit"] / firms["total_assets"]
    firms = firms.join(etr["effective_tax_rate"]).reset_index()
    return firms.drop(columns=["total_profit", "total_assets"])


def permutation_test(a, b, n_permutations=5000, seed=0):
    """Two-sided permutation test for a difference in medians.

    Shuffles the group labels and asks how often a gap at least as large as
    the observed one appears by chance. Returns (observed gap, p-value).
    """
    a = np.asarray(pd.Series(a).dropna(), dtype=float)
    b = np.asarray(pd.Series(b).dropna(), dtype=float)
    observed = np.median(a) - np.median(b)
    pooled = np.concatenate([a, b])
    rng = np.random.default_rng(seed)
    count = 0
    for _ in range(n_permutations):
        rng.shuffle(pooled)
        gap = np.median(pooled[:len(a)]) - np.median(pooled[len(a):])
        if abs(gap) >= abs(observed):
            count += 1
    return observed, (count + 1) / (n_permutations + 1)
