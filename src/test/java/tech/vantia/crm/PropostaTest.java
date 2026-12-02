package tech.vantia.crm;

import com.fasterxml.jackson.databind.JsonNode;
import org.junit.jupiter.api.Test;

import java.util.HashMap;
import java.util.List;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;

/** Portfólio (produtos) e itens da proposta, com o recálculo dos valores da oportunidade. */
class PropostaTest extends ApiTeste {

    @Test
    void itensDaPropostaRecalculamAOportunidade() throws Exception {
        Conta a = novaConta("A");
        Membro v = novoMembro(a.token(), "VENDEDOR");
        assertThat(status(post("/api/produtos", v.token(), Map.of("nome", "X")))).as("vendedor não cadastra produto").isEqualTo(403);
        long link = id(post("/api/produtos", a.token(), Map.of("nome", "Link 500MB", "precoMensal", 1000, "precoInstalacao", 500)));
        id(post("/api/produtos", a.token(), Map.of("nome", "Telefone IP", "precoMensal", 50)));
        assertThat(corpo(get("/api/produtos", v.token()))).hasSize(2);

        long cli = id(post("/api/organizacoes", v.token(), Map.of("nome", "Hotel Azul", "documento", "11222333000144")));
        long op = id(post("/api/oportunidades", v.token(), Map.of("titulo", "Proposta hotel", "organizacaoId", cli)));

        Map<String, Object> avulso = new HashMap<>(Map.of("descricao", "Ramais extras", "quantidade", 10, "precoMensal", 20, "descontoPct", 50));
        JsonNode itens = corpo(put("/api/oportunidades/" + op + "/itens", v.token(), Map.of("prazoMeses", 24, "itens", List.of(
                Map.of("produtoId", link, "quantidade", 2),          // preço do catálogo: 2 x 1000/mês, 2 x 500 instalação
                avulso))));                                          // 10 x 20 com 50% = 100/mês
        assertThat(itens.get("mensalidade").decimalValue()).isEqualByComparingTo("2100");
        assertThat(itens.get("instalacao").decimalValue()).isEqualByComparingTo("1000");
        assertThat(itens.get("valorTotal").decimalValue()).isEqualByComparingTo("51400"); // 2100 x 24 + 1000

        JsonNode o = corpo(get("/api/oportunidades/" + op, v.token())).get("oportunidade");
        assertThat(o.get("valor").decimalValue()).isEqualByComparingTo("51400");
        assertThat(o.get("mensalidade").decimalValue()).isEqualByComparingTo("2100");
        assertThat(o.get("produto").asText()).isEqualTo("Link 500MB");

        JsonNode p = corpo(get("/api/oportunidades/" + op + "/proposta", v.token()));
        assertThat(p.get("cliente").get("nome").asText()).isEqualTo("Hotel Azul");
        assertThat(p.get("fornecedor").get("nome").asText()).isEqualTo("A");
        assertThat(p.get("itens").get("itens")).hasSize(2);

        // Regras: desconto acima de 100, produto de outra empresa, oportunidade fechada.
        assertThat(status(put("/api/oportunidades/" + op + "/itens", v.token(), Map.of("itens", List.of(
                Map.of("descricao", "x", "quantidade", 1, "descontoPct", 150)))))).isEqualTo(400);
        Conta b = novaConta("B");
        long produtoB = id(post("/api/produtos", b.token(), Map.of("nome", "Da B", "precoMensal", 1)));
        assertThat(status(put("/api/oportunidades/" + op + "/itens", v.token(), Map.of("itens", List.of(
                Map.of("produtoId", produtoB, "quantidade", 1)))))).isEqualTo(400);
        assertThat(status(get("/api/oportunidades/" + op + "/proposta", b.token()))).isEqualTo(404);
        post("/api/oportunidades/" + op + "/ganhar", v.token(), null);
        assertThat(status(put("/api/oportunidades/" + op + "/itens", v.token(), Map.of("itens", List.of())))).isEqualTo(409);
        // Excluir a oportunidade leva os itens junto.
        assertThat(status(delete("/api/oportunidades/" + op, a.token()))).isEqualTo(204);
    }
}
