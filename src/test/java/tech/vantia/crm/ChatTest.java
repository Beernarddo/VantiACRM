package tech.vantia.crm;

import com.fasterxml.jackson.databind.JsonNode;
import org.junit.jupiter.api.Test;

import java.util.List;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;

/** Chat interno: 1 a 1, lido/não lido, grupos, sino e isolamento entre empresas. */
class ChatTest extends ApiTeste {

    private JsonNode item(JsonNode lista, long pessoaId) {
        for (JsonNode p : lista.get("pessoas")) if (p.get("pessoa").get("id").asLong() == pessoaId) return p;
        return null;
    }

    @Test
    void conversaUmAUmEGrupos() throws Exception {
        Conta a = novaConta("ChatCo");
        long adminId = corpo(get("/api/eu", a.token())).get("usuario").get("id").asLong();
        Membro v = novoMembro(a.token(), "VENDEDOR");
        Membro g = novoMembro(a.token(), "GESTOR");

        // Vendedor fala com o admin.
        assertThat(status(post("/api/chat/pessoa/" + adminId, v.token(), Map.of("texto", "  ")))).isEqualTo(400);
        post("/api/chat/pessoa/" + adminId, v.token(), Map.of("texto", "Chefe, posso dar 15% na Padaria?"));
        JsonNode la = corpo(get("/api/chat", a.token()));
        JsonNode doV = item(la, v.id());
        assertThat(doV.get("naoLidas").asInt()).isEqualTo(1);
        assertThat(doV.get("ultima").get("texto").asText()).contains("15%");
        assertThat(doV.get("pessoa").get("online").asBoolean()).isTrue(); // acabou de usar o chat
        assertThat(corpo(get("/api/notificacoes", a.token())).toString()).contains("#/conversas/pessoa/" + v.id());

        // Admin abre: marca como lida; vendedor vê o "lida".
        JsonNode conv = corpo(get("/api/chat/pessoa/" + v.id(), a.token()));
        assertThat(conv.get("mensagens").size()).isEqualTo(1);
        assertThat(item(corpo(get("/api/chat", a.token())), v.id()).get("naoLidas").asInt()).isZero();
        assertThat(item(corpo(get("/api/chat", v.token())), adminId).get("ultima").get("lida").asBoolean()).isTrue();
        JsonNode resp = corpo(post("/api/chat/pessoa/" + v.id(), a.token(), Map.of("texto", "Pode, até 15%.")));

        // Só apaga a própria mensagem.
        long idResp = resp.get("id").asLong();
        assertThat(status(mvc.perform(org.springframework.test.web.servlet.request.MockMvcRequestBuilders
                .delete("/api/chat/mensagens/" + idResp).header("Authorization", "Bearer " + v.token())))).isEqualTo(404);
        mvc.perform(org.springframework.test.web.servlet.request.MockMvcRequestBuilders
                .delete("/api/chat/mensagens/" + idResp).header("Authorization", "Bearer " + a.token()));
        JsonNode depois = corpo(get("/api/chat/pessoa/" + adminId, v.token())).get("mensagens");
        assertThat(depois.get(1).get("apagada").asBoolean()).isTrue();
        assertThat(depois.get(1).get("texto").asText()).isEmpty();

        // Grupo: vendedor cria com o gestor; admin não é membro e não vê.
        assertThat(status(post("/api/chat/grupos", v.token(), Map.of("nome", "Sem gente", "membros", List.of())))).isEqualTo(400);
        long grupo = corpo(post("/api/chat/grupos", v.token(), Map.of("nome", "Time Sul", "membros", List.of(g.id())))).get("id").asLong();
        post("/api/chat/grupo/" + grupo, v.token(), Map.of("texto", "Bom dia, time!"));
        JsonNode lg = corpo(get("/api/chat", g.token())).get("grupos");
        assertThat(lg.size()).isEqualTo(1);
        assertThat(lg.get(0).get("naoLidas").asInt()).isEqualTo(1);
        assertThat(lg.get(0).get("membros").asInt()).isEqualTo(2);
        assertThat(corpo(get("/api/chat", a.token())).get("grupos").size()).isZero();
        assertThat(status(get("/api/chat/grupo/" + grupo, a.token()))).isEqualTo(404);
        JsonNode cg = corpo(get("/api/chat/grupo/" + grupo, g.token()));
        assertThat(cg.get("mensagens").get(0).get("deNome").asText()).startsWith("VENDEDOR");
        assertThat(cg.get("podeEditar").asBoolean()).isFalse();
        assertThat(corpo(get("/api/chat", g.token())).get("grupos").get(0).get("naoLidas").asInt()).isZero();
        // Gestor não edita grupo dos outros; quem criou edita.
        assertThat(status(put("/api/chat/grupos/" + grupo, g.token(), Map.of("nome", "X", "membros", List.of())))).isEqualTo(403);
        put("/api/chat/grupos/" + grupo, v.token(), Map.of("nome", "Time Sul e Norte", "membros", List.of(g.id(), adminId)));
        assertThat(corpo(get("/api/chat/grupo/" + grupo, a.token())).get("nome").asText()).isEqualTo("Time Sul e Norte");
        post("/api/chat/grupos/" + grupo + "/sair", g.token(), null);
        assertThat(corpo(get("/api/chat", g.token())).get("grupos").size()).isZero();

        // Outra empresa não alcança ninguém daqui.
        Conta b = novaConta("Outra");
        assertThat(status(post("/api/chat/pessoa/" + v.id(), b.token(), Map.of("texto", "oi")))).isEqualTo(404);
        assertThat(status(get("/api/chat/grupo/" + grupo, b.token()))).isEqualTo(404);
        assertThat(status(post("/api/chat/grupos", b.token(), Map.of("nome", "X", "membros", List.of(v.id()))))).isEqualTo(400);
        assertThat(corpo(get("/api/chat", b.token())).get("pessoas").size()).isZero();
    }
}
