#!/usr/bin/env node
// Checks that the browser builder (public/js/snapshot-builder.js) and the CLI builder
// (scripts/snapshot_builder.py) produce the same snapshot from the same CSVs.
//   npm test                     # uses ~/Downloads
//   npm test -- /path/to/csvs
import { createRequire } from 'node:module';
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { homedir } from 'node:os';
import { join, resolve } from 'node:path';
const require = createRequire(import.meta.url);
const SB = require('../public/js/snapshot-builder.js');
const dir = resolve((process.argv[2] || '~/Downloads').replace(/^~/, homedir()));

const newest = n => readdirSync(dir).filter(f => new RegExp(`^snowflake_${n}.*\\.csv$`).test(f))
  .map(f => join(dir, f)).sort((a, b) => statSync(b).mtimeMs - statSync(a).mtimeMs)[0];
const rows = {};
for (const n of [1, 2, 3, 4]) {
  const f = newest(n);
  if (!f) { console.error(`SKIP: snowflake_${n}_*.csv not found in ${dir}`); process.exit(0); }
  rows[n] = SB.parseCSV(readFileSync(f, 'utf8'));
}
const js = SB.buildSnapshot(rows, {}, 'csv');
const py = JSON.parse(execFileSync('python3', ['-I', '-c', `
import json,sys
sys.path.insert(0, ${JSON.stringify(resolve('scripts'))})
import snapshot_builder as sb
rows = {k: sb.read_csv(${JSON.stringify(dir)} + '/' + sorted(__import__('glob').glob('snowflake_%d*.csv' % k, root_dir=${JSON.stringify(dir)}), key=lambda p: __import__('os').path.getmtime(${JSON.stringify(dir)} + '/' + p))[-1]) for k in (1,2,3,4)}
print(json.dumps(sb.build_snapshot(rows, {}, 'csv')))
`], { maxBuffer: 1 << 28 }).toString());

let bad = 0;
const diff = (a, b, p) => {
  if (a && b && typeof a === 'object' && typeof b === 'object') {
    const ks = new Set([...Object.keys(a), ...Object.keys(b)]);
    for (const k of ks) diff(a[k], b[k], `${p}/${k}`);
  } else if (typeof a === 'number' && typeof b === 'number') {
    if (Math.abs(a - b) > 1e-6 * Math.max(1, Math.abs(b))) { bad++; console.error('DIFF', p, a, b); }
  } else if (a !== b) { bad++; console.error('DIFF', p, a, b); }
};
delete js.lastUpdated; delete py.lastUpdated;
diff(js, py, '');
if (bad) { console.error(`✗ ${bad} differences between JS and Python builders`); process.exit(1); }
console.log(`✓ JS and Python builders agree (${Object.keys(js).length} snapshot sections)`);
