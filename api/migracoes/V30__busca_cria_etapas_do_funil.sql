-- Busca de OPORTUNIDADES do conector: opção "Criar no funil as etapas que não existirem".
-- Desligada (padrão), a etapa desconhecida continua dando erro na linha, como antes.
ALTER TABLE conexao_buscas ADD COLUMN criar_etapas BOOLEAN NOT NULL DEFAULT FALSE;
