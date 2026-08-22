-- Deterministic seed for DBeaver-only setup.
-- Prefer `python -m app.db.seed` for realistic Faker names and embeddings.
-- This script creates SolarTech, ad campaigns, and 350 leads with the assessment mix.

TRUNCATE action_logs, interactions, knowledge_documents, ads_campaigns, leads, companies
    RESTART IDENTITY CASCADE;

INSERT INTO companies (name, industry, ads_budget, ops_settings)
VALUES (
    'SolarTech Solutions',
    'Renewable Energy',
    8000.00,
    '{"follow_up_sla_hours": 24}'::jsonb
);

INSERT INTO ads_campaigns (company_id, platform, month, spend, impressions, clicks, leads_generated, cost_per_lead)
VALUES
    (1, 'Google Ads', '2026-07', 5000, 32000, 900, 150, 33.33),
    (1, 'Facebook Ads', '2026-07', 3000, 13000, 300, 100, 30.00);

INSERT INTO leads (
    company_id, name, email, phone, status, source, created_at,
    last_contacted_at, notes, appointment_booked, lead_score, estimated_value
)
SELECT
    1,
    'Lead ' || gs.i,
    'lead' || gs.i || '@example.com',
    '+1-555-01' || LPAD(gs.i::text, 3, '0'),
    CASE
        WHEN gs.i <= 180 THEN 'New'
        WHEN gs.i <= 280 THEN 'Contacted'
        WHEN gs.i <= 320 THEN 'Qualified'
        WHEN gs.i <= 340 THEN 'Converted'
        ELSE 'Lost'
    END,
    CASE
        WHEN gs.i <= 150 THEN 'Google Ads'
        WHEN gs.i <= 250 THEN 'Facebook Ads'
        WHEN gs.i <= 310 THEN 'Referrals'
        ELSE 'Website'
    END,
    NOW() - (CASE
        WHEN gs.i <= 150 THEN (gs.i % 30)
        WHEN gs.i <= 250 THEN (gs.i % 45)
        WHEN gs.i <= 310 THEN (gs.i % 60)
        ELSE (gs.i % 90)
    END || ' days')::interval,
    CASE
        WHEN gs.i <= 180 THEN NULL
        ELSE NOW() - ((gs.i % 12) || ' days')::interval
    END,
    CASE
        WHEN gs.i <= 180 THEN 'No follow-up logged.'
        ELSE 'Sales follow-up in progress.'
    END,
    CASE
        WHEN gs.i BETWEEN 301 AND 340 THEN TRUE
        WHEN gs.i BETWEEN 281 AND 298 THEN TRUE
        ELSE FALSE
    END,
    30 + (gs.i % 70),
    8000 + (gs.i % 20) * 500
FROM generate_series(1, 350) AS gs(i);

-- Sample interactions for contacted+ leads (ids 181-350).
INSERT INTO interactions (lead_id, occurred_at, type, outcome, notes)
SELECT
    id,
    COALESCE(last_contacted_at, created_at),
    CASE WHEN id % 3 = 0 THEN 'call' ELSE 'email' END,
    CASE WHEN appointment_booked THEN 'appointment_set' ELSE 'reached' END,
    'Seeded follow-up'
FROM leads
WHERE id > 180;
