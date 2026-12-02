package tech.vantia.crm;

import com.fasterxml.jackson.databind.JsonNode;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;

import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;

/** Ideias do RD: playbook e campos obrigatórios por etapa, esfriando, motivos de perda, automações novas e prioridades. */
class PlaybookEPrioridadesTest extends ApiTeste {

    @Autowired JdbcTemplate jdbc;

    private long etapa(String token, int i) throws Exception {
        return corpo(get("/api/funil/etapas", token)).get(i).get("id").asLong();
    }

    @Test
    void camposObrigatoriosPlaybookEEsfriando() throws Exception {
        Conta a = novaConta("A");
        Membro v = novoMembro(a.token(), "VENDEDOR");
        long prospeccao = etapa(a.token(), 0), qualificacao = etapa(a.token(), 1), proposta = etapa(a.token(), 2);

        // Vendedor não configura; chave desconhecida é recusada.
        assertThat(status(put("/api/funil/etapas/" + proposta + "/regras", v.token(), Map.of("playbook", "x")))).isEqualTo(403);
        assertThat(status(put("/api/funil/etapas/" + proposta + "/regras", a.token(), Map.of("camposObrigatorios", List.of("xyz"))))).isEqualTo(400);
        JsonNode e = corpo(put("/api/funil/etapas/" + proposta + "/regras", a.token(),
                Map.of("playbook", "Objetivo: apresentar a proposta.", "camposObrigatorios", List.of("valor", "organizacao"), "diasEsfriar", 5)));
        assertThat(e.get("camposObrigatorios").toString()).contains("valor", "organizacao");
        assertThat(corpo(get("/api/funil/etapas", v.token())).get(2).get("playbook").asText()).isEqualTo("Objetivo: apresentar a proposta.");

        long op = id(post("/api/oportunidades", v.token(), Map.of("titulo", "Link 1GB", "etapaId", prospeccao)));
        // Pular para Proposta sem valor e empresa: 422 com o que falta. Qualificação não exige nada.
        var r = post("/api/oportunidades/" + op + "/etapa", v.token(), Map.of("etapaId", proposta));
        assertThat(status(r)).isEqualTo(422);
        assertThat(corpo(r).get("erro").asText()).contains("Valor", "Empresa");
        assertThat(status(post("/api/oportunidades/" + op + "/etapa", v.token(), Map.of("etapaId", qualificacao)))).isEqualTo(200);

        // Preencher e mover na mesma edição passa.
        long org = id(post("/api/organizacoes", v.token(), Map.of("nome", "Hotel Azul")));
        Map<String, Object> edit = new HashMap<>(Map.of("titulo", "Link 1GB", "etapaId", proposta, "valor", 5000, "organizacaoId", org));
        assertThat(status(put("/api/oportunidades/" + op, v.token(), edit))).isEqualTo(200);
        JsonNode d = corpo(get("/api/oportunidades/" + op, v.token())).get("oportunidade");
        assertThat(d.get("etapa").get("id").asLong()).isEqualTo(proposta);
        assertThat(d.get("esfriando").asBoolean()).isFalse();
        // Voltar de etapa não cobra nada.
        assertThat(status(post("/api/oportunidades/" + op + "/etapa", v.token(), Map.of("etapaId", prospeccao)))).isEqualTo(200);
        post("/api/oportunidades/" + op + "/etapa", v.token(), Map.of("etapaId", proposta));

        // 6 dias sem atividade numa etapa que esfria em 5: aparece no quadro como esfriando.
        jdbc.update("update oportunidades set atualizado_em = ? where id = ?", LocalDateTime.now().minusDays(6), op);
        JsonNode quadro = corpo(get("/api/oportunidades/quadro", v.token()));
        JsonNode card = quadro.get(2).get("oportunidades").get(0);
        assertThat(card.get("esfriando").asBoolean()).isTrue();
        assertThat(card.get("diasSemAtividade").asInt()).isEqualTo(6);
        // Uma atividade concluída hoje "esquenta" de novo.
        post("/api/atividades", v.token(), Map.of("tipo", "NOTA", "titulo", "Liguei", "oportunidadeId", op, "concluida", true));
        jdbc.update("update atividades set concluida = true, concluida_em = ? where oportunidade_id = ?", LocalDateTime.now(), op);
        jdbc.update("update oportunidades set atualizado_em = ? where id = ?", LocalDateTime.now().minusDays(6), op);
        assertThat(corpo(get("/api/oportunidades/quadro", v.token())).get(2).get("oportunidades").get(0).get("esfriando").asBoolean()).isFalse();
    }

    @Test
    void motivosDePerdaDaLista() throws Exception {
        Conta a = novaConta("A");
        Membro v = novoMembro(a.token(), "VENDEDOR");
        assertThat(corpo(get("/api/motivos-perda", v.token()))).hasSize(6);
        assertThat(status(put("/api/motivos-perda", v.token(), List.of()))).isEqualTo(403);
        assertThat(status(put("/api/motivos-perda", a.token(), List.of(Map.of("nome", "Preço"), Map.of("nome", "preço"))))).isEqualTo(400);
        JsonNode lista = corpo(put("/api/motivos-perda", a.token(), List.of(Map.of("nome", "Preço alto"), Map.of("nome", "Concorrente"))));
        assertThat(lista.toString()).contains("Preço alto", "Concorrente");
        assertThat(corpo(get("/api/motivos-perda", v.token()))).hasSize(2);

        long op = id(post("/api/oportunidades", v.token(), Map.of("titulo", "Link", "valor", 900)));
        assertThat(status(post("/api/oportunidades/" + op + "/perder", v.token(), Map.of("motivo", "Outro qualquer")))).isEqualTo(400);
        JsonNode p = corpo(post("/api/oportunidades/" + op + "/perder", v.token(), Map.of("motivo", "concorrente", "detalhe", "Fechou com a X")));
        assertThat(p.get("motivoPerda").asText()).isEqualTo("Concorrente");
        assertThat(p.get("detalhePerda").asText()).isEqualTo("Fechou com a X");
        JsonNode rel = corpo(get("/api/relatorios/vendas?de=" + LocalDate.now().minusDays(1) + "&ate=" + LocalDate.now(), a.token()));
        assertThat(rel.get("motivosPerda").get(0).get("motivo").asText()).isEqualTo("Concorrente");
    }

    @Test
    void automacoesNovasAcoes() throws Exception {
        Conta a = novaConta("A");
        Membro pre = novoMembro(a.token(), "VENDEDOR");
        Membro vend = novoMembro(a.token(), "VENDEDOR");
        long qualificacao = etapa(a.token(), 1), proposta = etapa(a.token(), 2);
        long modelo = id(post("/api/modelos", a.token(), Map.of("canal", "EMAIL", "nome", "Proposta", "assunto", "Proposta para {empresa}",
                "corpo", "Olá {primeiro_nome}, segue a proposta.")));

        // Ação que não vale para o gatilho, e campos faltando.
        assertThat(status(post("/api/automacoes", a.token(), Map.of("tipo", "LEAD_PARADO", "dias", 3, "acao", "RESPONSAVEL", "usuarioId", vend.id())))).isEqualTo(400);
        assertThat(status(post("/api/automacoes", a.token(), Map.of("tipo", "CAMPO_PREENCHIDO", "acao", "ETAPA")))).isEqualTo(400);

        // Entrou em Qualificação → passa para o vendedor. Preencheu itens/valor → move para Proposta.
        // Entrou em Proposta → deixa o e-mail pronto.
        post("/api/automacoes", a.token(), Map.of("tipo", "ENTROU_ETAPA", "etapaId", qualificacao, "acao", "RESPONSAVEL", "usuarioId", vend.id()));
        post("/api/automacoes", a.token(), Map.of("tipo", "CAMPO_PREENCHIDO", "campo", "valor", "acao", "ETAPA", "etapaDestinoId", proposta));
        post("/api/automacoes", a.token(), Map.of("tipo", "ENTROU_ETAPA", "etapaId", proposta, "acao", "MENSAGEM", "modeloId", modelo, "prazoDias", 0));
        assertThat(corpo(get("/api/automacoes", a.token())).toString()).contains("Passar para", "Mover para Proposta", "E-mail: Proposta");

        long org = id(post("/api/organizacoes", pre.token(), Map.of("nome", "Hotel Azul")));
        long contato = id(post("/api/contatos", pre.token(), Map.of("nome", "Marina Souza", "email", "marina@hotelazul.com", "organizacaoId", org)));
        long op = id(post("/api/oportunidades", pre.token(), Map.of("titulo", "Link", "organizacaoId", org, "contatoId", contato)));
        post("/api/oportunidades/" + op + "/etapa", pre.token(), Map.of("etapaId", qualificacao));
        JsonNode d = corpo(get("/api/oportunidades/" + op, a.token()));
        assertThat(d.get("oportunidade").get("responsavel").get("id").asLong()).isEqualTo(vend.id());
        assertThat(d.get("historico").toString()).contains("Automação passou");

        // O vendedor preenche o valor: vai sozinha para Proposta e o e-mail fica pronto.
        put("/api/oportunidades/" + op, vend.token(), Map.of("titulo", "Link", "valor", 3000, "organizacaoId", org, "contatoId", contato));
        d = corpo(get("/api/oportunidades/" + op, vend.token()));
        assertThat(d.get("oportunidade").get("etapa").get("id").asLong()).isEqualTo(proposta);
        String atividades = d.get("atividades").toString();
        assertThat(atividades).contains("Enviar e-mail: Proposta para Hotel Azul", "marina@hotelazul.com", "Olá Marina, segue a proposta.");
        // Mexer de novo não repete nada.
        put("/api/oportunidades/" + op, vend.token(), Map.of("titulo", "Link 2", "valor", 3500, "organizacaoId", org, "contatoId", contato));
        assertThat(corpo(get("/api/oportunidades/" + op, vend.token())).get("atividades")).hasSize(1);
    }

    @Test
    void prioridadesDoDia() throws Exception {
        Conta a = novaConta("A");
        Membro v = novoMembro(a.token(), "VENDEDOR");
        Membro outro = novoMembro(a.token(), "VENDEDOR");
        long calma = id(post("/api/oportunidades", v.token(), Map.of("titulo", "Calma", "valor", 100)));
        long urgente = id(post("/api/oportunidades", v.token(), Map.of("titulo", "Urgente", "valor", 50000,
                "previsaoFechamento", LocalDate.now().minusDays(2).toString(), "etapaId", etapa(a.token(), 3))));
        post("/api/atividades", v.token(), Map.of("tipo", "TAREFA", "titulo", "Ligar", "oportunidadeId", calma,
                "prazo", LocalDateTime.now().plusDays(2).withNano(0).toString()));
        jdbc.update("update atividades set concluida = true, concluida_em = ? where titulo = 'x'", LocalDateTime.now());
        jdbc.update("update oportunidades set criado_em = ? where id in (?, ?)", LocalDateTime.now().minusDays(10), calma, urgente);
        post("/api/oportunidades", outro.token(), Map.of("titulo", "Do outro", "valor", 999999));

        JsonNode lista = corpo(get("/api/oportunidades/prioridades", v.token()));
        assertThat(lista).hasSize(2);
        assertThat(lista.get(0).get("oportunidade").get("id").asLong()).isEqualTo(urgente);
        assertThat(lista.get(0).get("motivos").toString()).contains("Previsão de fechamento vencida", "Sem próxima tarefa agendada", "Valor alto");
        assertThat(lista.get(1).get("motivos").toString()).doesNotContain("Sem próxima tarefa");
        // Gestão vê a equipe toda.
        assertThat(corpo(get("/api/oportunidades/prioridades", a.token()))).hasSize(3);
    }
}
