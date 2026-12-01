package tech.vantia.crm;

import com.fasterxml.jackson.databind.JsonNode;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.transaction.support.TransactionTemplate;
import tech.vantia.crm.tenant.AcessoOutraEmpresaException;
import tech.vantia.crm.tenant.TenantContext;
import tech.vantia.crm.usuario.Usuario;
import tech.vantia.crm.usuario.UsuarioRepository;

import java.util.List;
import java.util.Map;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

/**
 * O teste mais importante do sistema: uma empresa nunca pode ver nem mexer nos dados de outra.
 * Cada módulo novo (contatos, oportunidades...) deve ganhar um teste igual a este.
 */
class IsolamentoEntreEmpresasTest extends ApiTeste {

    @Autowired UsuarioRepository usuarios;
    @Autowired TransactionTemplate tx;

    @Test
    void empresaNaoListaUsuariosDeOutra() throws Exception {
        Conta a = novaConta("Empresa A");
        Conta b = novaConta("Empresa B");
        post("/api/usuarios", b.token(), Map.of("nome", "Vendedor B", "email", "vb-" + UUID.randomUUID() + "@b.com", "papel", "VENDEDOR"));

        JsonNode listaA = corpo(get("/api/usuarios", a.token()));
        assertThat(listaA).hasSize(1);
        assertThat(listaA.get(0).get("email").asText()).isEqualTo(a.email());

        assertThat(corpo(get("/api/usuarios", b.token()))).hasSize(2);
    }

    @Test
    void empresaNaoAlteraUsuarioDeOutraPeloId() throws Exception {
        Conta a = novaConta("Empresa A");
        Conta b = novaConta("Empresa B");
        long idAdminB = corpo(get("/api/eu", b.token())).get("usuario").get("id").asLong();

        assertThat(status(put("/api/usuarios/" + idAdminB, a.token(), Map.of("nome", "Invadido", "ativo", false)))).isEqualTo(404);
        assertThat(status(post("/api/usuarios/" + idAdminB + "/redefinir-senha", a.token(), null))).isEqualTo(404);

        JsonNode adminB = corpo(get("/api/eu", b.token())).get("usuario");
        assertThat(adminB.get("nome").asText()).isEqualTo("Admin Empresa B");
        assertThat(adminB.get("ativo").asBoolean()).isTrue();
        assertThat(entrar(b.email(), SENHA)).isNotBlank();
    }

    @Test
    void empresaSoVeEAlteraOsProprioDados() throws Exception {
        Conta a = novaConta("Empresa A");
        Conta b = novaConta("Empresa B");
        put("/api/empresa", a.token(), Map.of("nome", "A Renomeada"));

        assertThat(corpo(get("/api/empresa", a.token())).get("nome").asText()).isEqualTo("A Renomeada");
        assertThat(corpo(get("/api/empresa", b.token())).get("nome").asText()).isEqualTo("Empresa B");
    }

    @Test
    void repositorioFiltraPelaEmpresaDoContexto() throws Exception {
        Conta a = novaConta("Empresa A");
        Conta b = novaConta("Empresa B");
        long empA = corpo(get("/api/eu", a.token())).get("empresa").get("id").asLong();
        long idAdminB = corpo(get("/api/eu", b.token())).get("usuario").get("id").asLong();

        List<Usuario> vistosPorA = TenantContext.comoEmpresa(empA, () -> usuarios.findAll());
        assertThat(vistosPorA).extracting(Usuario::getEmpresaId).containsOnly(empA);

        // Busca pelo id de outra empresa: a consulta não acha, e a carga direta (que o filtro
        // do Hibernate não cobre) é barrada pela GuardaDeEmpresa.
        assertThat(TenantContext.comoEmpresa(empA, () -> usuarios.buscar(idAdminB))).isEmpty();
        assertThatThrownBy(() -> TenantContext.comoEmpresa(empA, () -> usuarios.findById(idAdminB)))
                .isInstanceOf(AcessoOutraEmpresaException.class);
        assertThatThrownBy(() -> TenantContext.comoEmpresa(empA, () -> tx.execute(s ->
                usuarios.getReferenceById(idAdminB).getNome())))
                .isInstanceOf(AcessoOutraEmpresaException.class);
        assertThat(TenantContext.comoEmpresa(empA, () -> usuarios.existsById(idAdminB))).isFalse();
    }

    @Test
    void semEmpresaDefinidaNaoEnxergaNada() throws Exception {
        novaConta("Empresa A");
        TenantContext.limpar();
        assertThat(usuarios.findAll()).isEmpty();
        assertThat(usuarios.count()).isZero();
    }

    @Test
    void naoDeixaTrocarDeEmpresaNoMeioDeUmaTransacao() {
        assertThatThrownBy(() -> tx.executeWithoutResult(s ->
                TenantContext.comoSistema(() -> usuarios.findAll())))
                .isInstanceOf(IllegalStateException.class);
    }

    @Test
    void insertNumaEmpresaNaoAceitaEmpresaIdDeOutra() throws Exception {
        Conta a = novaConta("Empresa A");
        Conta b = novaConta("Empresa B");
        long empA = corpo(get("/api/eu", a.token())).get("empresa").get("id").asLong();
        long empB = corpo(get("/api/eu", b.token())).get("empresa").get("id").asLong();

        assertThatThrownBy(() -> TenantContext.comoEmpresa(empA, () -> tx.execute(s -> {
            Usuario intruso = new Usuario("Intruso", "intruso-" + UUID.randomUUID() + "@x.com", "hash", tech.vantia.crm.usuario.Papel.ADMIN);
            intruso.setEmpresaId(empB);
            return usuarios.saveAndFlush(intruso);
        }))).isNotNull();
        assertThat(corpo(get("/api/usuarios", b.token()))).hasSize(1);
    }
}
