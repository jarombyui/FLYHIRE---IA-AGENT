-- Debug queries aligned with the SolarTech scenario.

-- 1. Totals
SELECT COUNT(*) AS total_leads FROM leads;
SELECT * FROM companies;

-- 2. Funnel
SELECT status, COUNT(*) AS total,
       ROUND(COUNT(*) * 100.0 / (SELECT COUNT(*) FROM leads), 2) AS pct
FROM leads
GROUP BY status
ORDER BY total DESC;

-- 3. Source mix vs conversion
SELECT source,
       COUNT(*) AS total,
       SUM(CASE WHEN status = 'Converted' THEN 1 ELSE 0 END) AS converted,
       SUM(CASE WHEN appointment_booked THEN 1 ELSE 0 END) AS appointments,
       SUM(CASE WHEN last_contacted_at IS NULL THEN 1 ELSE 0 END) AS never_contacted
FROM leads
GROUP BY source
ORDER BY total DESC;

-- 4. Follow-up gap (root-cause evidence)
SELECT
    COUNT(*) FILTER (WHERE last_contacted_at IS NULL) AS never_contacted,
    COUNT(*) FILTER (WHERE status = 'New') AS new_leads,
    COUNT(*) FILTER (WHERE appointment_booked) AS appointments,
    ROUND(COUNT(*) FILTER (WHERE appointment_booked) * 100.0 / COUNT(*), 2) AS appointment_rate
FROM leads;

-- 5. Paid leads that were never contacted (wasted ad spend proxy)
SELECT source, COUNT(*) AS uncontacted_paid_leads
FROM leads
WHERE source IN ('Google Ads', 'Facebook Ads')
  AND last_contacted_at IS NULL
GROUP BY source;

-- 6. Ads vs CRM
SELECT * FROM ads_campaigns;
SELECT SUM(spend) AS monthly_spend, SUM(leads_generated) AS paid_leads
FROM ads_campaigns;

-- 7. HITL audit
SELECT id, action_type, status, decided_by, created_at, executed_at, result
FROM action_logs
ORDER BY created_at DESC
LIMIT 20;

-- 8. Recent CRM writes after an approved action
SELECT * FROM interactions ORDER BY occurred_at DESC LIMIT 25;
