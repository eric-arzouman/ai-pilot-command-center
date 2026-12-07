-- =============================================================================
-- Query 1 — Revenue by sales team x stage (AI-related opportunities)
-- Official Talkdesk query. Run as: role RND_TEAM · warehouse RND_WH · database PROD_ANALYTICS
-- Source : PROD_ANALYTICS.REVENUE_OPERATIONS.OPPORTUNITY_REPORT
-- Output : snowflake_1_revenue_by_team.csv
-- Feeds  : Tab 1 KPIs; Tab 2 team bars + stage table. Grain: SALES_TEAM x STAGE_NAME. TOTAL_REPORTING_ACV = SUM(REPORTING_ACV_C), TOTAL_AI_ACV = SUM(AI_ACV).
-- =============================================================================
SELECT SALES_TEAM, STAGE_NAME, COUNT(*) AS DEAL_COUNT, ROUND(SUM(REPORTING_ACV_C), 0) AS TOTAL_REPORTING_ACV, ROUND(SUM(AI_ACV), 0) AS TOTAL_AI_ACV, MIN(CLOSE_DATE) AS EARLIEST_CLOSE, MAX(CLOSE_DATE) AS LATEST_CLOSE
FROM PROD_ANALYTICS.REVENUE_OPERATIONS.OPPORTUNITY_REPORT
WHERE AI_ACV > 0 OR LOWER(STAGE_NAME) LIKE '%pilot%'
GROUP BY SALES_TEAM, STAGE_NAME
ORDER BY TOTAL_AI_ACV DESC NULLS LAST;
