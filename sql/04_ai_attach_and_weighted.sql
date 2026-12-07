-- =============================================================================
-- Query 4 — Weighted AI product performance by month
-- Official Talkdesk query. Run as: role RND_TEAM · warehouse RND_WH · database PROD_ANALYTICS
-- Source : PROD_ANALYTICS.GAINSIGHT.TD_PRODUCT_PERFORMANCE_WEIGHTED_AI_METRICS_VW
-- Output : snowflake_4_ai_attach_and_weighted.csv
-- Feeds  : Tab 3 weighted AI product chart + bars. LIMIT 500 = a sample, not a census.
-- =============================================================================
SELECT * FROM PROD_ANALYTICS.GAINSIGHT.TD_PRODUCT_PERFORMANCE_WEIGHTED_AI_METRICS_VW LIMIT 500;
