# AI Pilot Command Center

> **Internal working draft — confidential.** Not an official Talkdesk statement. The published site and this repo contain only a *sanitized* snapshot (customer names, opportunity names and Salesforce IDs are anonymized); the full-detail copy lives in git-ignored `private/` and must never be committed.

One dashboard that bridges **Salesforce opportunity ACV**, **live Gainsight AI interaction trends**, and the **AWS Bedrock / Databricks** toolchain used to build, evaluate and observe agent systems. It is a static site (no build step) that renders a JSON snapshot of four Snowflake queries.

## The 3-pillar architecture

| Pillar | Role | Status in this dashboard |
|---|---|---|
| **1 · Snowflake** | Commercial truth: *what did we sell, and is it being used?* Salesforce ACV/stage/team plus Gainsight AI interaction and weighted-usage views. | Live (snapshot refreshed from the four queries in `sql/`) |
| **2 · AWS Bedrock** | Build/eval engine: simulated user + judge, diagnose, summarize, agent-review, agent-inspector, analyze in `.toolkit`. | Verified (7 engines) — static content on Tab 4 |
| **3 · Databricks** | Runtime telemetry: *what did the agent actually do in production?* via `observability.evt_raw_msg_sum_observability`. | Pending PR #4195 + warehouse access — no telemetry shown yet |

The pillars join on the account: Snowflake ACV → Bedrock-evaluated agent → Databricks production traces.

## Snowflake sources

Connection: account `talkdesk.us-east-1` · authenticator `externalbrowser` (Okta SSO) · role `RND_TEAM` · warehouse `RND_WH` · database `PROD_ANALYTICS`.

| # | Query file | Source | Feeds |
|---|---|---|---|
| 1 | [`sql/01_revenue_by_team.sql`](sql/01_revenue_by_team.sql) | `PROD_ANALYTICS.REVENUE_OPERATIONS.OPPORTUNITY_REPORT` | Tab 1 KPIs; Tab 2 team bars + stage table |
| 2 | [`sql/02_recent_ai_deals.sql`](sql/02_recent_ai_deals.sql) | `PROD_ANALYTICS.REVENUE_OPERATIONS.OPPORTUNITY_REPORT` | Tab 2 industry bars + opportunity explorer |
| 3 | [`sql/03_ai_interactions_trend.sql`](sql/03_ai_interactions_trend.sql) | `PROD_ANALYTICS.GAINSIGHT.AI_INTERACTIONS_MA_TREND_VW` | Tab 3 trend chart, adoption/momentum/risk, accounts table |
| 4 | [`sql/04_ai_attach_and_weighted.sql`](sql/04_ai_attach_and_weighted.sql) | `PROD_ANALYTICS.GAINSIGHT.TD_PRODUCT_PERFORMANCE_WEIGHTED_AI_METRICS_VW` | Tab 3 weighted AI product chart |

> The SQL files are Talkdesk's official queries. Queries 2–4 carry row limits (150 / 500 / 500), so Tab 3 is a sample; remove a `LIMIT` for a full census. Queries 1–2 filter to AI-related opportunities (`AI_ACV > 0` or a stage containing "pilot"), so the Tab 1 closed-won / win-rate KPIs describe that subset, not all of Salesforce.

**Metric notes.** Sales reporting uses *Reporting ACV* (`REPORTING_ACV_C`); FP&A uses *Corporate ACV*. AI ACV is a different measure and can exceed Reporting ACV. Interaction counts are live usage — reliable for pilot tracking, but **do not convert them to billed revenue** (billing is reconciled monthly, with CSAP adjustments). Raw Salesforce staging/Fivetran queries must filter `IS_DELETED = FALSE`. Full lineage: [Data Dictionary & Source Lineage (Google Sheet)](https://docs.google.com/spreadsheets/d/1j1Ek3AkqLgbLsMO_SuJYvR-7nkg4yiR-PmUM9GqMTqQ/edit).

## Project layout

```
public/
  index.html                      dashboard (static; deployed by Vercel)
  js/snapshot-builder.js          CSV parsing + aggregation, used by the in-page refresh modal
  data/snowflake-snapshot.json    the data the page renders (has "lastUpdated")
sql/                              the four documented queries
scripts/
  refresh_from_snowflake.py       Snowflake -> snapshot (-> optional Vercel deploy)
  rebuild_from_csvs.py            CSV exports -> snapshot
  snapshot_builder.py             aggregation logic (Python twin of snapshot-builder.js)
  serve.mjs                       zero-dependency local server
tests/parity.mjs                  checks JS and Python builders agree
vercel.json  package.json  requirements.txt
```

## Run it locally

```bash
npm start            # http://localhost:3000   (needs Node 18+; no npm install required)
npm test             # JS/Python builder parity check against CSVs in ~/Downloads
```

Open via `npm start`, not by double-clicking `index.html` — the page `fetch`es the snapshot JSON.

## Refreshing the data

**A. CLI sync from Snowflake (Okta SSO)** — for anyone with Snowflake access:

```bash
pip install -r requirements.txt            # once (Python 3.9+; a venv is recommended)
npm run refresh:snowflake                  # approve the Okta login in your browser
npm run refresh:snowflake -- --deploy      # ...and then run `npx vercel --prod`
```

If the connector asks for a user, set `SNOWFLAKE_USER` to your SSO login. The snapshot is only written after all four queries succeed.

**B. From CSV exports** (e.g. run the queries in a Snowflake worksheet and download results as `snowflake_1_…` … `snowflake_4_…`):

```bash
npm run refresh:csv                        # uses the newest matching CSVs in ~/Downloads
npm run refresh:csv -- --dir ~/Desktop
```

**C. In the browser, no install:** click **🔄 Refresh Snowflake Data** in the hero → drop one or more CSVs. Every KPI, chart and table re-renders immediately and you can download the updated `snowflake-snapshot.json`. This only changes *your* browser session; to publish for the team, replace `public/data/snowflake-snapshot.json` with the download and commit.

CSV filenames must contain `snowflake_1` … `snowflake_4` (or have the expected columns). Raw CSVs are git-ignored because they contain customer data.

## Deploying to GitHub Pages (default) or Vercel

Pushing to `main` publishes `public/` via `.github/workflows/pages.yml`. **The Pages site is public**, so only the sanitized snapshot (`public/data/`) may ever be committed — the full-detail copy lives in git-ignored `private/`. Never commit raw CSVs or `private/`.

### Vercel (alternative)

```bash
npx vercel          # first time: link the project (Framework: Other; output dir comes from vercel.json)
npx vercel --prod
```

Or import the GitHub repo in Vercel — no build command is needed; `vercel.json` serves `public/`. Because the data is confidential, enable Vercel Deployment Protection and don't make the repo public. Pages are served with `noindex`.

## Fork / clone for your team

```bash
git clone <your-fork-or-repo-url> ai-pilot-command-center
cd ai-pilot-command-center
npm start
```

To start your own copy: fork (private), edit the queries in `sql/` if you want a different cut, run `npm run refresh:snowflake`, commit the snapshot, and deploy.

## Notes & caveats

- Tab 4 (repo readiness) is static content stored under `repo` in the snapshot; it is not refreshed from Snowflake and is carried forward on every refresh.
- Tab 3 data came from 500-row extracts — treat counts as a sample until the `LIMIT`s are removed.
- Close dates run out to 2030 because renewal placeholders are included.
- Whenever you change the aggregation logic, change **both** `public/js/snapshot-builder.js` and `scripts/snapshot_builder.py`, then run `npm test`.
