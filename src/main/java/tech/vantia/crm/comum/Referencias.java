package tech.vantia.crm.comum;

import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Component;
import tech.vantia.crm.auth.Acesso;
import tech.vantia.crm.contato.Contato;
import tech.vantia.crm.contato.ContatoRepository;
import tech.vantia.crm.funil.Etapa;
import tech.vantia.crm.funil.EtapaRepository;
import tech.vantia.crm.organizacao.Organizacao;
import tech.vantia.crm.organizacao.OrganizacaoRepository;
import tech.vantia.crm.usuario.Usuario;
import tech.vantia.crm.usuario.UsuarioRepository;

/**
 * Converte os ids que chegam na requisição em registros, SEMPRE por consulta filtrada pela
 * empresa. Nunca use getReferenceById com id vindo de fora: ele não confere a empresa antes
 * de gravar o vínculo.
 */
@Component
public class Referencias {

    private final UsuarioRepository usuarios;
    private final OrganizacaoRepository organizacoes;
    private final ContatoRepository contatos;
    private final EtapaRepository etapas;

    public Referencias(UsuarioRepository usuarios, OrganizacaoRepository organizacoes,
                       ContatoRepository contatos, EtapaRepository etapas) {
        this.usuarios = usuarios;
        this.organizacoes = organizacoes;
        this.contatos = contatos;
        this.etapas = etapas;
    }

    public Usuario eu() {
        return usuarios.buscar(Acesso.eu().id()).orElseThrow();
    }

    /**
     * Responsável por um registro. Vendedor é sempre o responsável pelo que cria; gestor e
     * administrador escolhem qualquer usuário ativo (sem escolha = quem está criando).
     */
    public Usuario responsavel(Long id) {
        if (id == null || !Acesso.veTudo()) return eu();
        Usuario u = usuarios.buscar(id).orElseThrow(() -> invalido("Responsável não encontrado."));
        if (!u.isAtivo()) throw invalido("O responsável escolhido está desativado.");
        if (!Acesso.Escopo.visivel().inclui(u.getId())) throw invalido("Escolha alguém da sua equipe como responsável.");
        return u;
    }

    public Organizacao organizacao(Long id) {
        if (id == null) return null;
        return organizacoes.buscar(id).orElseThrow(() -> invalido("Empresa não encontrada."));
    }

    public Contato contato(Long id) {
        if (id == null) return null;
        return contatos.buscar(id).orElseThrow(() -> invalido("Contato não encontrado."));
    }

    public Etapa etapa(Long id) {
        if (id == null) throw invalido("Escolha a etapa do funil.");
        return etapas.buscar(id).orElseThrow(() -> invalido("Etapa não encontrada."));
    }

    private static NegocioException invalido(String msg) {
        return new NegocioException(HttpStatus.BAD_REQUEST, msg);
    }

    /** Texto opcional: espaços nas pontas removidos; vazio vira null. */
    public static String texto(String s) {
        if (s == null) return null;
        String t = s.trim();
        return t.isEmpty() ? null : t;
    }
}
