-- FlyHire Connect — local PostgreSQL (Windows, no Docker, no pgvector required)
-- Run in DBeaver against flyhire_db as flyhire_user.

CREATE TABLE IF NOT EXISTS companies (
    id SERIAL PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    industry VARCHAR(100),
    ads_budget DOUBLE PRECISION,
    ops_settings JSONB,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS leads (
    id SERIAL PRIMARY KEY,
    company_id INTEGER REFERENCES companies(id),
    name VARCHAR(255),
    email VARCHAR(255),
    phone VARCHAR(50),
    status VARCHAR(50) DEFAULT 'New',
    source VARCHAR(100),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    last_contacted_at TIMESTAMPTZ,
    notes TEXT,
    appointment_booked BOOLEAN DEFAULT FALSE,
    lead_score INTEGER DEFAULT 50,
    estimated_value DOUBLE PRECISION DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_leads_status ON leads(status);
CREATE INDEX IF NOT EXISTS idx_leads_created_at ON leads(created_at);
CREATE INDEX IF NOT EXISTS idx_leads_company ON leads(company_id);
CREATE INDEX IF NOT EXISTS idx_leads_source ON leads(source);

CREATE TABLE IF NOT EXISTS interactions (
    id SERIAL PRIMARY KEY,
    lead_id INTEGER REFERENCES leads(id),
    occurred_at TIMESTAMPTZ DEFAULT NOW(),
    type VARCHAR(50),
    outcome VARCHAR(100),
    notes TEXT
);

CREATE INDEX IF NOT EXISTS idx_interactions_lead ON interactions(lead_id);

CREATE TABLE IF NOT EXISTS ads_campaigns (
    id SERIAL PRIMARY KEY,
    company_id INTEGER REFERENCES companies(id),
    platform VARCHAR(100),
    month VARCHAR(20),
    spend DOUBLE PRECISION,
    impressions INTEGER,
    clicks INTEGER,
    leads_generated INTEGER,
    cost_per_lead DOUBLE PRECISION
);

CREATE TABLE IF NOT EXISTS knowledge_documents (
    id SERIAL PRIMARY KEY,
    title VARCHAR(255),
    content TEXT,
    embedding JSONB,
    metadata JSONB,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS action_logs (
    id SERIAL PRIMARY KEY,
    company_id INTEGER REFERENCES companies(id),
    action_type VARCHAR(100),
    params JSONB,
    status VARCHAR(50) DEFAULT 'proposed',
    decided_by VARCHAR(100),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    executed_at TIMESTAMPTZ,
    result JSONB
);

CREATE INDEX IF NOT EXISTS idx_action_logs_company ON action_logs(company_id);
