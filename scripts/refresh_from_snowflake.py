#!/usr/bin/env python3
"""
Pull fresh data from Talkdesk Snowflake (Okta SSO in your browser), run the four
queries in sql/, regenerate public/data/snowflake-snapshot.json and optionally
deploy to Vercel.

    npm run refresh:snowflake                  # refresh; asks about deploying if run in a terminal
    npm run refresh:snowflake -- --deploy      # refresh, then `npx vercel --prod`
    npm run refresh:snowflake -- --no-deploy   # refresh only, never ask

Requires:  pip install -r requirements.txt   (snowflake-connector-python)
Optional:  SNOWFLAKE_USER=you@talkdesk.com   (your SSO login name, if the connector asks for it)
"""
import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import snapshot_builder as sb  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SQL_DIR = ROOT / "sql"
QUERIES = {
    1: "01_revenue_by_team.sql",
    2: "02_recent_ai_deals.sql",
    3: "03_ai_interactions_trend.sql",
    4: "04_ai_attach_and_weighted.sql",
}
CONNECTION = dict(
    account="talkdesk.us-east-1",
    authenticator="externalbrowser",
    role="RND_TEAM",
    warehouse="RND_WH",
    database="PROD_ANALYTICS",
)


def load_sql(name: str) -> str:
    text = (SQL_DIR / name).read_text(encoding="utf-8")
    text = "\n".join(l for l in text.splitlines() if not l.lstrip().startswith("--"))
    return re.sub(r";\s*$", "", text.strip())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--deploy", action="store_true", help="run `npx vercel --prod` after refreshing")
    g.add_argument("--no-deploy", action="store_true", help="never deploy (and don't ask)")
    args = ap.parse_args()

    try:
        import snowflake.connector
    except ImportError:
        sys.exit("error: snowflake-connector-python is not installed.\n       Run:  pip install -r requirements.txt")

    params = dict(CONNECTION)
    if os.environ.get("SNOWFLAKE_USER"):
        params["user"] = os.environ["SNOWFLAKE_USER"]
    print(f"Connecting to {params['account']} as role {params['role']} — complete the Okta login in your browser…")
    conn = snowflake.connector.connect(**params)

    rows = {}
    try:
        cur = conn.cursor()
        for n, fname in QUERIES.items():
            cur.execute(load_sql(fname))
            cols = [c[0] for c in cur.description]
            rows[n] = sb.normalize_rows(cols, cur.fetchall())
            print(f"  ✓ {fname}: {len(rows[n]):,} rows")
            if not rows[n]:
                sys.exit(f"error: {fname} returned no rows — snapshot left untouched")
    finally:
        conn.close()

    snapshot = sb.build_snapshot(rows, sb.load_snapshot(), source="snowflake")
    sb.write_snapshot(snapshot)
    print(f"\nWrote {sb.SNAPSHOT_PATH} (sanitized, publishable)\n      {sb.FULL_SNAPSHOT_PATH} (full detail, git-ignored)\nlastUpdated = {snapshot['lastUpdated']}")

    deploy = args.deploy
    if not deploy and not args.no_deploy and sys.stdin.isatty():
        deploy = input("\nDeploy to Vercel now (npx vercel --prod)? [y/N] ").strip().lower() in ("y", "yes")
    if deploy:
        print("\nDeploying…")
        sys.exit(subprocess.call(["npx", "vercel", "--prod"], cwd=ROOT))
    print("\nNext: review `git diff`, commit, and push (or run again with --deploy).")


if __name__ == "__main__":
    main()
