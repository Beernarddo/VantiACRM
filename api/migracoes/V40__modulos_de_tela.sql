-- Relacionamento, Agenda, Relatórios e Chat da equipe passam a ser módulos do plano (antes eram base de
-- todo plano, e trocar de plano quase não mudava o menu). Quem já tem um plano com Leads continua vendo
-- tudo; o Essencial fica só com CRM, visão geral, pipeline, equipe e portfólio. Ajuste fino: Console > Planos.
UPDATE planos SET modulos = modulos || ',relacionamento,agenda,relatorios,chat'
 WHERE modulos LIKE '%leads%' AND modulos NOT LIKE '%relacionamento%';
UPDATE planos SET descricao = 'CRM, visão geral, pipeline e portfólio. Até 3 usuários.'
 WHERE nome = 'Essencial' AND descricao = 'CRM, funil, agenda, relacionamento e chat da equipe. Até 3 usuários.';
UPDATE planos SET descricao = 'Essencial + leads, WhatsApp, relacionamento, agenda, relatórios, chat, automações e metas. Até 10 usuários.'
 WHERE nome = 'Profissional' AND descricao = 'Essencial + leads, WhatsApp, automações e metas. Até 10 usuários.';
