package tech.vantia.crm;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.ResultActions;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;

import java.util.Map;
import java.util.UUID;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;

/** Base dos testes: sobe o sistema inteiro com H2 em memória e fala com ele pela API. */
@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
public abstract class ApiTeste {

    @Autowired protected MockMvc mvc;
    @Autowired protected ObjectMapper json;

    protected static final String SENHA = "senhaForte123";

    /** Conta nova (empresa + admin) com e-mail único. */
    protected record Conta(String email, String token) { }

    protected Conta novaConta(String empresa) throws Exception {
        String email = "admin-" + UUID.randomUUID() + "@teste.com";
        JsonNode r = corpo(post("/api/publico/cadastro", null,
                Map.of("empresa", empresa, "nome", "Admin " + empresa, "email", email, "senha", SENHA)));
        return new Conta(email, r.get("token").asText());
    }

    protected record Membro(long id, String token) { }

    /** Equipe Vantia no Console (operador criado na subida pela lista do perfil de teste). */
    protected static final String OPERADOR = "vantia-staff@teste.com";
    private static String segredoOperador;

    protected String console() throws Exception {
        JsonNode e = corpo(post("/api/console/publico/entrar", null, Map.of("email", OPERADOR, "senha", SENHA)));
        if (e.hasNonNull("configurar")) {
            segredoOperador = e.get("segredo").asText();
            return corpo(post("/api/console/publico/configurar-2fa", null, Map.of("desafio", e.get("configurar").asText(),
                    "codigo", tech.vantia.crm.auth.Totp.agora(segredoOperador)))).get("token").asText();
        }
        return corpo(post("/api/console/publico/codigo", null, Map.of("desafio", e.get("desafio").asText(),
                "codigo", tech.vantia.crm.auth.Totp.agora(segredoOperador)))).get("token").asText();
    }

    private static final java.util.Map<String, String> SUPORTES = new java.util.HashMap<>();

    /** suporte() com cache por conta (um login no Console basta por teste). */
    protected String sup(Conta c) throws Exception {
        String t = SUPORTES.get(c.token());
        if (t == null) { t = suporte(c.token()); SUPORTES.put(c.token(), t); }
        return t;
    }

    /** Sessão de suporte da Vantia na conta (abre as configurações que só a Vantia mexe). */
    protected String suporte(String tokenDaConta) throws Exception {
        long empresa = corpo(get("/api/eu", tokenDaConta)).get("empresa").get("id").asLong();
        return corpo(post("/api/console/contas/" + empresa + "/suporte", console(), null)).get("token").asText();
    }

    /** Cria um usuário na empresa do admin, já com a senha provisória trocada. */
    protected Membro novoMembro(String tokenAdmin, String papel) throws Exception {
        String email = papel.toLowerCase() + "-" + UUID.randomUUID() + "@teste.com";
        JsonNode criado = corpo(post("/api/usuarios", tokenAdmin, Map.of("nome", papel + " " + email.substring(0, 12), "email", email, "papel", papel)));
        String provisoria = criado.get("senhaProvisoria").asText();
        String token = entrar(email, provisoria);
        put("/api/eu/senha", token, Map.of("atual", provisoria, "nova", "senhaNova123"));
        return new Membro(criado.get("usuario").get("id").asLong(), token);
    }

    protected long id(ResultActions r) throws Exception {
        JsonNode c = corpo(r);
        if (!c.has("id")) throw new AssertionError("Sem id na resposta: " + c);
        return c.get("id").asLong();
    }

    protected ResultActions delete(String url, String token) throws Exception {
        return mvc.perform(auth(org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete(url), token));
    }

    protected String entrar(String email, String senha) throws Exception {
        return corpo(post("/api/publico/entrar", null, Map.of("email", email, "senha", senha))).get("token").asText();
    }

    protected ResultActions get(String url, String token) throws Exception {
        return mvc.perform(auth(org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get(url), token));
    }

    protected ResultActions post(String url, String token, Object body) throws Exception {
        return mvc.perform(auth(org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post(url), token)
                .contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsString(body == null ? Map.of() : body)));
    }

    protected ResultActions put(String url, String token, Object body) throws Exception {
        return mvc.perform(auth(org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put(url), token)
                .contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsString(body)));
    }

    protected JsonNode corpo(ResultActions r) throws Exception {
        return json.readTree(r.andReturn().getResponse().getContentAsString(java.nio.charset.StandardCharsets.UTF_8));
    }

    protected int status(ResultActions r) {
        return r.andReturn().getResponse().getStatus();
    }

    private static MockHttpServletRequestBuilder auth(MockHttpServletRequestBuilder b, String token) {
        return token == null ? b : b.header("Authorization", "Bearer " + token);
    }
}
