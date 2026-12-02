package tech.vantia.crm.auth;

import tech.vantia.crm.comum.NegocioException;
import tech.vantia.crm.usuario.Papel;
import tech.vantia.crm.usuario.Usuario;

import java.util.List;

/**
 * Quem vê o quê dentro da empresa.
 * - Administrador: tudo.
 * - Gestor: ele e a equipe dele (time). Sem equipe definida, tudo (como antes dos times).
 * - Vendedor: só o que é dele.
 * Organizações e contatos são a base comum da empresa e todos veem.
 */
public final class Acesso {

    private Acesso() { }

    /** Escopo de responsáveis para as consultas: todos = sem restrição; senão, só estes ids. */
    public record Escopo(boolean todos, List<Long> ids) {
        private static final List<Long> NENHUM = List.of(-1L);

        /** O que o usuário logado pode ver. */
        public static Escopo visivel() {
            List<Long> v = idsVisiveis();
            return v == null ? new Escopo(true, NENHUM) : new Escopo(false, v);
        }

        /** O visível, filtrado por um responsável escolhido na tela (null = sem filtro). */
        public static Escopo comFiltro(Long responsavelId) {
            if (responsavelId == null || responsavelId <= 0) return visivel();
            List<Long> v = idsVisiveis();
            // Pedir para ver alguém fora do próprio escopo não abre nada: o filtro é ignorado.
            if (v != null && !v.contains(responsavelId)) return visivel();
            return new Escopo(false, List.of(responsavelId));
        }

        /** Só uma pessoa (ex.: "minhas próximas atividades"). */
        public static Escopo de(Long usuarioId) {
            return new Escopo(false, List.of(usuarioId));
        }

        public boolean inclui(Long usuarioId) {
            return todos || ids.contains(usuarioId);
        }
    }

    public static UsuarioLogado eu() {
        return UsuarioLogado.atual();
    }

    /** Administrador ou gestor: cria/edita para outras pessoas, exclui, vê relatórios. */
    public static boolean veTudo() {
        return eu().papel() != Papel.VENDEDOR;
    }

    /** null = sem restrição; senão, os ids de responsáveis visíveis. */
    public static List<Long> idsVisiveis() {
        UsuarioLogado u = eu();
        return switch (u.papel()) {
            case ADMIN -> null;
            case GESTOR -> u.equipe();
            case VENDEDOR -> List.of(u.id());
        };
    }

    /** Registro fora do escopo responde como inexistente, igual a registro de outra empresa. */
    public static void exigirVer(Usuario responsavel, String oque) {
        if (responsavel == null) {
            if (eu().papel() == Papel.VENDEDOR) throw NegocioException.naoEncontrado(oque);
            return;
        }
        if (!Escopo.visivel().inclui(responsavel.getId())) throw NegocioException.naoEncontrado(oque);
    }

    public static void exigirGestao() {
        if (!veTudo()) {
            throw new org.springframework.security.access.AccessDeniedException("Só administrador ou gestor.");
        }
    }
}
