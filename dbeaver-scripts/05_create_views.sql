-- Analytical views for DBeaver debugging.

CREATE OR REPLACE VIEW lead_summary AS
SELECT
    status,
    COUNT(*) AS quantity,
    ROUND(COUNT(*) * 100.0 / (SELECT COUNT(*) FROM leads), 2) AS percentage,
    SUM(CASE WHEN appointment_booked THEN 1 ELSE 0 END) AS appointments
FROM leads
GROUP BY status
ORDER BY quantity DESC;

CREATE OR REPLACE VIEW stale_leads AS
SELECT
    id,
    name,
    email,
    source,
    status,
    lead_score,
    created_at,
    last_contacted_at,
    EXTRACT(DAY FROM NOW() - created_at)::int AS days_old
FROM leads
WHERE status IN ('New', 'Contacted')
  AND last_contacted_at IS NULL
ORDER BY lead_score DESC, created_at ASC;

CREATE OR REPLACE VIEW source_performance AS
SELECT
    source,
    COUNT(*) AS total_leads,
    SUM(CASE WHEN status = 'Converted' THEN 1 ELSE 0 END) AS converted,
    SUM(CASE WHEN appointment_booked THEN 1 ELSE 0 END) AS appointments,
    SUM(CASE WHEN last_contacted_at IS NULL THEN 1 ELSE 0 END) AS never_contacted,
    ROUND(
        SUM(CASE WHEN appointment_booked THEN 1 ELSE 0 END) * 100.0 / NULLIF(COUNT(*), 0),
        2
    ) AS appointment_rate
FROM leads
GROUP BY source
ORDER BY appointment_rate DESC NULLS LAST;

CREATE OR REPLACE VIEW ads_vs_pipeline AS
SELECT
    c.platform,
    c.spend,
    c.leads_generated,
    c.cost_per_lead,
    COUNT(l.id) AS crm_leads,
    SUM(CASE WHEN l.last_contacted_at IS NULL THEN 1 ELSE 0 END) AS never_contacted
FROM ads_campaigns c
LEFT JOIN leads l
    ON l.company_id = c.company_id
   AND l.source = c.platform
GROUP BY c.platform, c.spend, c.leads_generated, c.cost_per_lead;
