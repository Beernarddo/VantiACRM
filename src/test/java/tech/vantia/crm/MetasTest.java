package tech.vantia.crm;

import com.fasterxml.jackson.databind.JsonNode;
import org.junit.jupiter.api.Test;

import java.time.YearMonth;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;

/** Metas do mês e ranking pelo valor ganho. */
class MetasTest extends ApiTeste {

    @Test
    void rankingPeloPercentualDaMeta() throws Exception {
        Conta a = novaConta("A");
        Membro v1 = novoMembro(a.token(), "VENDEDOR");
        Membro v2 = novoMembro(a.token(), "VENDEDOR");
        String mes = YearMonth.now().toString();

        assertThat(status(put("/api/metas/" + mes, v1.token(), List.of(Map.of("usuarioId", v1.id(), "metaValor", 1000))))).isEqualTo(403);
        put("/api/metas/" + mes, a.token(), List.of(
                Map.of("usuarioId", v1.id(), "metaValor", 1000, "metaQuantidade", 2),
                Map.of("usuarioId", v2.id(), "metaValor", 100)));

        long op1 = id(post("/api/oportunidades", v1.token(), Map.of("titulo", "Um", "valor", 500)));
        long op2 = id(post("/api/oportunidades", v2.token(), Map.of("titulo", "Dois", "valor", 100)));
        post("/api/oportunidades/" + op1 + "/ganhar", v1.token(), null);
        post("/api/oportunidades/" + op2 + "/ganhar", v2.token(), null);

        JsonNode r = corpo(get("/api/metas?mes=" + mes, v1.token()));
        assertThat(r.get("podeEditar").asBoolean()).isFalse();
        assertThat(r.get("linhas")).hasSize(2); // admin fica fora do ranking
        assertThat(r.get("linhas").get(0).get("usuario").get("id").asLong()).isEqualTo(v2.id()); // 100%
        assertThat(r.get("linhas").get(0).get("pctValor").asInt()).isEqualTo(100);
        assertThat(r.get("linhas").get(1).get("pctValor").asInt()).isEqualTo(50);
        assertThat(r.get("linhas").get(1).get("pctQuantidade").asInt()).isEqualTo(50);
        assertThat(r.get("metaTotal").decimalValue()).isEqualByComparingTo("1100");
        assertThat(r.get("ganhoTotal").decimalValue()).isEqualByComparingTo("600");

        // Meta vazia apaga; pessoa de outra empresa é recusada.
        Map<String, Object> vazia = new HashMap<>();
        vazia.put("usuarioId", v2.id());
        vazia.put("metaValor", null);
        put("/api/metas/" + mes, a.token(), List.of(vazia));
        assertThat(corpo(get("/api/metas?mes=" + mes, a.token())).get("metaTotal").decimalValue()).isEqualByComparingTo("1000");
        Conta b = novaConta("B");
        Membro vb = novoMembro(b.token(), "VENDEDOR");
        assertThat(status(put("/api/metas/" + mes, a.token(), List.of(Map.of("usuarioId", vb.id(), "metaValor", 1))))).isEqualTo(400);
        assertThat(status(get("/api/metas?mes=2026-13", a.token()))).isEqualTo(400);
    }
}
