package tech.vantia.crm;

import com.fasterxml.jackson.databind.JsonNode;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;

import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;

/** Automações (tarefas sozinhas), modelos de mensagem e o sino de notificações. */
class AutomacoesTest extends ApiTeste {

    @Autowired JdbcTemplate jdbc;

    private int tarefas(Membro m) {
        return jdbc.queryForObject("select count(*) from atividades where responsavel_id = ?", Integer.class, m.id());
    }

    @Test
    void automacoesCriamTarefaUmaVezSo() throws Exception {
        Conta a = novaConta("A");
        Membro v = novoMembro(a.token(), "VENDEDOR");
        assertThat(status(post("/api/automacoes", v.token(), Map.of("tipo", "VENDA_GANHA", "titulo", "x")))).isEqualTo(403);
        post("/api/automacoes", a.token(), Map.of("tipo", "VENDA_GANHA", "titulo", "Implantação: {cliente}", "prazoDias", 2));
        post("/api/automacoes", a.token(), Map.of("tipo", "LEAD_PARADO", "titulo", "Retomar lead {lead}", "dias", 3));
        assertThat(status(post("/api/automacoes", a.token(), Map.of("tipo", "OPORTUNIDADE_PARADA", "titulo", "x")))).as("sem dias").isEqualTo(400);
        assertThat(corpo(get("/api/automacoes", v.token()))).hasSize(2);

        int antes = tarefas(v);
        long cli = id(post("/api/organizacoes", v.token(), Map.of("nome", "Padaria Sol")));
        long op = id(post("/api/oportunidades", v.token(), Map.of("titulo", "Link", "organizacaoId", cli)));
        post("/api/oportunidades/" + op + "/ganhar", v.token(), null);
        assertThat(tarefas(v)).isEqualTo(antes + 1);
        JsonNode ops = corpo(get("/api/oportunidades/" + op, v.token()));
        assertThat(ops.get("atividades").toString()).contains("Implantação: Padaria Sol");
        // Reabrir e ganhar de novo não duplica.
        post("/api/oportunidades/" + op + "/reabrir", v.token(), null);
        post("/api/oportunidades/" + op + "/ganhar", v.token(), null);
        assertThat(tarefas(v)).isEqualTo(antes + 1);

        // Lead parado: só depois de 3 dias sem atualização, e uma vez por situação.
        long lead = id(post("/api/leads", v.token(), Map.of("razaoSocial", "Mercado Lua")));
        assertThat(corpo(post("/api/automacoes/rodar", a.token(), null)).get("criadas").asInt()).isZero();
        jdbc.update("update leads set atualizado_em = ? where id = ?", java.time.LocalDateTime.now().minusDays(5), lead);
        assertThat(corpo(post("/api/automacoes/rodar", a.token(), null)).get("criadas").asInt()).isEqualTo(1);
        assertThat(corpo(post("/api/automacoes/rodar", a.token(), null)).get("criadas").asInt()).isZero();
        assertThat(tarefas(v)).isEqualTo(antes + 2);

        // Outra empresa não enxerga nem roda as regras da A.
        Conta b = novaConta("B");
        assertThat(corpo(get("/api/automacoes", b.token()))).isEmpty();
        assertThat(corpo(post("/api/automacoes/rodar", b.token(), null)).get("criadas").asInt()).isZero();

        // O sino do vendedor mostra o lead novo.
        JsonNode sino = corpo(get("/api/notificacoes", v.token()));
        assertThat(sino.get("leadsNovos").asInt()).isEqualTo(1);
        assertThat(sino.get("itens").toString()).contains("Mercado Lua");
    }

    @Test
    void modelosDeMensagem() throws Exception {
        Conta a = novaConta("A");
        Membro v = novoMembro(a.token(), "VENDEDOR");
        assertThat(status(post("/api/modelos", v.token(), Map.of("canal", "WHATSAPP", "nome", "x", "corpo", "y")))).isEqualTo(403);
        long m = id(post("/api/modelos", a.token(), Map.of("canal", "EMAIL", "nome", "Boas-vindas", "assunto", "Olá {primeiro_nome}", "corpo", "Oi")));
        assertThat(corpo(get("/api/modelos", v.token()))).hasSize(1);
        assertThat(corpo(get("/api/modelos", novaConta("B").token()))).isEmpty();
        assertThat(status(delete("/api/modelos/" + m, a.token()))).isEqualTo(204);
        assertThat(corpo(get("/api/modelos", v.token()))).isEmpty();
    }
}
