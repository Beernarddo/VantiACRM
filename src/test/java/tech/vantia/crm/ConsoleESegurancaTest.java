package tech.vantia.crm;

import com.fasterxml.jackson.databind.JsonNode;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import tech.vantia.crm.auth.Totp;
import tech.vantia.crm.comum.EmailService;

import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

import static org.assertj.core.api.Assertions.assertThat;

/** Console Vantia (planos, módulos, suporte), verificação em duas etapas, esqueci minha senha e auditoria. */
class ConsoleESegurancaTest extends ApiTeste {

    @Autowired EmailService emails;

    @Test
    void consoleSeparadoDoCrm() throws Exception {
        String op = console();
        Conta cliente = novaConta("Cliente Comum");
        // Login do Console não abre o CRM, e login de cliente não abre o Console.
        assertThat(status(get("/api/eu", op))).isEqualTo(401);
        assertThat(status(get("/api/console/contas", cliente.token()))).isEqualTo(401);
        assertThat(status(get("/api/console/contas", null))).isEqualTo(401);
        assertThat(status(post("/api/console/publico/entrar", null, Map.of("email", OPERADOR, "senha", "errada")))).isEqualTo(401);
        assertThat(corpo(get("/api/console/eu", op)).get("doisFatores").asBoolean()).isTrue();
        // Conta criada pelo site fica no plano de cadastro (Completo).
        assertThat(corpo(get("/api/eu", cliente.token())).get("empresa").get("plano").asText()).isEqualTo("Completo");
    }

    @Test
    void planosModulosELimiteDeUsuarios() throws Exception {
        String op = console();
        JsonNode planos = corpo(get("/api/console/planos", op));
        long essencial = 0, prof = 0;
        for (JsonNode p : planos) {
            if (p.get("nome").asText().equals("Essencial")) essencial = p.get("id").asLong();
            if (p.get("nome").asText().equals("Profissional")) prof = p.get("id").asLong();
        }
        String email = "dono-" + UUID.randomUUID() + "@loja.com";
        JsonNode c = corpo(post("/api/console/contas", op, Map.of("empresa", "Loja do Zé", "segmento", "ECOMMERCE",
                "planoId", essencial, "nome", "Zé Dono", "email", email)));
        long empresa = c.get("empresaId").asLong();
        String provisoria = c.get("senhaProvisoria").asText();
        String t = entrar(email, provisoria);
        put("/api/eu/senha", t, Map.of("atual", provisoria, "nova", "senhaNova123"));
        JsonNode eu = corpo(get("/api/eu", t)).get("empresa");
        assertThat(eu.get("plano").asText()).isEqualTo("Essencial");
        assertThat(eu.get("modulos").toString()).isEqualTo("[\"propostas\"]");
        assertThat(eu.get("maxUsuarios").asInt()).isEqualTo(3);

        // Bloqueado no servidor, com explicação.
        var bloq = get("/api/leads", t);
        assertThat(status(bloq)).isEqualTo(403);
        assertThat(corpo(bloq).get("erro").asText()).contains("Leads e prospecção").contains("Vantia");
        assertThat(status(get("/api/metas?mes=2026-12", t))).isEqualTo(403);
        assertThat(corpo(get("/api/mensagens/estado", t)).get("whatsapp").asBoolean()).isFalse();
        assertThat(status(get("/api/produtos", t))).isEqualTo(200);

        // Limite: 3 usuários ativos.
        novoMembro(t, "VENDEDOR");
        novoMembro(t, "VENDEDOR");
        var cheio = post("/api/usuarios", t, Map.of("nome", "Quarto", "email", "q-" + UUID.randomUUID() + "@x.com", "papel", "VENDEDOR"));
        assertThat(status(cheio)).isEqualTo(409);
        assertThat(corpo(cheio).get("erro").asText()).contains("até 3");

        // Console libera leads avulso e aumenta o limite: vale na hora.
        put("/api/console/contas/" + empresa, op, Map.of("planoId", essencial, "extras", List.of("leads"), "maxUsuarios", 5, "observacao", "Cortesia"));
        assertThat(status(get("/api/leads", t))).isEqualTo(200);
        assertThat(status(post("/api/usuarios", t, Map.of("nome", "Quarto", "email", "q-" + UUID.randomUUID() + "@x.com", "papel", "VENDEDOR")))).isEqualTo(201);
        JsonNode conta = corpo(get("/api/console/contas/" + empresa, op));
        assertThat(conta.get("extras").toString()).contains("leads");
        assertThat(conta.get("limiteUsuarios").asInt()).isEqualTo(5);
        assertThat(status(put("/api/console/contas/" + empresa, op, Map.of("planoId", prof, "extras", List.of("inventado"))))).isEqualTo(400);

        // Novo plano no Console.
        long id = corpo(post("/api/console/planos", op, Map.of("nome", "Lojista", "modulos", List.of("lojas", "whatsapp"), "maxUsuarios", 4))).get("id").asLong();
        assertThat(status(post("/api/console/planos", op, Map.of("nome", "Lojista", "modulos", List.of())))).isEqualTo(409);
        put("/api/console/contas/" + empresa, op, Map.of("planoId", id));
        assertThat(corpo(get("/api/eu", t)).get("empresa").get("modulos").toString()).isEqualTo("[\"lojas\",\"whatsapp\"]");
    }

    @Test
    void suporteConfiguraDeLonge() throws Exception {
        String op = console();
        Conta a = novaConta("Remota");
        long empresa = corpo(get("/api/eu", a.token())).get("empresa").get("id").asLong();
        // O administrador do cliente não mexe na personalização, campos, lojas, chaves e auditoria.
        Map<String, Object> ajuste = Map.of("modulosDesligados", List.of("agenda"));
        assertThat(status(put("/api/empresa/personalizacao", a.token(), ajuste))).isEqualTo(403);
        assertThat(status(get("/api/auditoria", a.token()))).isEqualTo(403);
        assertThat(status(get("/api/lojas", a.token()))).isEqualTo(403);
        // A Vantia entra como suporte e configura.
        JsonNode s = corpo(post("/api/console/contas/" + empresa + "/suporte", op, null));
        assertThat(s.get("url").asText()).contains("/#/suporte/");
        String sup = s.get("token").asText();
        assertThat(corpo(get("/api/eu", sup)).get("suporteVantia").asText()).isNotBlank();
        assertThat(status(put("/api/empresa/personalizacao", sup, ajuste))).isEqualTo(200);
        assertThat(corpo(get("/api/auditoria", sup)).toString()).contains("VANTIA_ACESSO");

        // Suspender: login mostra o motivo; o suporte ainda entra.
        assertThat(status(put("/api/console/contas/" + empresa + "/suspensao", op, Map.of("suspender", true)))).isEqualTo(400);
        put("/api/console/contas/" + empresa + "/suspensao", op, Map.of("suspender", true, "motivo", "Fatura em aberto"));
        var negado = post("/api/publico/entrar", null, Map.of("email", a.email(), "senha", SENHA));
        assertThat(corpo(negado).get("erro").asText()).contains("Fatura em aberto");
        assertThat(status(get("/api/eu", a.token()))).isEqualTo(401);
        assertThat(status(get("/api/eu", corpo(post("/api/console/contas/" + empresa + "/suporte", op, null)).get("token").asText()))).isEqualTo(200);
        put("/api/console/contas/" + empresa + "/suspensao", op, Map.of("suspender", false));
        assertThat(status(post("/api/publico/entrar", null, Map.of("email", a.email(), "senha", SENHA)))).isEqualTo(200);
    }

    @Test
    void equipeVantia() throws Exception {
        String op = console();
        String email = "novo-" + UUID.randomUUID() + "@vantia.tech";
        JsonNode n = corpo(post("/api/console/operadores", op, Map.of("nome", "Nova Pessoa", "email", email)));
        String prov = n.get("senhaProvisoria").asText();
        JsonNode e = corpo(post("/api/console/publico/entrar", null, Map.of("email", email, "senha", prov)));
        assertThat(e.get("token").isNull()).isTrue();
        assertThat(e.get("trocarSenha").asBoolean()).isTrue();
        String tok = corpo(post("/api/console/publico/configurar-2fa", null, Map.of("desafio", e.get("configurar").asText(),
                "codigo", Totp.agora(e.get("segredo").asText())))).get("token").asText();
        put("/api/console/eu/senha", tok, Map.of("atual", prov, "nova", "outraSenha99"));
        long id = n.get("operador").get("id").asLong();
        put("/api/console/operadores/" + id + "/ativo", op, Map.of("ativo", false));
        assertThat(status(get("/api/console/contas", tok))).isEqualTo(401);
    }

    @Test
    void verificacaoEmDuasEtapas() throws Exception {
        Conta a = novaConta("DuasEtapas");
        Membro v = novoMembro(a.token(), "VENDEDOR");
        String vEmail = corpo(get("/api/eu", v.token())).get("usuario").get("email").asText();

        JsonNode ini = corpo(post("/api/eu/2fa", v.token(), null));
        String segredo = ini.get("segredo").asText();
        assertThat(ini.get("qrSvg").asText()).startsWith("<svg");
        assertThat(status(post("/api/eu/2fa/ativar", v.token(), Map.of("codigo", "000000")))).isEqualTo(400);
        JsonNode at = corpo(post("/api/eu/2fa/ativar", v.token(), Map.of("codigo", Totp.agora(segredo))));
        assertThat(at.get("codigosRecuperacao").size()).isEqualTo(8);
        String recuperacao = at.get("codigosRecuperacao").get(0).asText();

        // Login agora devolve só o desafio, que não serve como sessão.
        JsonNode l = corpo(post("/api/publico/entrar", null, Map.of("email", vEmail, "senha", "senhaNova123")));
        assertThat(l.get("token").isNull()).isTrue();
        String desafio = l.get("desafio").asText();
        assertThat(status(get("/api/eu", desafio))).isEqualTo(401);
        assertThat(status(post("/api/publico/entrar/2fa", null, Map.of("desafio", desafio, "codigo", "123456")))).isEqualTo(401);
        String tok = corpo(post("/api/publico/entrar/2fa", null, Map.of("desafio", desafio, "codigo", Totp.agora(segredo)))).get("token").asText();
        assertThat(status(get("/api/eu", tok))).isEqualTo(200);
        assertThat(corpo(get("/api/eu", tok)).get("usuario").get("doisFatores").asBoolean()).isTrue();

        // Código de recuperação vale uma vez.
        String d2 = corpo(post("/api/publico/entrar", null, Map.of("email", vEmail, "senha", "senhaNova123"))).get("desafio").asText();
        assertThat(status(post("/api/publico/entrar/2fa", null, Map.of("desafio", d2, "codigo", recuperacao)))).isEqualTo(200);
        String d3 = corpo(post("/api/publico/entrar", null, Map.of("email", vEmail, "senha", "senhaNova123"))).get("desafio").asText();
        assertThat(status(post("/api/publico/entrar/2fa", null, Map.of("desafio", d3, "codigo", recuperacao)))).isEqualTo(401);

        // Admin desliga a de quem perdeu o celular.
        assertThat(status(mvc.perform(org.springframework.test.web.servlet.request.MockMvcRequestBuilders
                .delete("/api/usuarios/" + v.id() + "/2fa").header("Authorization", "Bearer " + a.token())))).isEqualTo(200);
        assertThat(corpo(post("/api/publico/entrar", null, Map.of("email", vEmail, "senha", "senhaNova123"))).get("token").isNull()).isFalse();
        assertThat(corpo(get("/api/auditoria?acao=2FA_ATIVADA", sup(a))).get("total").asInt()).isEqualTo(1);
    }

    @Test
    void esqueciMinhaSenhaEAuditoria() throws Exception {
        Conta a = novaConta("Esqueci");
        post("/api/publico/entrar", null, Map.of("email", a.email(), "senha", "errada-123"));
        assertThat(status(post("/api/publico/esqueci", null, Map.of("email", "ninguem@nada.com")))).isEqualTo(200);
        post("/api/publico/esqueci", null, Map.of("email", a.email().toUpperCase()));

        EmailService.Simulado e = emails.simulados().stream().filter(x -> x.email().para().equals(a.email())).findFirst().orElseThrow();
        Matcher m = Pattern.compile("#/redefinir/([A-Za-z0-9_-]+)").matcher(e.email().texto());
        assertThat(m.find()).isTrue();
        String token = m.group(1);
        assertThat(status(post("/api/publico/redefinir", null, Map.of("token", token, "senha", "curta")))).isEqualTo(400);
        assertThat(status(post("/api/publico/redefinir", null, Map.of("token", token, "senha", "outraSenha99")))).isEqualTo(200);
        assertThat(status(post("/api/publico/redefinir", null, Map.of("token", token, "senha", "outraSenha98")))).isEqualTo(400);
        String t = entrar(a.email(), "outraSenha99");

        JsonNode aud = corpo(get("/api/auditoria", suporte(t)));
        assertThat(aud.toString()).contains("LOGIN_FALHOU").contains("SENHA_ESQUECIDA").contains("SENHA_REDEFINIDA").contains("\"LOGIN\"");
        Membro v = novoMembro(t, "VENDEDOR");
        assertThat(status(get("/api/auditoria", v.token()))).isEqualTo(403);
        assertThat(corpo(get("/api/auditoria?acao=USUARIO_CRIADO", suporte(t))).get("total").asInt()).isEqualTo(1);
    }
}
