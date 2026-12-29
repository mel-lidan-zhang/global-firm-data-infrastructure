"""Create the mock input files in data/mock_data/.

Everything here is synthetic. Firm names, numbers and ownership links are
drawn from a seeded random generator and do not represent real firms.
Country codes XA-XF are ISO 3166 "user-assigned" codes: they are reserved
for private use and can never stand for a real country.

What the generator builds
- Business groups: a holding at the top, subsidiaries up to three levels
  below it, some of them abroad.
- Standalone firms with no owner.
- Minority co-owners, including investors that are not in the financial
  module (so some parents cannot be matched).
- Ownership changes over time (a subsidiary or a standalone firm is taken
  over by another group).
- Data problems, planted on purpose so the checks have something to find:
  name variants, missing values, an invalid reporting scope, firms that
  enter late or exit early, subsidiaries with no financial data.

What it does NOT build
- Any relation between a firm's financials and its ownership, country or
  sector. Size, profit margin and tax rate are drawn from the same
  distributions for every firm. Any gap between groups of firms in the
  analysis is therefore sampling noise, not a result.

Only random.Random(seed).random() is used, because Python guarantees that
sequence across versions. The same seed gives the same files everywhere.

Run from any directory:  python src/01_create_mock_data.py
"""

from pathlib import Path
import random
import pandas as pd


# Paths are relative to the repository root, not the current directory
ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "mock_data"
DATA.mkdir(parents=True, exist_ok=True)


#-----------------------------------------
# SETTINGS
#-----------------------------------------

SEED = 2026
YEARS = [2018, 2019, 2020, 2021, 2022]
COUNTRIES = ["XA", "XB", "XC", "XD", "XE", "XF"]
SECTORS = ["Manufacturing", "Services", "Finance", "Energy", "Technology"]

N_GROUPS = 12              # business groups (one holding each)
N_STANDALONE = 28          # firms with no owner at the start
N_INVESTORS = 8            # co-owners that are not in the financial module
N_TAKEOVERS_SUB = 6        # subsidiaries that move to another group
N_TAKEOVERS_STANDALONE = 4 # standalone firms bought by a group
N_OUTSIDE_OWNED = 5        # standalone firms majority-owned by an outside investor
N_NO_FINANCIALS = 5        # subsidiaries that have no rows in the financial module

SIZE_CLASSES = [300, 1000, 3000, 10000, 30000, 100000]   # base total assets

# Planted data problems (share of rows)
P_MISSING_PROFIT = 0.015
P_MISSING_ASSETS = 0.015
P_MISSING_TAX = 0.03
P_INVALID_SCOPE = 0.02
P_NAME_VARIANT = 0.08


#-----------------------------------------
# RANDOM HELPERS (built on rng.random() only)
#-----------------------------------------

rng = random.Random(SEED)

def uniform(low, high):
    return low + (high - low) * rng.random()

def randint(low, high):
    """Integer between low and high, both included."""
    return low + int(rng.random() * (high - low + 1))

def choice(items):
    return items[int(rng.random() * len(items))]

def chance(p):
    return rng.random() < p

def name_variant(name):
    """Return the name as it might be typed in another source."""
    kind = randint(1, 3)
    if kind == 1:
        return name.upper()
    if kind == 2:
        return name.replace(" ", "  ") + " "
    return " " + name.lower()


#-----------------------------------------
# FIRMS
#-----------------------------------------

firms = []       # every firm, in creation order
links = []       # ownership links: parent, sub, share, first year, last year
firm_counter = 0

def new_firm(kind, country, sector, group=None, name=None):
    """Create a firm. Financial traits never depend on kind or ownership."""
    global firm_counter
    if name is None:
        firm_counter += 1
        name = f"Demo Firm {firm_counter:03d}"
    firm = {
        "name": name,
        "kind": kind,                 # used only inside this script
        "country": country,
        "sector": sector,
        "group": group,
        "has_financials": True,
        "scope": choice(["consolidated", "unconsolidated"]),
        "base_assets": choice(SIZE_CLASSES) * uniform(0.6, 1.6),
        "margin": uniform(-0.02, 0.14),
        "tax_rate": uniform(0.12, 0.32),
        "first_year": YEARS[0],
        "last_year": YEARS[-1],
    }
    firms.append(firm)
    return firm

def add_link(parent, sub, share, first_year=YEARS[0], last_year=YEARS[-1]):
    links.append({
        "parent": parent, "sub": sub, "share": round(share, 2),
        "first_year": first_year, "last_year": last_year, "main": False,
    })
    return links[-1]

def other_country(country):
    return choice([c for c in COUNTRIES if c != country])


def new_subsidiary(parent, level):
    """Create a subsidiary of `parent`: often in the group's home country and sector."""
    head = heads[-1]
    country = head["country"] if chance(0.55) else other_country(head["country"])
    sector = parent["sector"] if chance(0.6) else choice(SECTORS)
    sub = new_firm("subsidiary", country, sector, group=head["group"])
    sub["tree_parent"] = parent
    sub["level"] = level
    return sub


# Business groups: holding -> level 1 -> level 2 -> level 3
heads = []
for g in range(1, N_GROUPS + 1):
    head = new_firm("head", choice(COUNTRIES), choice(SECTORS), group=g, name=f"Demo Group {g:02d} Holdings")
    heads.append(head)
    for _ in range(randint(2, 5)):
        level1 = new_subsidiary(head, 1)
        if chance(0.5):
            for _ in range(randint(1, 3)):
                level2 = new_subsidiary(level1, 2)
                if chance(0.25):
                    new_subsidiary(level2, 3)

subsidiaries = [f for f in firms if f["kind"] == "subsidiary"]

# Standalone firms
standalone = [new_firm("standalone", choice(COUNTRIES), choice(SECTORS)) for _ in range(N_STANDALONE)]

# Outside investors: they own shares but have no rows in the financial module
investors = [
    {"name": f"Demo Investor {i:02d}", "country": choice(COUNTRIES), "kind": "investor", "group": None}
    for i in range(1, N_INVESTORS + 1)
]


#-----------------------------------------
# OWNERSHIP LINKS
#-----------------------------------------

for sub in subsidiaries:
    # Stake of the main owner: wholly owned, majority, or largest minority
    draw = rng.random()
    if draw < 0.40:
        main_share = 1.0
    elif draw < 0.85:
        main_share = round(uniform(0.51, 0.95), 2)
    else:
        main_share = round(uniform(0.30, 0.50), 2)
    main_link = add_link(sub["tree_parent"], sub, main_share)
    main_link["main"] = True

    # Minority co-owners take part of what is left, always less than the main owner
    remaining = round(1.0 - main_share, 2)
    n_co_owners = 0 if remaining < 0.05 or not chance(0.6) else randint(1, 2)
    used = [sub["tree_parent"]["name"]]
    for _ in range(n_co_owners):
        share = round(min(remaining * uniform(0.3, 0.9), main_share - 0.01), 2)
        if share < 0.02:
            break
        if chance(0.5):
            pool = investors
        else:
            pool = [h for h in heads if h["group"] != sub["group"]] + standalone
        pool = [p for p in pool if p["name"] not in used]
        co_owner = choice(pool)
        used.append(co_owner["name"])
        add_link(co_owner, sub, share)
        remaining = round(remaining - share, 2)

# Takeovers of level-1 subsidiaries: another group's holding buys the main stake
level1_subs = [s for s in subsidiaries if s["level"] == 1]
for _ in range(N_TAKEOVERS_SUB):
    target = choice([s for s in level1_subs if "taken_over" not in s])
    target["taken_over"] = True
    year = choice(YEARS[2:])
    old = [l for l in links if l["sub"] is target and l["main"]][0]
    co_owner_names = [l["parent"]["name"] for l in links if l["sub"] is target]
    buyer = choice([h for h in heads if h["group"] != target["group"] and h["name"] not in co_owner_names])
    old["last_year"] = year - 1
    add_link(buyer, target, old["share"], first_year=year)["main"] = True

# Takeovers of standalone firms by a group
for _ in range(N_TAKEOVERS_STANDALONE):
    target = choice([s for s in standalone if "owned" not in s])
    target["owned"] = True
    add_link(choice(heads), target, round(uniform(0.51, 1.0), 2), first_year=choice(YEARS[1:]))["main"] = True

# Standalone firms whose majority owner is outside the financial module
for _ in range(N_OUTSIDE_OWNED):
    target = choice([s for s in standalone if "owned" not in s])
    target["owned"] = True
    add_link(choice(investors), target, round(uniform(0.51, 1.0), 2))["main"] = True


#-----------------------------------------
# PLANTED DATA PROBLEMS AT FIRM LEVEL
#-----------------------------------------

# Subsidiaries that appear in the ownership module but have no financial rows
candidates = [s for s in subsidiaries if not any(l["parent"] is s for l in links)]
for _ in range(N_NO_FINANCIALS):
    firm = choice([s for s in candidates if s["has_financials"]])
    firm["has_financials"] = False

# Late entry and early exit
for firm in firms:
    if chance(0.15):
        firm["first_year"] = choice(YEARS[1:3])
    elif chance(0.10):
        firm["last_year"] = choice(YEARS[2:4])


#-----------------------------------------
# CREATE FINANCIAL RAW DATA
#-----------------------------------------

rows = []
for firm in firms:
    if not firm["has_financials"]:
        continue
    assets = firm["base_assets"]
    for year in YEARS:
        assets = assets * uniform(0.97, 1.10)
        margin = firm["margin"] + uniform(-0.04, 0.04)
        rate = firm["tax_rate"] + uniform(-0.03, 0.03)
        profit = round(assets * margin)
        tax = round(profit * rate) if profit > 0 else 0
        if not firm["first_year"] <= year <= firm["last_year"]:
            continue
        rows.append({
            "firm_name": name_variant(firm["name"]) if chance(P_NAME_VARIANT) else firm["name"],
            "country": firm["country"],
            "sector": firm["sector"],
            "year": year,
            "reporting_scope": "not reported" if chance(P_INVALID_SCOPE) else firm["scope"],
            "profit": None if chance(P_MISSING_PROFIT) else profit,
            "tax": None if chance(P_MISSING_TAX) else tax,
            "assets": None if chance(P_MISSING_ASSETS) else round(assets),
        })

financial = pd.DataFrame(rows)
for col in ["profit", "tax", "assets"]:
    financial[col] = financial[col].astype("Int64")   # whole numbers, missing allowed

financial.to_csv(DATA / "financial.csv", index=False)

print("Wrote:", (DATA / "financial.csv").relative_to(ROOT).as_posix(), f"({len(financial)} rows)")


#-----------------------------------------
# CREATE OWNERSHIP RAW DATA
#-----------------------------------------

rows = []
for link in links:
    parent, sub = link["parent"], link["sub"]
    for year in range(link["first_year"], link["last_year"] + 1):
        rows.append({
            "parent_name": name_variant(parent["name"]) if chance(P_NAME_VARIANT) else parent["name"],
            "subsidiary_name": name_variant(sub["name"]) if chance(P_NAME_VARIANT) else sub["name"],
            "parent_country": parent["country"],
            "subsidiary_country": sub["country"],
            "year": year,
            "ownership_share": link["share"],
        })

ownership = pd.DataFrame(rows)

ownership.to_csv(DATA / "ownership.csv", index=False)

print("Wrote:", (DATA / "ownership.csv").relative_to(ROOT).as_posix(), f"({len(ownership)} rows)")
