"""Tests on a network small enough to check by hand.

Firms with a master ID (country):  A=1 (XA)  B=2 (XB)  C=3 (XA)  D=4 (XA)  E=5 (XA)  F=6 (XA)
Investor I (XB) has no master ID.

    A --80%--> B --60%--> C <--30%-- I
    A --40%--> E <--35%-- I            (no majority owner)
    I --100%-> F                       (majority owner outside the financial module)
    D                                  (no owner)
"""

import pandas as pd
import pytest

import ownership_metrics as om


YEAR = 2020
FIRMS = {"a": (1, "XA"), "b": (2, "XB"), "c": (3, "XA"), "d": (4, "XA"), "e": (5, "XA"), "f": (6, "XA"), "i": (None, "XB")}


def make_links(edges, year=YEAR):
    rows = []
    for parent, sub, share in edges:
        rows.append({
            "year": year,
            "sub_master_firm_id": FIRMS[sub][0],
            "parent_master_firm_id": FIRMS[parent][0],
            "subsidiary_name_std": sub,
            "parent_name_std": parent,
            "subsidiary_country": FIRMS[sub][1],
            "parent_country": FIRMS[parent][1],
            "ownership_share": share,
        })
    links = pd.DataFrame(rows)
    for col in ["sub_master_firm_id", "parent_master_firm_id"]:
        links[col] = links[col].astype("Int64")
    return links


@pytest.fixture
def links():
    return make_links([("a", "b", 0.8), ("b", "c", 0.6), ("i", "c", 0.3), ("a", "e", 0.4), ("i", "e", 0.35), ("i", "f", 1.0)])


@pytest.fixture
def panel():
    return pd.DataFrame({
        "master_firm_id": [1, 2, 3, 4, 5, 6],
        "year": YEAR,
        "country": ["XA", "XB", "XA", "XA", "XA", "XA"],
        "sector": ["Finance", "Finance", "Energy", "Energy", "Services", "Services"],
    })


def test_concentration(links):
    result = om.concentration(links).set_index("master_firm_id")
    c, e = result.loc[3], result.loc[5]
    assert c["n_owners"] == 2
    assert c["top_share"] == pytest.approx(0.6)
    assert c["recorded_share"] == pytest.approx(0.9)
    assert c["hhi"] == pytest.approx(0.6**2 + 0.3**2)
    assert c["has_majority_owner"]
    assert e["hhi"] == pytest.approx(0.4**2 + 0.35**2)
    assert not e["has_majority_owner"]
    assert result.loc[6, "hhi"] == pytest.approx(1.0)


def test_exactly_half_is_not_a_majority():
    result = om.concentration(make_links([("a", "b", 0.5), ("i", "b", 0.5)]))
    assert not result["has_majority_owner"].iloc[0]


def test_ultimate_owner_follows_the_chain(links):
    result = om.ultimate_owners(links).set_index("master_firm_id")
    assert set(result.index) == {2, 3, 6}             # E has no majority owner
    assert result.loc[2, "ultimate_owner_id"] == 1
    assert result.loc[3, "ultimate_owner_id"] == 1     # C -> B -> A
    assert result.loc[3, "chain_length"] == 2
    assert result.loc[2, "chain_length"] == 1


def test_ultimate_owner_outside_the_financial_module(links):
    f = om.ultimate_owners(links).set_index("master_firm_id").loc[6]
    assert pd.isna(f["ultimate_owner_id"])
    assert f["ultimate_owner_name"] == "i"
    assert f["ultimate_owner_country"] == "XB"


def test_ownership_status(links, panel):
    status = om.ownership_status(panel, om.ultimate_owners(links)).set_index("master_firm_id")["status"]
    assert status.to_dict() == {
        1: "group head",
        2: "foreign-owned",     # B (XB) is owned by A (XA)
        3: "domestic-owned",    # C (XA) is owned through B (XB), but its ultimate owner A is in XA
        4: "standalone",
        5: "standalone",        # two minority owners, nobody controls it
        6: "foreign-owned",     # owner I (XB) is outside the financial module but its country is known
    }


def test_group_summary(links, panel):
    groups = om.group_summary(panel, om.ultimate_owners(links)).set_index("ultimate_owner_name")
    a, i = groups.loc["a"], groups.loc["i"]
    assert (a["n_controlled"], a["n_foreign"], a["n_countries"], a["max_chain"]) == (2, 1, 2, 2)
    assert a["n_sectors"] == 2                         # Finance (A, B) and Energy (C)
    assert a["is_multinational"]
    assert a["owner_has_master_id"]
    assert (i["n_controlled"], i["n_foreign"]) == (1, 1)
    assert not i["owner_has_master_id"]


def test_network_summary(links):
    net = om.network_summary(links).iloc[0]
    assert net["firms_in_network"] == 6                # D has no link
    assert net["links"] == 6
    assert net["cross_border_links"] == 5              # every link except A -> E
    assert net["clusters"] == 1
    assert net["longest_chain"] == 2
    assert net["max_owners_of_one_firm"] == 2
    assert net["max_subsidiaries_of_one_owner"] == 3   # I owns stakes in C, E and F
    assert not net["circular_ownership"]


def test_circular_ownership_is_reported():
    loop = make_links([("a", "b", 0.6), ("b", "a", 0.6)])
    with pytest.raises(ValueError, match="circular"):
        om.ultimate_owners(loop)
    assert om.network_summary(loop).iloc[0]["circular_ownership"]


def test_two_majority_owners_are_rejected():
    with pytest.raises(ValueError, match="two majority owners"):
        om.majority_links(make_links([("a", "c", 0.6), ("b", "c", 0.7)]))


def test_ownership_can_change_between_years():
    links = pd.concat([make_links([("a", "c", 0.9)], year=2020), make_links([("b", "c", 0.9)], year=2021)])
    result = om.ultimate_owners(links).set_index("year")["ultimate_owner_id"]
    assert result.to_dict() == {2020: 1, 2021: 2}


def test_firm_level_table():
    panel = pd.DataFrame({
        "master_firm_id": [1, 1, 1],
        "year": [2020, 2021, 2022],
        "country": "XA", "sector": "Energy",
        "profit": [100, -50, 300],
        "tax": [20, 0, None],                          # 2022 tax is missing
        "assets": [1000, 1000, 2000],
    })
    status = pd.DataFrame({"master_firm_id": 1, "year": [2020, 2021, 2022], "status": ["standalone", "standalone", "foreign-owned"]})
    firm = om.firm_level_table(panel, status).iloc[0]
    assert firm["status"] == "foreign-owned"           # status of the last year
    assert firm["return_on_assets"] == pytest.approx(350 / 4000)
    assert firm["effective_tax_rate"] == pytest.approx(20 / 100)   # only 2020 has a profit and a recorded tax


def test_permutation_test():
    same = list(range(20))
    gap, p = om.permutation_test(same, same, n_permutations=500)
    assert gap == 0 and p == 1.0
    gap, p = om.permutation_test(range(1, 11), range(101, 111), n_permutations=500)
    assert gap == -100 and p < 0.01
