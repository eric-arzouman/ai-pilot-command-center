/**
 * snapshot-builder.js — turns the 4 Snowflake result sets into the dashboard snapshot.
 *
 * Used by the browser (CSV drag-and-drop) and by tests/parity.mjs.
 * scripts/snapshot_builder.py is the Python twin used by the CLI refresh scripts.
 * KEEP THE TWO IN SYNC — `npm test` checks that they produce identical output.
 *
 * Each section is independent, so a partial upload only refreshes the sections
 * whose CSV was supplied:
 *   file 1 -> stages, teams, k1          file 3 -> k3, f3_stage, f3_mom, f3_risk, movers
 *   file 2 -> deals, inds, k2            file 4 -> months, products, mon_tot, k4
 */
(function (root) {
  'use strict';

  // ---- helpers -----------------------------------------------------------
  const num = v => { const n = parseFloat(v); return Number.isFinite(n) ? n : 0; };
  const numOrNull = v => { if (v === '' || v == null) return null; const n = parseFloat(v); return Number.isFinite(n) ? n : null; };
  const str = v => (v == null ? '' : String(v));
  const sum = (a, f) => a.reduce((t, x) => t + f(x), 0);
  const cmpStr = (a, b) => (a < b ? -1 : a > b ? 1 : 0);

  function parseCSV(text) {
    if (text.charCodeAt(0) === 0xFEFF) text = text.slice(1);
    const rows = []; let row = [], f = '', q = false;
    for (let i = 0; i < text.length; i++) {
      const c = text[i];
      if (q) {
        if (c === '"') { if (text[i + 1] === '"') { f += '"'; i++; } else q = false; }
        else f += c;
      } else if (c === '"') q = true;
      else if (c === ',') { row.push(f); f = ''; }
      else if (c === '\n' || c === '\r') {
        if (c === '\r' && text[i + 1] === '\n') i++;
        row.push(f); f = ''; rows.push(row); row = [];
      } else f += c;
    }
    if (f !== '' || row.length) { row.push(f); rows.push(row); }
    const nonEmpty = rows.filter(r => r.length > 1 || (r.length === 1 && r[0] !== ''));
    if (!nonEmpty.length) return [];
    const head = nonEmpty[0].map(h => h.trim());
    return nonEmpty.slice(1).map(r => { const o = {}; head.forEach((h, i) => { o[h] = r[i] === undefined ? '' : r[i]; }); return o; });
  }

  function bucket(stage) {
    if (/dead/i.test(stage)) return 'Dead / Duplicate';
    if (/closed lost/i.test(stage)) return 'Closed Lost';
    if (/closed[ -]won/i.test(stage)) return 'Closed Won';
    return 'Open pipeline';
  }
  function teamGroup(t) {
    if (t.startsWith('HLS')) return 'HLS';
    if (t.startsWith('FSI')) return 'FSI';
    if (/\bENT\b/.test(t)) return 'Enterprise';
    return 'Other';
  }

  // ---- file 1: revenue by team x stage ---------------------------------
  function buildRevenue(rows) {
    const stages = new Map(), teams = new Map();
    let earliest = null, latest = null;
    for (const r of rows) {
      const stage = r.STAGE_NAME, team = r.SALES_TEAM;
      const n = num(r.DEAL_COUNT), acv = num(r.TOTAL_REPORTING_ACV), ai = num(r.TOTAL_AI_ACV);
      if (!stages.has(stage)) stages.set(stage, { stage, deals: 0, acv: 0, ai: 0, bucket: bucket(stage) });
      const s = stages.get(stage); s.deals += n; s.acv += acv; s.ai += ai;
      if (!teams.has(team)) teams.set(team, { team, won_n: 0, won_acv: 0, won_ai: 0, lost_n: 0, lost_acv: 0, open_n: 0, open_acv: 0, open_ai: 0 });
      const t = teams.get(team), b = bucket(stage);
      if (b === 'Closed Won') { t.won_n += n; t.won_acv += acv; t.won_ai += ai; }
      else if (b === 'Closed Lost') { t.lost_n += n; t.lost_acv += acv; }
      else if (b === 'Open pipeline') { t.open_n += n; t.open_acv += acv; t.open_ai += ai; }
      if (r.EARLIEST_CLOSE && (earliest === null || r.EARLIEST_CLOSE < earliest)) earliest = r.EARLIEST_CLOSE;
      if (r.LATEST_CLOSE && (latest === null || r.LATEST_CLOSE > latest)) latest = r.LATEST_CLOSE;
    }
    const stageList = [...stages.values()].sort((a, b) => b.acv - a.acv);
    const teamList = [...teams.values()].map(t => {
      const d = t.won_n + t.lost_n;
      t.win_rate = d ? t.won_n / d : null; t.grp = teamGroup(t.team); return t;
    }).sort((a, b) => b.won_acv - a.won_acv);
    const won = stageList.filter(s => s.bucket === 'Closed Won'), open = stageList.filter(s => s.bucket === 'Open pipeline'), lost = stageList.filter(s => s.bucket === 'Closed Lost');
    const won_n = sum(won, s => s.deals), lost_n = sum(lost, s => s.deals);
    return {
      stages: stageList, teams: teamList,
      k1: {
        won_n, won_acv: sum(won, s => s.acv), won_ai: sum(won, s => s.ai), lost_n,
        open_n: sum(open, s => s.deals), open_acv: sum(open, s => s.acv), open_ai: sum(open, s => s.ai),
        teams: teams.size, rows: rows.length, earliest, latest, win_rate: (won_n + lost_n) ? won_n / (won_n + lost_n) : null
      }
    };
  }

  // ---- file 2: opportunity-level AI deals ------------------------------
  function buildDeals(rows) {
    const deals = rows.map(r => ({
      acct: str(r.ACCOUNT_NAME), name: str(r.NAME), team: str(r.SALES_TEAM), ind: str(r.SEGMENT_INDUSTRY_C) || '—',
      stage: str(r.STAGE_NAME), type: str(r.RECORD_TYPE_NAME_C), acv: num(r.REPORTING_ACV_C), ai: num(r.AI_ACV),
      close: str(r.CLOSE_DATE), created: str(r.OPP_CREATED_DATE), region: str(r.SALES_REGION_C), size: str(r.DEAL_SIZE_BANDS)
    }));
    const inds = new Map();
    for (const d of deals) { if (!inds.has(d.ind)) inds.set(d.ind, { ind: d.ind, n: 0, ai: 0 }); const i = inds.get(d.ind); i.n++; i.ai += d.ai; }
    const hls = deals.filter(d => d.ind === 'HLS');
    const closes = deals.map(d => d.close).filter(Boolean);
    return {
      deals, inds: [...inds.values()].sort((a, b) => b.ai - a.ai),
      k2: {
        n: deals.length, acv: sum(deals, d => d.acv), ai: sum(deals, d => d.ai), hls: hls.length, hls_ai: sum(hls, d => d.ai),
        ent: deals.filter(d => /\bENT\b/.test(d.team)).length, // any "ENT" team (HLS ENT *, FSI ENT, Mixed Industry ENT)
        min_close: closes.length ? closes.reduce((a, b) => (b < a ? b : a)) : null, max_close: closes.length ? closes.reduce((a, b) => (b > a ? b : a)) : null
      }
    };
  }

  // ---- file 3: per-account interaction trend ---------------------------
  function countBy(rows, key) {
    const m = new Map(); rows.forEach(r => { const k = str(r[key]); m.set(k, (m.get(k) || 0) + 1); });
    return [...m.entries()].map(([k, n]) => ({ k, n })).sort((a, b) => b.n - a.n);
  }
  function buildTrend(rows) {
    const cols = ['MA1_OLDEST', 'MA2_MID_OLD', 'MA3_MID_RECENT', 'MA4_MOST_RECENT'];
    const withAi = rows.filter(r => r.HAS_AI_PRODUCTS_FLAG === 'Has AI Products');
    const inScope = rows.filter(r => str(r.EXCLUDE_FROM_AI_ANALYSIS_THRESHOLD).toUpperCase() === 'FALSE');
    const ma = cols.map(c => sum(rows, r => num(r[c]))), maAi = cols.map(c => sum(withAi, r => num(r[c])));
    const movers = inScope.slice().sort((a, b) => num(b.MA4_MOST_RECENT) - num(a.MA4_MOST_RECENT)).slice(0, 200).map(r => ({
      id: str(r.SALESFORCEID), ma1: num(r.MA1_OLDEST), ma4: num(r.MA4_MOST_RECENT), delta: num(r.OVERALL_TREND),
      pct: numOrNull(r.PCT_CHANGE_VS_BASELINE), mom: str(r.MOMENTUM_BEHAVIOR), risk: str(r.RISK_STATUS), stage: str(r.AI_ADOPTION_STAGE)
    }));
    return {
      k3: {
        n: rows.length, has_ai: withAi.length, in_scope: inScope.length, ma, ma_ai: maAi,
        ma_growth: ma[0] ? ma[3] / ma[0] - 1 : null, high_risk: rows.filter(r => r.RISK_STATUS === 'High Risk').length
      },
      f3_stage: countBy(rows, 'AI_ADOPTION_STAGE'), f3_mom: countBy(rows, 'MOMENTUM_BEHAVIOR'), f3_risk: countBy(rows, 'RISK_STATUS'), movers
    };
  }

  // ---- file 4: weighted AI product metrics by month --------------------
  function buildWeighted(rows) {
    const months = [...new Set(rows.map(r => str(r.MONTH).slice(0, 10)).filter(Boolean))].sort();
    const prods = new Map();
    for (const r of rows) {
      const p = str(r.PRODUCT), m = str(r.MONTH).slice(0, 10);
      if (!prods.has(p)) prods.set(p, { p, total: 0, series: months.map(() => 0) });
      const o = prods.get(p), v = num(r.WEIGHTED_VALUE); o.total += v; o.series[months.indexOf(m)] += v;
    }
    const products = [...prods.values()].sort((a, b) => (b.total - a.total) || cmpStr(a.p, b.p));
    const synced = rows.map(r => str(r._FIVETRAN_SYNCED).slice(0, 10)).filter(Boolean).sort();
    return {
      months, products, mon_tot: months.map((_, i) => sum(products, p => p.series[i])),
      k4: {
        rows: rows.length, products: products.length, active: products.filter(p => p.total > 0).length,
        agentic: sum(products.filter(p => p.p.startsWith('Autopilot - Agentic')), p => p.total),
        total: sum(products, p => p.total), synced: synced.length ? synced[synced.length - 1] : null
      }
    };
  }

  const FILES = {
    1: { name: 'snowflake_1_revenue_by_team.csv', required: ['SALES_TEAM', 'STAGE_NAME', 'DEAL_COUNT', 'TOTAL_REPORTING_ACV', 'TOTAL_AI_ACV'], build: buildRevenue },
    2: { name: 'snowflake_2_recent_ai_deals.csv', required: ['NAME', 'ACCOUNT_NAME', 'STAGE_NAME', 'SALES_TEAM', 'REPORTING_ACV_C', 'AI_ACV', 'CLOSE_DATE'], build: buildDeals },
    3: { name: 'snowflake_3_ai_interactions_trend.csv', required: ['SALESFORCEID', 'MA1_OLDEST', 'MA4_MOST_RECENT', 'RISK_STATUS'], build: buildTrend },
    4: { name: 'snowflake_4_ai_attach_and_weighted.csv', required: ['PRODUCT', 'MONTH', 'WEIGHTED_VALUE'], build: buildWeighted }
  };

  /** Which of the 4 files is this? Matches by filename number, then by header columns. */
  function detectFile(filename, rows) {
    const m = /snowflake[_-]?([1-4])/i.exec(filename || '');
    if (m) return +m[1];
    const cols = rows.length ? Object.keys(rows[0]) : [];
    for (const k of [1, 2, 3, 4]) if (FILES[k].required.every(c => cols.includes(c))) return k;
    return null;
  }
  function validate(k, rows) {
    const cols = rows.length ? Object.keys(rows[0]) : [];
    const missing = FILES[k].required.filter(c => !cols.includes(c));
    if (!rows.length) return 'no data rows';
    return missing.length ? 'missing columns: ' + missing.join(', ') : null;
  }

  /** build({1: rows, 3: rows, ...}, previousSnapshot, source) -> new snapshot (untouched sections carried over). */
  function buildSnapshot(rowsByFile, prev, source) {
    const out = Object.assign({}, prev || {});
    for (const k of [1, 2, 3, 4]) if (rowsByFile[k]) Object.assign(out, FILES[k].build(rowsByFile[k]));
    out.lastUpdated = new Date().toISOString();
    out.source = source || 'unknown';
    return out;
  }

  const api = { parseCSV, buildSnapshot, detectFile, validate, FILES, buildRevenue, buildDeals, buildTrend, buildWeighted };
  if (typeof module !== 'undefined' && module.exports) module.exports = api; else root.SnapshotBuilder = api;
})(typeof window !== 'undefined' ? window : globalThis);
