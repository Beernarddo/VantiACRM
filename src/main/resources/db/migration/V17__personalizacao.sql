-- Personalização por cliente: o segmento escolhido (modelo de partida) e o JSON com módulos
-- desligados, rótulos/visibilidade dos campos da oportunidade e as opções do "Tipo".
-- Vazio = padrão (tudo ligado, rótulos originais).
ALTER TABLE empresas ADD COLUMN segmento VARCHAR(20);
ALTER TABLE empresas ADD COLUMN personalizacao VARCHAR(4000);
