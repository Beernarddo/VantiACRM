-- Lead sem responsável: a fila que a gestão distribui (atribuição em massa ou rodízio).
-- Antes todo lead tinha dono; na importação de outro CRM, os que lá não tinham dono viravam
-- de quem importava.
ALTER TABLE leads ALTER COLUMN responsavel_id DROP NOT NULL;

-- A fila é consultada por empresa, dos mais novos para os mais antigos.
CREATE INDEX ix_leads_sem_responsavel ON leads (empresa_id, criado_em) WHERE responsavel_id IS NULL;
