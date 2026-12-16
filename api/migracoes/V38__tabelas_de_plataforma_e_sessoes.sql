-- Auditoria de segurança (07/12/2026), achados R-15 / N-20 e R-27.
--
-- 1) As tabelas SEM empresa_id também ganham política de segurança por linha. Até aqui o papel da API
--    (vantia_app) lia e gravava nelas sem nenhuma trava do banco; agora:
--      - operadores, plataforma_config, console_auditoria: só em modo SISTEMA (vantia.empresa = 0),
--        que é como o Console, o login do Console e as rotinas já rodam;
--      - planos, modulo_precos: qualquer empresa LÊ (a API precisa saber o plano da conta), só o
--        SISTEMA grava;
--      - senha_tokens: SISTEMA, ou o token de um usuário da empresa da transação;
--      - chat_membros: SISTEMA, ou membro de um grupo da empresa da transação (e só entra no grupo
--        quem é usuário da mesma empresa).
--    O dono do banco (migrações, backup) não é afetado: política de linha não vale para o dono.
--
-- 2) O banco avisa no canal "vantia_sessoes" (payload = id da empresa) quando algo que decide a sessão
--    muda: usuário desativado/reativado, papel, time, senha ou versão de sessão; empresa suspensa ou
--    reativada. O tempo real (vantia/tempo_real.py) ouve e confere na hora as conexões daquela
--    empresa: WebSocket de conta suspensa ou de usuário desativado cai em seguida, não em 5 minutos.

DO $$
DECLARE t text;
BEGIN
    FOREACH t IN ARRAY ARRAY['operadores', 'plataforma_config', 'console_auditoria'] LOOP
        IF to_regclass('public.' || t) IS NOT NULL THEN
            EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', t);
            EXECUTE format('DROP POLICY IF EXISTS so_sistema ON %I', t);
            EXECUTE format('CREATE POLICY so_sistema ON %I USING (vantia_empresa() = 0) WITH CHECK (vantia_empresa() = 0)', t);
        END IF;
    END LOOP;

    FOREACH t IN ARRAY ARRAY['planos', 'modulo_precos'] LOOP
        EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', t);
        EXECUTE format('DROP POLICY IF EXISTS todos_leem ON %I', t);
        EXECUTE format('DROP POLICY IF EXISTS so_sistema_grava ON %I', t);
        EXECUTE format('CREATE POLICY todos_leem ON %I FOR SELECT USING (true)', t);
        EXECUTE format('CREATE POLICY so_sistema_grava ON %I USING (vantia_empresa() = 0) WITH CHECK (vantia_empresa() = 0)', t);
    END LOOP;
END $$;

-- As subconsultas abaixo rodam com o papel de quem consulta: para a API, "usuarios" e "chat_grupos"
-- já só mostram as linhas da empresa da transação.
ALTER TABLE senha_tokens ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS do_usuario_da_empresa ON senha_tokens;
CREATE POLICY do_usuario_da_empresa ON senha_tokens
    USING (vantia_empresa() = 0 OR EXISTS (SELECT 1 FROM usuarios u WHERE u.id = senha_tokens.usuario_id))
    WITH CHECK (vantia_empresa() = 0 OR EXISTS (SELECT 1 FROM usuarios u WHERE u.id = senha_tokens.usuario_id));

ALTER TABLE chat_membros ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS do_grupo_da_empresa ON chat_membros;
CREATE POLICY do_grupo_da_empresa ON chat_membros
    USING (vantia_empresa() = 0 OR EXISTS (SELECT 1 FROM chat_grupos g WHERE g.id = chat_membros.grupo_id))
    WITH CHECK (vantia_empresa() = 0 OR (EXISTS (SELECT 1 FROM chat_grupos g WHERE g.id = chat_membros.grupo_id)
                                         AND EXISTS (SELECT 1 FROM usuarios u WHERE u.id = chat_membros.usuario_id)));

-- ---------------------------------------------------------------- aviso de sessão

CREATE OR REPLACE FUNCTION vantia_avisar_sessoes_usuario() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    PERFORM pg_notify('vantia_sessoes', NEW.empresa_id::text);
    RETURN NULL;
END $$;

CREATE OR REPLACE FUNCTION vantia_avisar_sessoes_empresa() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    PERFORM pg_notify('vantia_sessoes', NEW.id::text);
    RETURN NULL;
END $$;

DROP TRIGGER IF EXISTS sessoes_do_usuario ON usuarios;
CREATE TRIGGER sessoes_do_usuario
    AFTER UPDATE OF ativo, papel, gestor_id, senha_hash, trocar_senha, sessao_versao ON usuarios
    FOR EACH ROW
    WHEN (OLD.ativo IS DISTINCT FROM NEW.ativo OR OLD.papel IS DISTINCT FROM NEW.papel
          OR OLD.gestor_id IS DISTINCT FROM NEW.gestor_id OR OLD.senha_hash IS DISTINCT FROM NEW.senha_hash
          OR OLD.trocar_senha IS DISTINCT FROM NEW.trocar_senha OR OLD.sessao_versao IS DISTINCT FROM NEW.sessao_versao)
    EXECUTE FUNCTION vantia_avisar_sessoes_usuario();

DROP TRIGGER IF EXISTS sessoes_da_empresa ON empresas;
CREATE TRIGGER sessoes_da_empresa
    AFTER UPDATE OF ativa ON empresas
    FOR EACH ROW
    WHEN (OLD.ativa IS DISTINCT FROM NEW.ativa)
    EXECUTE FUNCTION vantia_avisar_sessoes_empresa();
