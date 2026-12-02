package tech.vantia.crm;

import com.fasterxml.jackson.databind.JsonNode;
import org.junit.jupiter.api.Test;

import java.time.LocalDate;
import java.time.YearMonth;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;

/** Ideias do Salesforce: previsão, aprovação de desconto, rodízio, inspeção, pontuação e matriz/filiais. */
class PrevisaoEAprovacaoTest extends ApiTeste {

    private Map<String, Object> op(String titulo, Object... kv) {
        Map<String, Object> m = new HashMap<>(Map.of("titulo", titulo));
        for (int i = 0; i < kv.length; i += 2) m.put((String) kv[i], kv[i + 1]);
        return m;
    }

    @Test
    void previsaoComCategoriasEAjusteDoGestor() throws Exception {
        Conta a = novaConta("A");
        Membro g = novoMembro(a.token(), "GESTOR");
        Membro v = novoMembro(a.token(), "VENDEDOR");
        String mes = YearMonth.now().toString();
        String dia = LocalDate.now().withDayOfMonth(Math.min(LocalDate.now().getDayOfMonth() + 1, YearMonth.now().lengthOfMonth())).toString();
        long c = id(post("/api/oportunidades", v.token(), op("Compromisso", "valor", 10000, "previsaoFechamento", dia)));
        long m = id(post("/api/oportunidades", v.token(), op("Melhor", "valor", 5000, "previsaoFechamento", dia)));
        id(post("/api/oportunidades", v.token(), op("Pipe", "valor", 2000, "previsaoFechamento", dia)));
        long fora = id(post("/api/oportunidades", v.token(), op("Fora", "valor", 9999, "previsaoFechamento", dia)));
        long ganha = id(post("/api/oportunidades", v.token(), op("Ganha", "valor", 3000)));
        id(post("/api/oportunidades", v.token(), op("Sem data", "valor", 1)));
        post("/api/oportunidades/" + ganha + "/ganhar", v.token(), null);

        assertThat(status(put("/api/oportunidades/" + c + "/categoria", v.token(), Map.of("categoria", "XYZ")))).isEqualTo(400);
        put("/api/oportunidades/" + c + "/categoria", v.token(), Map.of("categoria", "COMPROMISSO"));
        put("/api/oportunidades/" + m + "/categoria", v.token(), Map.of("categoria", "MELHOR_CASO"));
        put("/api/oportunidades/" + fora + "/categoria", v.token(), Map.of("categoria", "OMITIDA"));
        put("/api/metas/" + mes, a.token(), List.of(Map.of("usuarioId", v.id(), "metaValor", 20000)));

        JsonNode p = corpo(get("/api/previsao?mes=" + mes, v.token()));
        assertThat(p.get("podeAjustar").asBoolean()).isFalse();
        JsonNode l = p.get("vendedores").get(0);
        assertThat(l.get("ganho").decimalValue()).isEqualByComparingTo("3000");
        assertThat(l.get("compromisso").decimalValue()).isEqualByComparingTo("10000");
        assertThat(l.get("melhorCaso").decimalValue()).isEqualByComparingTo("5000");
        assertThat(l.get("pipeline").decimalValue()).isEqualByComparingTo("2000");
        assertThat(l.get("previsaoFinal").decimalValue()).isEqualByComparingTo("13000");
        assertThat(l.get("pctMeta").asInt()).isEqualTo(65);
        assertThat(p.get("semPrevisao").asInt()).isEqualTo(1);

        // Vendedor não ajusta; gestor com equipe só ajusta a equipe; admin ajusta.
        assertThat(status(put("/api/previsao/" + mes + "/ajustes/" + v.id(), v.token(), Map.of("valor", 1)))).isEqualTo(403);
        Membro outro = novoMembro(a.token(), "VENDEDOR");
        jdbc.update("update usuarios set gestor_id = ? where id = ?", g.id(), outro.id());
        assertThat(status(put("/api/previsao/" + mes + "/ajustes/" + v.id(), g.token(), Map.of("valor", 1)))).isEqualTo(404);
        put("/api/previsao/" + mes + "/ajustes/" + v.id(), a.token(), Map.of("valor", 11000, "observacao", "Cliente pediu mais prazo"));
        JsonNode adm = corpo(get("/api/previsao?mes=" + mes, a.token()));
        JsonNode lv = null;
        for (JsonNode x : adm.get("vendedores")) if (x.get("vendedor").get("id").asLong() == v.id()) lv = x;
        assertThat(lv.get("previsao").decimalValue()).isEqualByComparingTo("13000");
        assertThat(lv.get("previsaoFinal").decimalValue()).isEqualByComparingTo("11000");
        assertThat(lv.get("observacaoAjuste").asText()).isEqualTo("Cliente pediu mais prazo");
        put("/api/previsao/" + mes + "/ajustes/" + v.id(), a.token(), new HashMap<>(Map.of()));
        assertThat(corpo(get("/api/previsao?mes=" + mes + "&responsavelId=" + v.id(), a.token())).get("total").get("previsaoFinal").decimalValue())
                .isEqualByComparingTo("13000");
    }

    @Test
    void aprovacaoDeDesconto() throws Exception {
        Conta a = novaConta("A");
        Membro g = novoMembro(a.token(), "GESTOR");
        Membro v = novoMembro(a.token(), "VENDEDOR");
        assertThat(status(put("/api/empresa/descontos", g.token(), Map.of("vendedor", 10)))).isEqualTo(403);
        assertThat(status(put("/api/empresa/descontos", a.token(), Map.of("vendedor", 120)))).isEqualTo(400);
        put("/api/empresa/descontos", a.token(), Map.of("vendedor", 10, "gestor", 20));

        long op = id(post("/api/oportunidades", v.token(), op("Link")));
        Map<String, Object> item = Map.of("descricao", "Link 1GB", "quantidade", 1, "precoMensal", 1000, "descontoPct", 25);
        put("/api/oportunidades/" + op + "/itens", v.token(), Map.of("prazoMeses", 12, "itens", List.of(item)));
        JsonNode d = corpo(get("/api/oportunidades/" + op, v.token())).get("oportunidade");
        assertThat(d.get("aprovacao").asText()).isEqualTo("PENDENTE");
        assertThat(status(get("/api/oportunidades/" + op + "/proposta", v.token()))).isEqualTo(409);
        assertThat(corpo(get("/api/aprovacoes", a.token()))).hasSize(1);
        assertThat(corpo(get("/api/notificacoes", a.token())).get("aprovacoes").asInt()).isEqualTo(1);

        // Vendedor não decide; recusa exige motivo; gestor não aprova acima de 20%.
        assertThat(status(post("/api/oportunidades/" + op + "/aprovacao", v.token(), Map.of("aprovar", true)))).isEqualTo(403);
        assertThat(status(post("/api/oportunidades/" + op + "/aprovacao", a.token(), Map.of("aprovar", false)))).isEqualTo(400);
        jdbcSetGestor(a, g, v);
        assertThat(status(post("/api/oportunidades/" + op + "/aprovacao", g.token(), Map.of("aprovar", true)))).isEqualTo(403);
        post("/api/oportunidades/" + op + "/aprovacao", a.token(), Map.of("aprovar", false, "observacao", "Máximo 15%"));
        assertThat(corpo(get("/api/notificacoes", v.token())).get("itens").toString()).contains("Desconto recusado: Máximo 15%");

        // Volta para 15%: pede de novo; gestor (até 20%) aprova; PDF sai; baixar o desconto mantém aprovado.
        Map<String, Object> item15 = Map.of("descricao", "Link 1GB", "quantidade", 1, "precoMensal", 1000, "descontoPct", 15);
        put("/api/oportunidades/" + op + "/itens", v.token(), Map.of("prazoMeses", 12, "itens", List.of(item15)));
        assertThat(corpo(get("/api/oportunidades/" + op, v.token())).get("oportunidade").get("aprovacao").asText()).isEqualTo("PENDENTE");
        assertThat(status(post("/api/oportunidades/" + op + "/aprovacao", g.token(), Map.of("aprovar", true, "observacao", "ok")))).isEqualTo(200);
        assertThat(status(get("/api/oportunidades/" + op + "/proposta", v.token()))).isEqualTo(200);
        Map<String, Object> item12 = Map.of("descricao", "Link 1GB", "quantidade", 1, "precoMensal", 1000, "descontoPct", 12);
        put("/api/oportunidades/" + op + "/itens", v.token(), Map.of("prazoMeses", 12, "itens", List.of(item12)));
        assertThat(corpo(get("/api/oportunidades/" + op, v.token())).get("oportunidade").get("aprovacao").asText()).isEqualTo("APROVADA");
        // Dentro do limite do vendedor: nada a aprovar.
        long op2 = id(post("/api/oportunidades", v.token(), op("Outra")));
        put("/api/oportunidades/" + op2 + "/itens", v.token(), Map.of("prazoMeses", 12, "itens", List.of(
                Map.of("descricao", "X", "quantidade", 1, "precoMensal", 100, "descontoPct", 10))));
        assertThat(corpo(get("/api/oportunidades/" + op2, v.token())).get("oportunidade").get("aprovacao").isNull()).isTrue();
    }

    @org.springframework.beans.factory.annotation.Autowired org.springframework.jdbc.core.JdbcTemplate jdbc;

    /** Coloca o vendedor na equipe do gestor (o gestor só aprova/vê a própria equipe). */
    private void jdbcSetGestor(Conta a, Membro g, Membro v) {
        jdbc.update("update usuarios set gestor_id = ? where id = ?", g.id(), v.id());
    }

    @Test
    void rodizioDeLeads() throws Exception {
        Conta a = novaConta("A");
        Membro v1 = novoMembro(a.token(), "VENDEDOR");
        Membro v2 = novoMembro(a.token(), "VENDEDOR");
        Membro v3 = novoMembro(a.token(), "VENDEDOR");
        assertThat(status(put("/api/distribuicao", v1.token(), List.of()))).isEqualTo(403);
        assertThat(status(put("/api/distribuicao", a.token(), List.of(Map.of("usuarios", List.of()))))).isEqualTo(400);
        put("/api/distribuicao", a.token(), List.of(
                Map.of("campo", "ORIGEM", "valor", "Site", "usuarios", List.of(v3.id())),
                Map.of("usuarios", List.of(v1.id(), v2.id()))));

        List<Long> donos = new java.util.ArrayList<>();
        for (int i = 0; i < 4; i++) donos.add(corpo(post("/api/leads", a.token(), Map.of("razaoSocial", "Lead " + i))).get("responsavel").get("id").asLong());
        assertThat(donos).containsExactly(v1.id(), v2.id(), v1.id(), v2.id());
        assertThat(corpo(post("/api/leads", a.token(), Map.of("razaoSocial", "Do site", "origem", "Site institucional"))).get("responsavel").get("id").asLong())
                .isEqualTo(v3.id());
        // Escolha explícita e lead do vendedor não entram no rodízio.
        assertThat(corpo(post("/api/leads", a.token(), Map.of("razaoSocial", "Escolhido", "responsavelId", v3.id()))).get("responsavel").get("id").asLong()).isEqualTo(v3.id());
        assertThat(corpo(post("/api/leads", v3.token(), Map.of("razaoSocial", "Meu"))).get("responsavel").get("id").asLong()).isEqualTo(v3.id());
        assertThat(corpo(post("/api/leads", a.token(), Map.of("razaoSocial", "Próximo"))).get("responsavel").get("id").asLong()).isEqualTo(v1.id());
    }

    @Test
    void inspecaoDoPipeline() throws Exception {
        Conta a = novaConta("A");
        Membro v = novoMembro(a.token(), "VENDEDOR");
        JsonNode etapas = corpo(get("/api/funil/etapas", a.token()));
        long op = id(post("/api/oportunidades", v.token(), op("Link", "valor", 1000, "previsaoFechamento", LocalDate.now().plusDays(5).toString())));
        post("/api/oportunidades/" + op + "/etapa", v.token(), Map.of("etapaId", etapas.get(2).get("id").asLong()));
        post("/api/oportunidades/" + op + "/etapa", v.token(), Map.of("etapaId", etapas.get(1).get("id").asLong()));
        put("/api/oportunidades/" + op, v.token(), op("Link", "valor", 1500, "etapaId", etapas.get(1).get("id").asLong(),
                "previsaoFechamento", LocalDate.now().plusDays(20).toString()));
        post("/api/oportunidades/" + op + "/ganhar", v.token(), null);
        JsonNode i = corpo(get("/api/relatorios/inspecao", v.token()));
        String tipos = i.get("eventos").toString();
        assertThat(tipos).contains("CRIADA", "AVANCOU", "VOLTOU", "VALOR_SUBIU", "ESCORREGOU", "GANHA");
        assertThat(i.get("resumo").get("VALOR_SUBIU").get("valor").decimalValue()).isEqualByComparingTo("500");
        // Outro vendedor não vê; outra empresa não vê.
        assertThat(corpo(get("/api/relatorios/inspecao", novoMembro(a.token(), "VENDEDOR").token())).get("eventos")).isEmpty();
        assertThat(corpo(get("/api/relatorios/inspecao", novaConta("B").token())).get("eventos")).isEmpty();
    }

    @Test
    void pontuacaoDeLeads() throws Exception {
        Conta a = novaConta("A");
        Membro v = novoMembro(a.token(), "VENDEDOR");
        assertThat(corpo(post("/api/leads", v.token(), Map.of("razaoSocial", "Sem regra"))).get("pontuacao").isNull()).isTrue();
        assertThat(status(put("/api/leads/pontuacao", v.token(), List.of()))).isEqualTo(403);
        assertThat(status(put("/api/leads/pontuacao", a.token(), List.of(Map.of("campo", "ORIGEM", "operador", "IGUAL", "pontos", 10))))).isEqualTo(400);
        put("/api/leads/pontuacao", a.token(), List.of(
                Map.of("campo", "ORIGEM", "operador", "CONTEM", "valor", "indica", "pontos", 50),
                Map.of("campo", "EMAIL", "operador", "PREENCHIDO", "pontos", 20),
                Map.of("campo", "INTERESSE", "operador", "CONTEM", "valor", "estudante", "pontos", -40)));
        assertThat(corpo(get("/api/leads/pontuacao", v.token())).get("regras")).hasSize(3);
        post("/api/leads", v.token(), Map.of("razaoSocial", "Frio", "interesse", "Plano estudante"));
        post("/api/leads", v.token(), Map.of("razaoSocial", "Quente", "origem", "Indicação", "email", "x@quente.com"));
        post("/api/leads", v.token(), Map.of("razaoSocial", "Morno", "email", "y@morno.com"));
        JsonNode l = corpo(get("/api/leads?ordem=nota", v.token())).get("itens");
        assertThat(l.get(0).get("razaoSocial").asText()).isEqualTo("Quente");
        assertThat(l.get(0).get("pontuacao").asInt()).isEqualTo(70);
        assertThat(l.get(1).get("razaoSocial").asText()).isEqualTo("Morno");
        // Nota mínima é 0.
        JsonNode frio = null;
        for (JsonNode x : l) if (x.get("razaoSocial").asText().equals("Frio")) frio = x;
        assertThat(frio.get("pontuacao").asInt()).isZero();
    }

    @Test
    void matrizEFiliais() throws Exception {
        Conta a = novaConta("A");
        long matriz = id(post("/api/organizacoes", a.token(), Map.of("nome", "Rede Sol Matriz")));
        long f1 = id(post("/api/organizacoes", a.token(), Map.of("nome", "Rede Sol Campinas")));
        long f2 = id(post("/api/organizacoes", a.token(), Map.of("nome", "Rede Sol Santos")));
        put("/api/organizacoes/" + f1 + "/matriz", a.token(), Map.of("matrizId", matriz));
        put("/api/organizacoes/" + f2 + "/matriz", a.token(), Map.of("matrizId", matriz));
        assertThat(status(put("/api/organizacoes/" + matriz + "/matriz", a.token(), Map.of("matrizId", f1)))).as("ciclo").isEqualTo(400);
        assertThat(status(put("/api/organizacoes/" + matriz + "/matriz", a.token(), Map.of("matrizId", matriz)))).isEqualTo(400);
        long op = id(post("/api/oportunidades", a.token(), op("Link Campinas", "valor", 4000, "organizacaoId", f1)));
        post("/api/oportunidades/" + op + "/ganhar", a.token(), null);
        post("/api/oportunidades", a.token(), op("Link Santos", "valor", 2500, "organizacaoId", f2));

        JsonNode d = corpo(get("/api/organizacoes/" + matriz, a.token()));
        assertThat(d.get("filiais")).hasSize(2);
        assertThat(d.get("grupo").get("empresas").asInt()).isEqualTo(3);
        assertThat(d.get("grupo").get("valorGanho").decimalValue()).isEqualByComparingTo("4000");
        assertThat(d.get("grupo").get("valorAberto").decimalValue()).isEqualByComparingTo("2500");
        assertThat(corpo(get("/api/organizacoes/" + f1, a.token())).get("matriz").get("nome").asText()).isEqualTo("Rede Sol Matriz");
        java.util.Map<String, Object> semMatriz = new HashMap<>();
        semMatriz.put("matrizId", null);
        put("/api/organizacoes/" + f2 + "/matriz", a.token(), semMatriz);
        assertThat(corpo(get("/api/organizacoes/" + matriz, a.token())).get("filiais")).hasSize(1);
    }
}
