package tech.vantia.crm.usuario;

/**
 * ADMIN: dono da conta (usuários, dados da empresa e tudo de vendas).
 * GESTOR: vê e gerencia o trabalho da equipe toda, sem mexer em usuários.
 * VENDEDOR: trabalha a própria carteira.
 */
public enum Papel {
    ADMIN, GESTOR, VENDEDOR
}
