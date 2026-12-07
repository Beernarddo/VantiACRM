-- Times: cada vendedor pode ter um gestor. O gestor vê o próprio trabalho e o da equipe dele.
-- Gestor sem ninguém na equipe continua vendo a empresa toda (compatível com o que já existia).
ALTER TABLE usuarios ADD COLUMN gestor_id BIGINT REFERENCES usuarios (id);
CREATE INDEX ix_usuarios_gestor ON usuarios (gestor_id);
