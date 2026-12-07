package tech.vantia.crm.usuario;

import java.time.LocalDateTime;

/** gestorId: gestor do time desta pessoa (nulo = sem time). */
public record UsuarioDto(Long id, String nome, String email, Papel papel, boolean ativo,
                         boolean trocarSenha, LocalDateTime criadoEm, LocalDateTime ultimoAcesso, Long gestorId,
                         boolean doisFatores, boolean plataforma) {

    public static UsuarioDto de(Usuario u) {
        return new UsuarioDto(u.getId(), u.getNome(), u.getEmail(), u.getPapel(), u.isAtivo(),
                u.isTrocarSenha(), u.getCriadoEm(), u.getUltimoAcesso(), u.getGestorId(), u.isTotpAtivo(), u.isPlataforma());
    }
}
