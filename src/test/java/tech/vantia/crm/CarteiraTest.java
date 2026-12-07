package tech.vantia.crm;

import com.fasterxml.jackson.databind.JsonNode;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;
import tech.vantia.crm.comum.EmailService;
import tech.vantia.crm.console.ContaService;

import java.sql.Date;
import java.sql.Timestamp;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.*;

import static org.assertj.core.api.Assertions.assertThat;

/** Console Vantia: preços e receita, teste grátis (aviso, fim, reabrir, converter), saúde/implantação e histórico. */
class CarteiraTest extends ApiTeste {

    @Autowired JdbcTemplate jdbc;
    @Autowired ContaService contas;
    @Autowired EmailService emails;

    private long novoPlano(String op, String preco, List<String> mods) throws Exception {
        Map<String, Object> b = new HashMap<>();
        b.put("nome", "Plano " + UUID.randomUUID().toString().substring(0, 8));
        b.put("modulos", mods);
        b.put("maxUsuarios", 5);
        b.put("precoMensal", preco == null ? null : new java.math.BigDecimal(preco));
        return corpo(post("/api/console/planos", op, b)).get("id").asLong();
    }

    private record Criada(long id, String email, String senha) { }

    private Criada criar(String op, long plano, int testeDias) throws Exception {
        String email = "cli-" + UUID.randomUUID() + "@carteira.com";
        JsonNode c = corpo(post("/api/console/contas", op, Map.of("empresa", "Empresa " + email.substring(4, 10), "segmento", "SERVICOS",
                "planoId", plano, "nome", "Dona Cliente", "email", email, "testeDias", testeDias)));
        return new Criada(c.get("empresaId").asLong(), email, c.get("senhaProvisoria").asText());
    }

    private JsonNode conta(String op, long id) throws Exception {
        return corpo(get("/api/console/contas/" + id, op));
    }

    private String historico(String op, long id) throws Exception {
        return corpo(get("/api/console/contas/" + id + "/historico", op)).toString();
    }

    @Test
    void precosEReceitaMensal() throws Exception {
        String op = console();
        long plano = novoPlano(op, "200", List.of("propostas"));
        assertThat(status(put("/api/console/modulos/leads/preco", op, Map.of("precoMensal", 90)))).isEqualTo(200);
        assertThat(corpo(get("/api/console/modulos", op)).toString()).contains("\"chave\":\"leads\"").contains("90");
        Criada c = criar(op, plano, 0);

        JsonNode antes = conta(op, c.id());
        assertThat(antes.get("testeAte").isNull()).isTrue();
        assertThat(antes.get("pagoDesde").asText()).isEqualTo(LocalDate.now().toString());
        assertThat(antes.get("valorMensal").decimalValue()).isEqualByComparingTo("200");

        Map<String, Object> ed = new HashMap<>();
        ed.put("planoId", plano);
        ed.put("extras", List.of("leads"));
        ed.put("maxUsuarios", null);
        ed.put("observacao", "pagamento dia 10");
        ed.put("valorCombinado", null);
        put("/api/console/contas/" + c.id(), op, ed);
        JsonNode d = conta(op, c.id());
        assertThat(d.get("valorTabela").decimalValue()).isEqualByComparingTo("290");
        assertThat(d.get("valorMensal").decimalValue()).isEqualByComparingTo("290");

        ed.put("valorCombinado", 250);
        put("/api/console/contas/" + c.id(), op, ed);
        d = conta(op, c.id());
        assertThat(d.get("valorMensal").decimalValue()).isEqualByComparingTo("250");
        assertThat(d.get("valorCombinado").decimalValue()).isEqualByComparingTo("250");

        JsonNode painel = corpo(get("/api/console/painel", op));
        assertThat(painel.get("receitaMensal").decimalValue()).isGreaterThanOrEqualTo(new java.math.BigDecimal("250"));
        assertThat(painel.get("porPlano").toString()).contains("receita");

        String h = historico(op, c.id()).toLowerCase();
        assertThat(h).contains("conta criada").contains("já como cliente pagante")
                .contains("extras + leads").contains("valor combinado tabela").contains("anotação interna");
        // Preço inválido é recusado.
        assertThat(status(put("/api/console/modulos/leads/preco", op, Map.of("precoMensal", -5)))).isEqualTo(400);
    }

    @Test
    void testeGratisDoInicioAoFim() throws Exception {
        String op = console();
        long plano = novoPlano(op, "150", List.of("propostas"));
        Criada c = criar(op, plano, 14);
        assertThat(conta(op, c.id()).get("testeAte").asText()).isEqualTo(LocalDate.now().plusDays(14).toString());
        String lista = corpo(get("/api/console/contas?situacao=teste", op)).get("lista").toString();
        assertThat(lista).contains("\"id\":" + c.id() + ",");

        String t = entrar(c.email(), c.senha());
        put("/api/eu/senha", t, Map.of("atual", c.senha(), "nova", "senhaNova123"));
        assertThat(corpo(get("/api/eu", t)).get("empresa").get("testeAte").asText()).isEqualTo(LocalDate.now().plusDays(14).toString());

        // 3 dias antes: e-mail para o administrador (uma vez só).
        jdbc.update("update empresas set teste_ate = ? where id = ?", Date.valueOf(LocalDate.now().plusDays(2)), c.id());
        int antes = emails.simulados().size();
        contas.verificarTestes();
        contas.verificarTestes();
        long avisos = emails.simulados().stream().skip(antes)
                .filter(s -> s.email().para().equals(c.email()) && s.email().assunto().contains("teste grátis termina")).count();
        assertThat(avisos).isEqualTo(1);

        // Passou da data: conta suspensa e o cliente vê o motivo.
        jdbc.update("update empresas set teste_ate = ? where id = ?", Date.valueOf(LocalDate.now().minusDays(1)), c.id());
        contas.verificarTestes();
        JsonNode parada = conta(op, c.id());
        assertThat(parada.get("ativa").asBoolean()).isFalse();
        assertThat(parada.get("bloqueioMotivo").asText()).isEqualTo(ContaService.MOTIVO_TESTE);
        var negado = get("/api/eu", t);
        assertThat(status(negado)).isEqualTo(401);
        assertThat(corpo(negado).get("erro").asText()).contains("teste grátis terminou");

        // Reabrir: volta a funcionar com a nova data.
        assertThat(status(put("/api/console/contas/" + c.id() + "/teste", op, Map.of("dias", 7)))).isEqualTo(200);
        JsonNode reaberta = conta(op, c.id());
        assertThat(reaberta.get("ativa").asBoolean()).isTrue();
        assertThat(reaberta.get("testeAte").asText()).isEqualTo(LocalDate.now().plusDays(7).toString());
        assertThat(status(get("/api/eu", t))).isEqualTo(200);

        // Fechou: vira pagante com valor combinado.
        assertThat(status(post("/api/console/contas/" + c.id() + "/converter", op, Map.of("valorCombinado", 120)))).isEqualTo(200);
        JsonNode paga = conta(op, c.id());
        assertThat(paga.get("testeAte").isNull()).isTrue();
        assertThat(paga.get("valorMensal").decimalValue()).isEqualByComparingTo("120");
        assertThat(corpo(get("/api/eu", t)).get("empresa").get("testeAte").isNull()).isTrue();
        assertThat(status(post("/api/console/contas/" + c.id() + "/converter", op, Map.of()))).isEqualTo(400);
        assertThat(status(put("/api/console/contas/" + c.id() + "/teste", op, Map.of("dias", 7)))).isEqualTo(400);

        assertThat(historico(op, c.id())).contains("em teste grátis até").contains("Aviso de fim do teste")
                .contains("Teste grátis acabou").contains("Teste reaberto").contains("Virou cliente pagante").contains("R$ 120,00");
        JsonNode painel = corpo(get("/api/console/painel", op));
        assertThat(painel.get("convertidas30dias").asLong()).isGreaterThanOrEqualTo(1);
        assertThat(painel.get("testesEncerrados30dias").asLong()).isGreaterThanOrEqualTo(1);
    }

    @Test
    void cadastroPeloSiteComecaEmTeste() throws Exception {
        Conta c = novaConta("Loja Nova");
        assertThat(corpo(get("/api/eu", c.token())).get("empresa").get("testeAte").asText())
                .isEqualTo(LocalDate.now().plusDays(14).toString());
    }

    @Test
    void saudeEImplantacao() throws Exception {
        String op = console();
        long plano = novoPlano(op, "100", List.of("propostas"));
        Criada c = criar(op, plano, 0);
        JsonNode s = conta(op, c.id()).get("saude");
        assertThat(s.get("passosFeitos").asInt()).isZero();
        assertThat(s.get("usuariosAtivos7").asInt()).isZero();

        String t = entrar(c.email(), c.senha());
        put("/api/eu/senha", t, Map.of("atual", c.senha(), "nova", "senhaNova123"));
        post("/api/organizacoes", t, Map.of("nome", "Primeiro Cliente"));
        novoMembro(t, "VENDEDOR");
        s = conta(op, c.id()).get("saude");
        assertThat(s.get("usuariosAtivos7").asInt()).isEqualTo(2);
        String passos = s.get("passos").toString();
        assertThat(passos).contains("{\"chave\":\"clientes\",\"nome\":\"Clientes cadastrados\",\"feito\":true}")
                .contains("{\"chave\":\"equipe\",\"nome\":\"Equipe convidada\",\"feito\":true}")
                .contains("{\"chave\":\"oportunidade\",\"nome\":\"Primeira oportunidade lançada\",\"feito\":false}");
        assertThat(s.get("nivel").asText()).isEqualTo("BOA");

        // Conta antiga, parada há 15 dias e com implantação pela metade: risco.
        jdbc.update("update empresas set criado_em = ? where id = ?", Timestamp.valueOf(LocalDateTime.now().minusDays(30)), c.id());
        jdbc.update("update usuarios set ultimo_acesso = ? where empresa_id = ?", Timestamp.valueOf(LocalDateTime.now().minusDays(15)), c.id());
        s = conta(op, c.id()).get("saude");
        assertThat(s.get("nivel").asText()).isEqualTo("RISCO");
        assertThat(s.get("motivos").toString()).contains("Ninguém entra há 15 dias").contains("Implantação parada");
        assertThat(corpo(get("/api/console/contas?situacao=risco", op)).get("lista").toString()).contains("\"id\":" + c.id() + ",");
        assertThat(corpo(get("/api/console/painel", op)).get("emRisco").toString()).contains("\"id\":" + c.id() + ",");
    }
}
