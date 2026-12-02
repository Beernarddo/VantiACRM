package tech.vantia.crm;

import com.fasterxml.jackson.databind.JsonNode;
import org.junit.jupiter.api.Test;

import java.util.HashMap;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;

/** Campos personalizados: cada empresa cria os próprios campos para os cadastros. */
class CamposTest extends ApiTeste {

    private long campo(String token, String entidade, String nome, String tipo, String opcoes, boolean obrigatorio) throws Exception {
        Map<String, Object> m = new HashMap<>(Map.of("entidade", entidade, "nome", nome, "tipo", tipo, "obrigatorio", obrigatorio));
        if (opcoes != null) m.put("opcoes", opcoes);
        return id(post("/api/campos", token, m));
    }

    @Test
    void clienteComCamposPersonalizados() throws Exception {
        Conta a = novaConta("A");
        Membro v = novoMembro(a.token(), "VENDEDOR");
        long velocidade = campo(a.token(), "CLIENTE", "Velocidade", "LISTA", "100MB\n500MB\n1GB", true);
        long linhas = campo(a.token(), "CLIENTE", "Nº de linhas", "NUMERO", null, false);
        long visita = campo(a.token(), "OPORTUNIDADE", "Data da visita", "DATA", null, false);
        assertThat(status(post("/api/campos", v.token(), Map.of("entidade", "LEAD", "nome", "x", "tipo", "TEXTO")))).isEqualTo(403);
        assertThat(status(post("/api/campos", a.token(), Map.of("entidade", "LEAD", "nome", "Lista vazia", "tipo", "LISTA")))).isEqualTo(400);
        assertThat(corpo(get("/api/campos?entidade=CLIENTE", v.token()))).hasSize(2);

        // Obrigatório e opção inválida
        assertThat(status(post("/api/organizacoes", v.token(), Map.of("nome", "Sem velocidade", "extras", Map.of())))).isEqualTo(400);
        assertThat(status(post("/api/organizacoes", v.token(), Map.of("nome", "X", "extras", Map.of(String.valueOf(velocidade), "10GB"))))).isEqualTo(400);

        long cli = id(post("/api/organizacoes", v.token(), Map.of("nome", "Hotel Azul",
                "extras", Map.of(String.valueOf(velocidade), "500MB", String.valueOf(linhas), "1.200"))));
        JsonNode extras = corpo(get("/api/organizacoes/" + cli, v.token())).get("organizacao").get("extras");
        assertThat(extras.get(String.valueOf(velocidade)).asText()).isEqualTo("500MB");
        assertThat(extras.get(String.valueOf(linhas)).decimalValue()).isEqualByComparingTo("1200");

        // Atualização sem "extras" (ex.: importação) mantém os valores.
        put("/api/organizacoes/" + cli, v.token(), Map.of("nome", "Hotel Azul LTDA"));
        assertThat(corpo(get("/api/organizacoes/" + cli, v.token())).get("organizacao").get("extras").get(String.valueOf(velocidade)).asText()).isEqualTo("500MB");

        long op = id(post("/api/oportunidades", v.token(), Map.of("titulo", "Visita", "extras", Map.of(String.valueOf(visita), "2026-12-20"))));
        assertThat(corpo(get("/api/oportunidades/" + op, v.token())).get("oportunidade").get("extras").get(String.valueOf(visita)).asText()).isEqualTo("2026-12-20");
        assertThat(status(post("/api/oportunidades", v.token(), Map.of("titulo", "Data ruim", "extras", Map.of(String.valueOf(visita), "amanhã"))))).isEqualTo(400);

        // Desativar o campo: some da lista, o valor gravado continua.
        delete("/api/campos/" + linhas, a.token());
        assertThat(corpo(get("/api/campos?entidade=CLIENTE", v.token()))).hasSize(1);
        assertThat(corpo(get("/api/organizacoes/" + cli, v.token())).get("organizacao").get("extras").has(String.valueOf(linhas))).isTrue();
    }

    @Test
    void camposDeOutraEmpresaNaoValem() throws Exception {
        Conta a = novaConta("A");
        Conta b = novaConta("B");
        long campoA = campo(a.token(), "LEAD", "Segredo da A", "TEXTO", null, false);
        assertThat(corpo(get("/api/campos", b.token()))).isEmpty();
        assertThat(status(put("/api/campos/" + campoA, b.token(), Map.of("entidade", "LEAD", "nome", "Hack", "tipo", "TEXTO")))).isEqualTo(404);
        long lead = id(post("/api/leads", b.token(), Map.of("razaoSocial", "Lead B", "extras", Map.of(String.valueOf(campoA), "valor"))));
        assertThat(corpo(get("/api/leads/" + lead, b.token())).get("extras")).isEmpty();
    }
}
