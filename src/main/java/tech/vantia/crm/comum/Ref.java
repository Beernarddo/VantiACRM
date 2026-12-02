package tech.vantia.crm.comum;

import tech.vantia.crm.contato.Contato;
import tech.vantia.crm.funil.Etapa;
import tech.vantia.crm.organizacao.Organizacao;
import tech.vantia.crm.usuario.Usuario;

/** Referência curta a outro registro (id + nome), para as respostas da API. */
public record Ref(Long id, String nome) {
    public static Ref de(Usuario u) { return u == null ? null : new Ref(u.getId(), u.getNome()); }
    public static Ref de(Organizacao o) { return o == null ? null : new Ref(o.getId(), o.getNome()); }
    public static Ref de(Contato c) { return c == null ? null : new Ref(c.getId(), c.getNome()); }
    public static Ref de(Etapa e) { return e == null ? null : new Ref(e.getId(), e.getNome()); }
}
