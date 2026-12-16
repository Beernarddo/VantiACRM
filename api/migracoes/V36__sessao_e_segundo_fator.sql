-- Sessões que caem na hora e segundo fator sem reuso (usuários do CRM e operadores do Console).

-- Versão de sessão: vai gravada no token; trocar/redefinir a senha, ligar/desligar a verificação em
-- duas etapas e desativar a pessoa somam 1 aqui, e os tokens antigos deixam de valer.
ALTER TABLE usuarios   ADD COLUMN sessao_versao INTEGER NOT NULL DEFAULT 0;
ALTER TABLE operadores ADD COLUMN sessao_versao INTEGER NOT NULL DEFAULT 0;

-- Último passo (janela de 30 s) do app autenticador já aceito: o mesmo código não vale duas vezes.
ALTER TABLE usuarios   ADD COLUMN totp_ultimo_passo BIGINT;
ALTER TABLE operadores ADD COLUMN totp_ultimo_passo BIGINT;

-- Desafio do segundo passo do login em aberto (SHA-256 do identificador): vale uma vez, e só o último.
ALTER TABLE usuarios   ADD COLUMN desafio_2fa VARCHAR(64);
ALTER TABLE operadores ADD COLUMN desafio VARCHAR(64);
