-- A tabela de contas (empresas) também entra no isolamento: cada empresa só lê a própria linha.
-- Só o SISTEMA (login, cadastro, console, rotinas) enxerga e cria as outras.
ALTER TABLE empresas ENABLE ROW LEVEL SECURITY;
CREATE POLICY empresa ON empresas
    USING (vantia_empresa() = 0 OR id = vantia_empresa())
    WITH CHECK (vantia_empresa() = 0 OR id = vantia_empresa());
