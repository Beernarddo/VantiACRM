-- Auditoria (N-28): consultas que rodavam sem índice e ficam lentas com o volume.
-- Todos começam por empresa_id, que é como a política de isolamento filtra.

-- "Já existe cliente com este CNPJ?" roda por linha na importação e em todo cadastro.
CREATE INDEX IF NOT EXISTS ix_organizacoes_documento ON organizacoes (empresa_id, documento) WHERE documento IS NOT NULL;
-- Carteira por responsável, relatório de faturamento por time.
CREATE INDEX IF NOT EXISTS ix_organizacoes_responsavel ON organizacoes (empresa_id, responsavel_id);
-- A lista de clientes ordena por lower(nome); a busca por nome exato (importação) também.
CREATE INDEX IF NOT EXISTS ix_organizacoes_nome_minusculo ON organizacoes (empresa_id, lower(nome));

CREATE INDEX IF NOT EXISTS ix_contatos_responsavel ON contatos (empresa_id, responsavel_id);
-- Achar o contato pelo e-mail (entrada de e-mail e importação).
CREATE INDEX IF NOT EXISTS ix_contatos_email ON contatos (empresa_id, lower(email)) WHERE email IS NOT NULL;
CREATE INDEX IF NOT EXISTS ix_contatos_nome_minusculo ON contatos (empresa_id, lower(nome));

-- Conversão de lead e integração procuram o lead/cliente pelo CNPJ.
CREATE INDEX IF NOT EXISTS ix_leads_cnpj ON leads (empresa_id, cnpj) WHERE cnpj IS NOT NULL;
