-- Console Vantia: preço dos planos e dos módulos extras (receita mensal), teste grátis por conta.
ALTER TABLE planos ADD COLUMN preco_mensal NUMERIC(12, 2);

-- Preço de cada módulo quando vendido avulso (extra), por chave do módulo.
CREATE TABLE modulo_precos (
    modulo        VARCHAR(40)    NOT NULL PRIMARY KEY,
    preco_mensal  NUMERIC(12, 2) NOT NULL
);

-- teste_ate: conta em teste grátis até essa data (vazio = cliente pagante).
-- valor_combinado: mensalidade negociada (vazio = preço de tabela: plano + extras).
-- pago_desde: quando virou cliente pagante.
ALTER TABLE empresas ADD COLUMN teste_ate DATE;
ALTER TABLE empresas ADD COLUMN teste_avisado_em TIMESTAMP;
ALTER TABLE empresas ADD COLUMN valor_combinado NUMERIC(12, 2);
ALTER TABLE empresas ADD COLUMN pago_desde DATE;

-- Quem já existe é cliente (nada de teste retroativo).
UPDATE empresas SET pago_desde = CAST(criado_em AS DATE);
