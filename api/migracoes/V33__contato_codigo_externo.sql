-- Pessoas de contato vindas de outro sistema (API de integração e conector): codigo_externo é o id do
-- contato lá, para a importação atualizar em vez de duplicar.
ALTER TABLE contatos ADD COLUMN codigo_externo VARCHAR(80);
-- Único por empresa só quando preenchido (contato cadastrado na tela não tem código externo).
CREATE UNIQUE INDEX uk_contatos_codigo ON contatos (empresa_id, codigo_externo) WHERE codigo_externo IS NOT NULL;
