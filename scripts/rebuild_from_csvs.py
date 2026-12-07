#!/usr/bin/env python3
"""
Rebuild public/data/snowflake-snapshot.json from the latest Snowflake CSV exports.

    npm run refresh:csv                       # looks in ~/Downloads
    npm run refresh:csv -- --dir ~/Desktop    # or anywhere else

For each snowflake_<N>_*.csv (N = 1..4) the most recently modified file wins
(so "snowflake_1_revenue_by_team (1).csv" browser duplicates are fine). Missing
files are skipped and that section of the snapshot is kept as it was.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import snapshot_builder as sb  # noqa: E402


def newest(directory: Path, n: int):
    hits = sorted(directory.glob(f"snowflake_{n}*.csv"), key=lambda p: p.stat().st_mtime, reverse=True)
    return hits[0] if hits else None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", default="~/Downloads", help="folder with the CSV exports (default: ~/Downloads)")
    args = ap.parse_args()
    directory = Path(args.dir).expanduser()

    rows, used = {}, []
    for n in (1, 2, 3, 4):
        path = newest(directory, n)
        if not path:
            print(f"  - snowflake_{n}_*.csv not found in {directory} — keeping existing section(s)")
            continue
        data = sb.read_csv(path)
        if not data:
            sys.exit(f"error: {path.name} has no data rows")
        rows[n] = data
        used.append(path.name)
        print(f"  ✓ {path.name}: {len(data):,} rows")
    if not rows:
        sys.exit(f"error: no snowflake_1..4 CSVs found in {directory}")

    snapshot = sb.build_snapshot(rows, sb.load_snapshot(), source="csv")
    sb.write_snapshot(snapshot)
    print(f"\nWrote {sb.SNAPSHOT_PATH} (sanitized, publishable)\n      {sb.FULL_SNAPSHOT_PATH} (full detail, git-ignored)\nlastUpdated = {snapshot['lastUpdated']}")


if __name__ == "__main__":
    main()
