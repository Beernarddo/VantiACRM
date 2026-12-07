-- Nome que a empresa quer ver no topo do sistema, no lugar de "Vantia CRM" (vazio = padrão).
alter table empresas add column marca varchar(40);
