-- =============================================================================
-- Query 3 — Per-account AI interaction trend (moving averages)
-- Official Talkdesk query. Run as: role RND_TEAM · warehouse RND_WH · database PROD_ANALYTICS
-- Source : PROD_ANALYTICS.GAINSIGHT.AI_INTERACTIONS_MA_TREND_VW
-- Output : snowflake_3_ai_interactions_trend.csv
-- Feeds  : Tab 3 KPIs, moving-average chart, adoption/momentum/risk, accounts table. LIMIT 500 = a sample, not a census. Usage counts are not billed revenue.
-- =============================================================================
SELECT * FROM PROD_ANALYTICS.GAINSIGHT.AI_INTERACTIONS_MA_TREND_VW LIMIT 500;
