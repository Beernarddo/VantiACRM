package tech.vantia.crm;

import com.fasterxml.jackson.databind.JsonNode;
import org.junit.jupiter.api.Test;

import java.util.Map;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;

class ContaEAcessoTest extends ApiTeste {

    @Test
    void cadastroCriaEmpresaComAdminELoginFunciona() throws Exception {
        Conta a = novaConta("Loja do Zé");
        JsonNode eu = corpo(get("/api/eu", a.token()));
        assertThat(eu.get("usuario").get("papel").asText()).isEqualTo("ADMIN");
        assertThat(eu.get("empresa").get("nome").asText()).isEqualTo("Loja do Zé");
        assertThat(eu.get("usuario").has("senhaHash")).isFalse();

        assertThat(entrar(a.email().toUpperCase(), SENHA)).isNotBlank();
    }

    @Test
    void senhaErradaEEmailInexistenteDaoMesmaResposta() throws Exception {
        Conta a = novaConta("X");
        var errada = post("/api/publico/entrar", null, Map.of("email", a.email(), "senha", "outraSenha1"));
        var inexistente = post("/api/publico/entrar", null, Map.of("email", "ninguem-" + UUID.randomUUID() + "@x.com", "senha", "outraSenha1"));
        assertThat(status(errada)).isEqualTo(401);
        assertThat(status(inexistente)).isEqualTo(401);
        assertThat(corpo(errada).get("erro")).isEqualTo(corpo(inexistente).get("erro"));
    }

    @Test
    void bloqueiaDepoisDeCincoSenhasErradas() throws Exception {
        Conta a = novaConta("X");
        for (int i = 0; i < 5; i++) post("/api/publico/entrar", null, Map.of("email", a.email(), "senha", "errada123"));
        assertThat(status(post("/api/publico/entrar", null, Map.of("email", a.email(), "senha", SENHA)))).isEqualTo(429);
    }

    @Test
    void emailEhUnicoEntreEmpresas() throws Exception {
        Conta a = novaConta("A");
        Conta b = novaConta("B");
        var cadastro = post("/api/publico/cadastro", null, Map.of("empresa", "C", "nome", "C", "email", a.email(), "senha", SENHA));
        assertThat(status(cadastro)).isEqualTo(409);
        var novoUsuario = post("/api/usuarios", b.token(), Map.of("nome", "Copia", "email", a.email(), "papel", "VENDEDOR"));
        assertThat(status(novoUsuario)).isEqualTo(409);
    }

    @Test
    void senhaFracaNaoPassa() throws Exception {
        var r = post("/api/publico/cadastro", null, Map.of("empresa", "E", "nome", "N", "email", "f-" + UUID.randomUUID() + "@x.com", "senha", "12345678"));
        assertThat(status(r)).isEqualTo(400);
    }

    @Test
    void semTokenOuTokenInvalidoDa401() throws Exception {
        assertThat(status(get("/api/eu", null))).isEqualTo(401);
        assertThat(status(get("/api/eu", "lixo.lixo.lixo"))).isEqualTo(401);
    }

    @Test
    void vendedorNaoGerenciaUsuariosNemEmpresa() throws Exception {
        Conta a = novaConta("A");
        String tokenVendedor = criarUsuarioJaComSenhaTrocada(a.token(), "VENDEDOR");

        assertThat(status(get("/api/usuarios", tokenVendedor))).isEqualTo(403);
        assertThat(status(post("/api/usuarios", tokenVendedor, Map.of("nome", "X", "email", "x-" + UUID.randomUUID() + "@x.com", "papel", "ADMIN")))).isEqualTo(403);
        assertThat(status(put("/api/empresa", tokenVendedor, Map.of("nome", "Hack")))).isEqualTo(403);
        assertThat(status(get("/api/empresa", tokenVendedor))).isEqualTo(200);
    }

    @Test
    void gestorVeUsuariosMasNaoCria() throws Exception {
        Conta a = novaConta("A");
        String tokenGestor = criarUsuarioJaComSenhaTrocada(a.token(), "GESTOR");
        assertThat(status(get("/api/usuarios", tokenGestor))).isEqualTo(200);
        assertThat(status(post("/api/usuarios", tokenGestor, Map.of("nome", "X", "email", "x-" + UUID.randomUUID() + "@x.com", "papel", "VENDEDOR")))).isEqualTo(403);
    }

    @Test
    void senhaProvisoriaSoLiberaATrocaDeSenha() throws Exception {
        Conta a = novaConta("A");
        String email = "novo-" + UUID.randomUUID() + "@a.com";
        JsonNode criado = corpo(post("/api/usuarios", a.token(), Map.of("nome", "Novo", "email", email, "papel", "VENDEDOR")));
        String provisoria = criado.get("senhaProvisoria").asText();

        JsonNode sessao = corpo(post("/api/publico/entrar", null, Map.of("email", email, "senha", provisoria)));
        assertThat(sessao.get("trocarSenha").asBoolean()).isTrue();
        String token = sessao.get("token").asText();

        assertThat(status(get("/api/empresa", token))).isEqualTo(403);
        assertThat(status(get("/api/eu", token))).isEqualTo(200);
        assertThat(status(put("/api/eu/senha", token, Map.of("atual", provisoria, "nova", "minhaSenha99")))).isEqualTo(200);
        assertThat(status(get("/api/empresa", token))).isEqualTo(200);
    }

    @Test
    void desativarCortaOAcessoNaHora() throws Exception {
        Conta a = novaConta("A");
        String email = "sai-" + UUID.randomUUID() + "@a.com";
        JsonNode criado = corpo(post("/api/usuarios", a.token(), Map.of("nome", "Sai", "email", email, "papel", "VENDEDOR")));
        long id = criado.get("usuario").get("id").asLong();
        String token = entrar(email, criado.get("senhaProvisoria").asText());

        put("/api/usuarios/" + id, a.token(), Map.of("ativo", false));

        assertThat(status(get("/api/eu", token))).isEqualTo(401);
        assertThat(status(post("/api/publico/entrar", null, Map.of("email", email, "senha", criado.get("senhaProvisoria").asText())))).isEqualTo(403);
    }

    @Test
    void empresaNaoFicaSemAdmin() throws Exception {
        Conta a = novaConta("A");
        long meuId = corpo(get("/api/eu", a.token())).get("usuario").get("id").asLong();
        assertThat(status(put("/api/usuarios/" + meuId, a.token(), Map.of("papel", "VENDEDOR")))).isEqualTo(400);
        assertThat(status(put("/api/usuarios/" + meuId, a.token(), Map.of("ativo", false)))).isEqualTo(400);
    }

    @Test
    void redefinirSenhaInvalidaASenhaAntiga() throws Exception {
        Conta a = novaConta("A");
        String email = "r-" + UUID.randomUUID() + "@a.com";
        JsonNode criado = corpo(post("/api/usuarios", a.token(), Map.of("nome", "R", "email", email, "papel", "VENDEDOR")));
        long id = criado.get("usuario").get("id").asLong();
        String antiga = criado.get("senhaProvisoria").asText();

        String nova = corpo(post("/api/usuarios/" + id + "/redefinir-senha", a.token(), null)).get("senhaProvisoria").asText();

        assertThat(status(post("/api/publico/entrar", null, Map.of("email", email, "senha", antiga)))).isEqualTo(401);
        assertThat(status(post("/api/publico/entrar", null, Map.of("email", email, "senha", nova)))).isEqualTo(200);
    }

    private String criarUsuarioJaComSenhaTrocada(String tokenAdmin, String papel) throws Exception {
        String email = papel.toLowerCase() + "-" + UUID.randomUUID() + "@a.com";
        JsonNode criado = corpo(post("/api/usuarios", tokenAdmin, Map.of("nome", papel, "email", email, "papel", papel)));
        String provisoria = criado.get("senhaProvisoria").asText();
        String token = entrar(email, provisoria);
        put("/api/eu/senha", token, Map.of("atual", provisoria, "nova", "senhaNova123"));
        return token;
    }
}
