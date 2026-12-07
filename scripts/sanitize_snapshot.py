#!/usr/bin/env python3
"""
Sanitize a full snapshot for the public site.

    npm run publish:sanitize                         # private/snowflake-snapshot.full.json -> public/data/
    npm run publish:sanitize -- path/to/download.json   # e.g. the JSON downloaded from the browser modal
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import snapshot_builder as sb  # noqa: E402

src = Path(sys.argv[1]).expanduser() if len(sys.argv) > 1 else sb.FULL_SNAPSHOT_PATH
full = sb.load_snapshot(src)
if not full:
    sys.exit(f"error: {src} not found or empty")
sb._write(sb.sanitize(full), sb.SNAPSHOT_PATH)
if src != sb.FULL_SNAPSHOT_PATH:
    sb._write(full, sb.FULL_SNAPSHOT_PATH)
print(f"Wrote sanitized snapshot -> {sb.SNAPSHOT_PATH}")
