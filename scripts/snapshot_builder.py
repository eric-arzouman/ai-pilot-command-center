"""
snapshot_builder.py — turns the 4 Snowflake result sets into the dashboard snapshot.

Python twin of public/js/snapshot-builder.js (used for browser CSV uploads).
KEEP THE TWO IN SYNC — `npm test` checks that they produce identical output.

Rows are lists of dicts keyed by the (upper-case) Snowflake column names, with
string values — exactly what csv.DictReader gives you. Use `normalize_rows`
on rows coming straight from the Snowflake connector.
"""
import csv
import datetime as dt
import json
import re
from decimal import Decimal
from pathlib import Path

CSV_FILES = {
    1: "snowflake_1_revenue_by_team.csv",
    2: "snowflake_2_recent_ai_deals.csv",
    3: "snowflake_3_ai_interactions_trend.csv",
    4: "snowflake_4_ai_attach_and_weighted.csv",
}


# ---- helpers ---------------------------------------------------------------
def _num(v):
    try:
        f = float(v)
        return f if f == f and f not in (float("inf"), float("-inf")) else 0
    except (TypeError, ValueError):
        return 0


def _num_or_none(v):
    if v is None or v == "":
        return None
    try:
        f = float(v)
        return f if f == f and f not in (float("inf"), float("-inf")) else None
    except (TypeError, ValueError):
        return None


def _s(v):
    return "" if v is None else str(v)


def _sum(items, f):
    return sum(f(x) for x in items)


def normalize_value(v):
    """Snowflake connector value -> the string a CSV export would contain."""
    if v is None:
        return ""
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, dt.datetime):
        return v.isoformat(sep=" ")
    if isinstance(v, dt.date):
        return v.isoformat()
    if isinstance(v, Decimal):
        return format(v, "f")
    return str(v)


def normalize_rows(columns, records):
    cols = [c.upper() if c.isupper() or c.startswith("_") else c for c in columns]
    return [{c: normalize_value(v) for c, v in zip(cols, rec)} for rec in records]


def read_csv(path):
    with open(path, newline="", encoding="utf-8-sig") as fh:
        return [{k.strip(): v for k, v in row.items()} for row in csv.DictReader(fh)]


def bucket(stage):
    if re.search("dead", stage, re.I):
        return "Dead / Duplicate"
    if re.search("closed lost", stage, re.I):
        return "Closed Lost"
    if re.search("closed[ -]won", stage, re.I):
        return "Closed Won"
    return "Open pipeline"


def team_group(t):
    if t.startswith("HLS"):
        return "HLS"
    if t.startswith("FSI"):
        return "FSI"
    if re.search(r"\bENT\b", t):
        return "Enterprise"
    return "Other"


# ---- file 1 ----------------------------------------------------------------
def build_revenue(rows):
    stages, teams = {}, {}
    earliest = latest = None
    for r in rows:
        stage, team = r["STAGE_NAME"], r["SALES_TEAM"]
        n, acv, ai = _num(r["DEAL_COUNT"]), _num(r["TOTAL_REPORTING_ACV"]), _num(r["TOTAL_AI_ACV"])
        b = bucket(stage)
        s = stages.setdefault(stage, {"stage": stage, "deals": 0, "acv": 0, "ai": 0, "bucket": b})
        s["deals"] += n; s["acv"] += acv; s["ai"] += ai
        t = teams.setdefault(team, {"team": team, "won_n": 0, "won_acv": 0, "won_ai": 0, "lost_n": 0,
                                    "lost_acv": 0, "open_n": 0, "open_acv": 0, "open_ai": 0})
        if b == "Closed Won":
            t["won_n"] += n; t["won_acv"] += acv; t["won_ai"] += ai
        elif b == "Closed Lost":
            t["lost_n"] += n; t["lost_acv"] += acv
        elif b == "Open pipeline":
            t["open_n"] += n; t["open_acv"] += acv; t["open_ai"] += ai
        e, l = r.get("EARLIEST_CLOSE"), r.get("LATEST_CLOSE")
        if e and (earliest is None or e < earliest):
            earliest = e
        if l and (latest is None or l > latest):
            latest = l
    stage_list = sorted(stages.values(), key=lambda s: -s["acv"])
    team_list = []
    for t in teams.values():
        d = t["won_n"] + t["lost_n"]
        t["win_rate"] = t["won_n"] / d if d else None
        t["grp"] = team_group(t["team"])
        team_list.append(t)
    team_list.sort(key=lambda t: -t["won_acv"])
    won = [s for s in stage_list if s["bucket"] == "Closed Won"]
    opn = [s for s in stage_list if s["bucket"] == "Open pipeline"]
    lost = [s for s in stage_list if s["bucket"] == "Closed Lost"]
    won_n, lost_n = _sum(won, lambda s: s["deals"]), _sum(lost, lambda s: s["deals"])
    return {
        "stages": stage_list, "teams": team_list,
        "k1": {"won_n": won_n, "won_acv": _sum(won, lambda s: s["acv"]), "won_ai": _sum(won, lambda s: s["ai"]),
               "lost_n": lost_n, "open_n": _sum(opn, lambda s: s["deals"]), "open_acv": _sum(opn, lambda s: s["acv"]),
               "open_ai": _sum(opn, lambda s: s["ai"]), "teams": len(teams), "rows": len(rows),
               "earliest": earliest, "latest": latest,
               "win_rate": won_n / (won_n + lost_n) if (won_n + lost_n) else None},
    }


# ---- file 2 ----------------------------------------------------------------
def build_deals(rows):
    deals = [{
        "acct": _s(r.get("ACCOUNT_NAME")), "name": _s(r.get("NAME")), "team": _s(r.get("SALES_TEAM")),
        "ind": _s(r.get("SEGMENT_INDUSTRY_C")) or "—", "stage": _s(r.get("STAGE_NAME")),
        "type": _s(r.get("RECORD_TYPE_NAME_C")), "acv": _num(r.get("REPORTING_ACV_C")), "ai": _num(r.get("AI_ACV")),
        "close": _s(r.get("CLOSE_DATE")), "created": _s(r.get("OPP_CREATED_DATE")),
        "region": _s(r.get("SALES_REGION_C")), "size": _s(r.get("DEAL_SIZE_BANDS")),
    } for r in rows]
    inds = {}
    for d in deals:
        i = inds.setdefault(d["ind"], {"ind": d["ind"], "n": 0, "ai": 0})
        i["n"] += 1; i["ai"] += d["ai"]
    hls = [d for d in deals if d["ind"] == "HLS"]
    closes = [d["close"] for d in deals if d["close"]]
    return {
        "deals": deals, "inds": sorted(inds.values(), key=lambda i: -i["ai"]),
        "k2": {"n": len(deals), "acv": _sum(deals, lambda d: d["acv"]), "ai": _sum(deals, lambda d: d["ai"]),
               "hls": len(hls), "hls_ai": _sum(hls, lambda d: d["ai"]),
               "ent": sum(1 for d in deals if re.search(r"\bENT\b", d["team"])),  # any "ENT" team
               "min_close": min(closes) if closes else None, "max_close": max(closes) if closes else None},
    }


# ---- file 3 ----------------------------------------------------------------
def _count_by(rows, key):
    m = {}
    for r in rows:
        k = _s(r.get(key)); m[k] = m.get(k, 0) + 1
    return [{"k": k, "n": n} for k, n in sorted(m.items(), key=lambda kv: -kv[1])]


def build_trend(rows):
    cols = ["MA1_OLDEST", "MA2_MID_OLD", "MA3_MID_RECENT", "MA4_MOST_RECENT"]
    with_ai = [r for r in rows if r.get("HAS_AI_PRODUCTS_FLAG") == "Has AI Products"]
    in_scope = [r for r in rows if _s(r.get("EXCLUDE_FROM_AI_ANALYSIS_THRESHOLD")).upper() == "FALSE"]
    ma = [_sum(rows, lambda r, c=c: _num(r.get(c))) for c in cols]
    ma_ai = [_sum(with_ai, lambda r, c=c: _num(r.get(c))) for c in cols]
    top = sorted(in_scope, key=lambda r: -_num(r.get("MA4_MOST_RECENT")))[:200]
    movers = [{"id": _s(r.get("SALESFORCEID")), "ma1": _num(r.get("MA1_OLDEST")), "ma4": _num(r.get("MA4_MOST_RECENT")),
               "delta": _num(r.get("OVERALL_TREND")), "pct": _num_or_none(r.get("PCT_CHANGE_VS_BASELINE")),
               "mom": _s(r.get("MOMENTUM_BEHAVIOR")), "risk": _s(r.get("RISK_STATUS")),
               "stage": _s(r.get("AI_ADOPTION_STAGE"))} for r in top]
    return {
        "k3": {"n": len(rows), "has_ai": len(with_ai), "in_scope": len(in_scope), "ma": ma, "ma_ai": ma_ai,
               "ma_growth": ma[3] / ma[0] - 1 if ma[0] else None,
               "high_risk": sum(1 for r in rows if r.get("RISK_STATUS") == "High Risk")},
        "f3_stage": _count_by(rows, "AI_ADOPTION_STAGE"), "f3_mom": _count_by(rows, "MOMENTUM_BEHAVIOR"),
        "f3_risk": _count_by(rows, "RISK_STATUS"), "movers": movers,
    }


# ---- file 4 ----------------------------------------------------------------
def build_weighted(rows):
    months = sorted({_s(r.get("MONTH"))[:10] for r in rows if _s(r.get("MONTH"))})
    prods = {}
    for r in rows:
        p, m, v = _s(r.get("PRODUCT")), _s(r.get("MONTH"))[:10], _num(r.get("WEIGHTED_VALUE"))
        o = prods.setdefault(p, {"p": p, "total": 0, "series": [0] * len(months)})
        o["total"] += v; o["series"][months.index(m)] += v
    products = sorted(prods.values(), key=lambda p: (-p["total"], p["p"]))
    synced = sorted(_s(r.get("_FIVETRAN_SYNCED"))[:10] for r in rows if _s(r.get("_FIVETRAN_SYNCED")))
    return {
        "months": months, "products": products,
        "mon_tot": [_sum(products, lambda p, i=i: p["series"][i]) for i in range(len(months))],
        "k4": {"rows": len(rows), "products": len(products), "active": sum(1 for p in products if p["total"] > 0),
               "agentic": _sum([p for p in products if p["p"].startswith("Autopilot - Agentic")], lambda p: p["total"]),
               "total": _sum(products, lambda p: p["total"]), "synced": synced[-1] if synced else None},
    }


BUILDERS = {1: build_revenue, 2: build_deals, 3: build_trend, 4: build_weighted}


def build_snapshot(rows_by_file, prev=None, source="unknown"):
    """rows_by_file: {1: rows, 2: rows, 3: rows, 4: rows}. Sections whose file is absent are carried over from prev."""
    out = dict(prev or {})
    for k, rows in rows_by_file.items():
        out.update(BUILDERS[k](rows))
    out["lastUpdated"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    out["source"] = source
    return out


# ---- sanitizing for the public site ---------------------------------------
def sanitize(snapshot):
    """Return a copy safe for a public site: customer names, opportunity names and
    Salesforce account IDs are replaced with stable anonymous labels. Aggregates
    (KPIs, stage/team/industry rollups, product series) are unchanged."""
    import copy
    s = copy.deepcopy(snapshot)
    labels = {}
    for i, d in enumerate(s.get("deals", []), 1):
        lab = labels.setdefault(d["acct"], f"Account {len(labels) + 1:03d}")
        d["acct"] = lab
        d["name"] = f"{lab} · {d.get('type') or 'Opportunity'} {i:03d}"
    for i, m in enumerate(s.get("movers", []), 1):
        m["id"] = f"Account {i:03d}"
    repo = s.get("repo")
    if repo and repo.get("named"):
        repo["named"] = [[f"Account group {chr(65 + i)}", n] for i, (_, n) in enumerate(repo["named"])]
    s["sanitized"] = True
    return s


# ---- snapshot file I/O -----------------------------------------------------
ROOT = Path(__file__).resolve().parent.parent
SNAPSHOT_PATH = ROOT / "public" / "data" / "snowflake-snapshot.json"          # sanitized, committed, published
FULL_SNAPSHOT_PATH = ROOT / "private" / "snowflake-snapshot.full.json"      # full detail, git-ignored


def load_snapshot(path=None):
    """Previous snapshot to carry untouched sections from (prefers the full local copy)."""
    for p in ([Path(path)] if path else [FULL_SNAPSHOT_PATH, SNAPSHOT_PATH]):
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except FileNotFoundError:
            continue
    return {}


def _write(snapshot, path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(snapshot, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def write_snapshot(snapshot):
    """Writes the full copy to private/ (git-ignored) and the sanitized copy to public/data/."""
    _write(snapshot, FULL_SNAPSHOT_PATH)
    _write(sanitize(snapshot), SNAPSHOT_PATH)
