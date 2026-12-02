package tech.vantia.crm;

import com.fasterxml.jackson.databind.JsonNode;
import org.junit.jupiter.api.Test;

import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;

/** Times: o gestor vê só a própria equipe (sem equipe definida, vê todos, como antes). */
class TimesTest extends ApiTeste {

    @Test
    void gestorVeSoOProprioTime() throws Exception {
        Conta a = novaConta("A");
        Membro gestor = novoMembro(a.token(), "GESTOR");
        Membro v1 = novoMembro(a.token(), "VENDEDOR");
        Membro v2 = novoMembro(a.token(), "VENDEDOR");
        Membro fora = novoMembro(a.token(), "VENDEDOR");
        long opV1 = id(post("/api/oportunidades", v1.token(), Map.of("titulo", "Do V1", "valor", 100)));
        long opFora = id(post("/api/oportunidades", fora.token(), Map.of("titulo", "De fora", "valor", 900)));
        post("/api/leads", fora.token(), Map.of("razaoSocial", "Lead de fora"));
        post("/api/leads", v2.token(), Map.of("razaoSocial", "Lead do V2"));

        // Sem time definido: gestor ainda vê tudo.
        assertThat(corpo(get("/api/oportunidades", gestor.token())).get("total").asLong()).isEqualTo(2);

        // Admin monta o time do gestor.
        assertThat(status(put("/api/usuarios/" + v1.id(), a.token(), Map.of("gestorId", gestor.id())))).isEqualTo(200);
        put("/api/usuarios/" + v2.id(), a.token(), Map.of("gestorId", gestor.id()));
        assertThat(status(put("/api/usuarios/" + fora.id(), a.token(), Map.of("gestorId", v1.id())))).as("gestor tem de ser GESTOR").isEqualTo(400);
        // O time vale no próximo login do gestor.
        String tokenGestor = gestorReloga(gestor);

        assertThat(titulos(get("/api/oportunidades", tokenGestor))).containsExactly("Do V1");
        assertThat(status(get("/api/oportunidades/" + opFora, tokenGestor))).isEqualTo(404);
        assertThat(status(get("/api/oportunidades/" + opV1, tokenGestor))).isEqualTo(200);
        assertThat(corpo(get("/api/leads", tokenGestor)).get("total").asLong()).isEqualTo(1);
        assertThat(nomes(get("/api/usuarios/resumo", tokenGestor))).hasSize(3); // ele + V1 + V2
        assertThat(status(post("/api/oportunidades", tokenGestor, Map.of("titulo", "X", "responsavelId", fora.id())))).isEqualTo(400);
        assertThat(status(post("/api/oportunidades", tokenGestor, Map.of("titulo", "Para o V2", "responsavelId", v2.id())))).isEqualTo(201);

        String hoje = LocalDate.now().toString();
        JsonNode rel = corpo(get("/api/relatorios/vendas?de=" + hoje + "&ate=" + hoje, tokenGestor));
        for (JsonNode l : rel.get("vendedores")) assertThat(l.get("vendedor").get("id").asLong()).isNotEqualTo(fora.id());
        assertThat(corpo(get("/api/visao-geral", tokenGestor)).get("oportunidades").get("valorAberto").decimalValue()).isEqualByComparingTo("100");

        // Admin continua vendo tudo; tirar do time volta ao normal.
        assertThat(corpo(get("/api/oportunidades", a.token())).get("total").asLong()).isEqualTo(3);
        put("/api/usuarios/" + v1.id(), a.token(), Map.of("gestorId", 0));
        put("/api/usuarios/" + v2.id(), a.token(), Map.of("gestorId", 0));
        assertThat(corpo(get("/api/oportunidades", gestorReloga(gestor))).get("total").asLong()).isEqualTo(3);
    }

    /** O token não muda; o time é lido do banco a cada requisição. */
    private String gestorReloga(Membro g) {
        return g.token();
    }

    private List<String> titulos(org.springframework.test.web.servlet.ResultActions r) throws Exception {
        List<String> out = new ArrayList<>();
        for (JsonNode n : corpo(r).get("itens")) out.add(n.get("titulo").asText());
        return out;
    }

    private List<String> nomes(org.springframework.test.web.servlet.ResultActions r) throws Exception {
        List<String> out = new ArrayList<>();
        for (JsonNode n : corpo(r)) out.add(n.get("nome").asText());
        return out;
    }
}
