-- =============================================================================
-- Query 2 — Recent AI / pilot opportunities (opportunity level)
-- Official Talkdesk query. Run as: role RND_TEAM · warehouse RND_WH · database PROD_ANALYTICS
-- Source : PROD_ANALYTICS.REVENUE_OPERATIONS.OPPORTUNITY_REPORT
-- Output : snowflake_2_recent_ai_deals.csv
-- Feeds  : Tab 1 'AI pipeline extract' KPI; Tab 2 industry bars + Opportunity explorer. Latest 150 by CLOSE_DATE.
-- =============================================================================
SELECT * FROM PROD_ANALYTICS.REVENUE_OPERATIONS.OPPORTUNITY_REPORT
WHERE AI_ACV > 0 OR LOWER(STAGE_NAME) LIKE '%pilot%'
ORDER BY CLOSE_DATE DESC
LIMIT 150;
