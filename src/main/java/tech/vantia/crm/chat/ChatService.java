package tech.vantia.crm.chat;

import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import tech.vantia.crm.auth.UsuarioLogado;
import tech.vantia.crm.comum.NegocioException;
import tech.vantia.crm.push.PushService;
import tech.vantia.crm.usuario.Papel;

import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Timestamp;
import java.time.Instant;
import java.time.LocalDateTime;
import java.util.*;
import java.util.concurrent.ConcurrentHashMap;

/**
 * Chat interno da equipe (como a Comunicação do Nexo): conversa 1 a 1 com qualquer pessoa da empresa
 * e grupos. Mostra quem está online, quem já leu e quantas não lidas. Usa SQL direto (para contar e
 * ordenar), então TODA consulta filtra a empresa do usuário logado explicitamente.
 */
@Service
@Transactional
public class ChatService {

    public record Pessoa(Long id, String nome, Papel papel, boolean online, LocalDateTime vistoEm) { }

    public record Ultima(String texto, LocalDateTime quando, boolean minha, boolean lida, String deNome) { }

    public record ItemPessoa(Pessoa pessoa, Ultima ultima, long naoLidas) { }

    public record ItemGrupo(Long id, String nome, int membros, Ultima ultima, long naoLidas) { }

    public record Lista(List<ItemPessoa> pessoas, List<ItemGrupo> grupos) { }

    public record Msg(Long id, Long deId, String deNome, String texto, boolean apagada, LocalDateTime criadoEm, boolean lida) { }

    public record ConversaPessoa(Pessoa pessoa, List<Msg> mensagens) { }

    public record ConversaGrupo(Long id, String nome, Long criadoPorId, List<Pessoa> membros, List<Msg> mensagens, boolean podeEditar) { }

    public record GrupoReq(String nome, List<Long> membros) { }

    private static final long ONLINE_SEGUNDOS = 60;

    private final JdbcTemplate jdbc;
    private final PushService push;
    /** Última vez que cada pessoa abriu o chat (presença). Some ao reiniciar: é só "online agora". */
    private final Map<Long, Instant> vistos = new ConcurrentHashMap<>();

    public ChatService(JdbcTemplate jdbc, PushService push) {
        this.jdbc = jdbc;
        this.push = push;
    }

    private UsuarioLogado eu() {
        UsuarioLogado u = UsuarioLogado.atual();
        vistos.put(u.id(), Instant.now());
        return u;
    }

    private Pessoa pessoa(ResultSet rs) throws SQLException {
        long id = rs.getLong("id");
        Instant v = vistos.get(id);
        return new Pessoa(id, rs.getString("nome"), Papel.valueOf(rs.getString("papel")),
                v != null && v.isAfter(Instant.now().minusSeconds(ONLINE_SEGUNDOS)),
                v == null ? null : LocalDateTime.ofInstant(v, java.time.ZoneId.systemDefault()));
    }

    private Msg msg(ResultSet rs) throws SQLException {
        Timestamp lida = rs.getTimestamp("lida_em");
        return new Msg(rs.getLong("id"), rs.getLong("de_id"), rs.getString("de_nome"), rs.getBoolean("apagada") ? "" : rs.getString("texto"),
                rs.getBoolean("apagada"), rs.getTimestamp("criado_em").toLocalDateTime(), lida != null);
    }

    // ---------- lista lateral ----------

    @Transactional(readOnly = true)
    public Lista lista() {
        UsuarioLogado eu = eu();
        List<Pessoa> pessoas = jdbc.query("select id, nome, papel from usuarios where empresa_id = ? and ativo = true and id <> ? order by lower(nome)",
                (rs, i) -> pessoa(rs), eu.empresaId(), eu.id());
        Map<Long, Ultima> ultimas = new HashMap<>();
        jdbc.query("""
                select m.*, u.nome as de_nome from chat_mensagens m join usuarios u on u.id = m.de_id
                where m.empresa_id = ? and m.grupo_id is null and (m.de_id = ? or m.para_id = ?)
                order by m.criado_em desc, m.id desc limit 3000""", rs -> {
            long outro = rs.getLong("de_id") == eu.id() ? rs.getLong("para_id") : rs.getLong("de_id");
            ultimas.putIfAbsent(outro, new Ultima(rs.getBoolean("apagada") ? "mensagem apagada" : corta(rs.getString("texto")),
                    rs.getTimestamp("criado_em").toLocalDateTime(), rs.getLong("de_id") == eu.id(), rs.getTimestamp("lida_em") != null, null));
        }, eu.empresaId(), eu.id(), eu.id());
        Map<Long, Long> naoLidas = new HashMap<>();
        jdbc.query("select de_id, count(*) as n from chat_mensagens where empresa_id = ? and para_id = ? and lida_em is null and apagada = false group by de_id",
                rs -> { naoLidas.put(rs.getLong("de_id"), rs.getLong("n")); }, eu.empresaId(), eu.id());
        List<ItemPessoa> itens = pessoas.stream().map(p -> new ItemPessoa(p, ultimas.get(p.id()), naoLidas.getOrDefault(p.id(), 0L))).toList();

        List<ItemGrupo> grupos = jdbc.query("""
                select g.id, g.nome, m.ultima_leitura, (select count(*) from chat_membros x where x.grupo_id = g.id) as n
                from chat_grupos g join chat_membros m on m.grupo_id = g.id and m.usuario_id = ?
                where g.empresa_id = ? order by lower(g.nome)""", (rs, i) -> {
            long gid = rs.getLong("id");
            Timestamp leitura = rs.getTimestamp("ultima_leitura");
            List<Ultima> u = jdbc.query("""
                    select m.*, u.nome as de_nome from chat_mensagens m join usuarios u on u.id = m.de_id
                    where m.grupo_id = ? order by m.criado_em desc, m.id desc limit 1""", (r2, j) -> new Ultima(
                    r2.getBoolean("apagada") ? "mensagem apagada" : corta(r2.getString("texto")), r2.getTimestamp("criado_em").toLocalDateTime(),
                    r2.getLong("de_id") == eu.id(), false, r2.getString("de_nome")), gid);
            Long nl = jdbc.queryForObject("select count(*) from chat_mensagens where grupo_id = ? and de_id <> ? and apagada = false and criado_em > ?",
                    Long.class, gid, eu.id(), leitura == null ? Timestamp.valueOf("1970-01-01 00:00:00") : leitura);
            return new ItemGrupo(gid, rs.getString("nome"), rs.getInt("n"), u.isEmpty() ? null : u.get(0), nl == null ? 0 : nl);
        }, eu.id(), eu.empresaId());
        return new Lista(itens, grupos);
    }

    // ---------- 1 a 1 ----------

    public ConversaPessoa pessoa(Long outroId) {
        UsuarioLogado eu = eu();
        Pessoa outro = outro(eu, outroId);
        jdbc.update("update chat_mensagens set lida_em = ? where empresa_id = ? and de_id = ? and para_id = ? and lida_em is null",
                Timestamp.valueOf(LocalDateTime.now()), eu.empresaId(), outroId, eu.id());
        List<Msg> msgs = jdbc.query("""
                select * from (select m.*, u.nome as de_nome from chat_mensagens m join usuarios u on u.id = m.de_id
                  where m.empresa_id = ? and m.grupo_id is null
                    and ((m.de_id = ? and m.para_id = ?) or (m.de_id = ? and m.para_id = ?))
                  order by m.criado_em desc, m.id desc limit 300) x order by criado_em, id""",
                (rs, i) -> msg(rs), eu.empresaId(), eu.id(), outroId, outroId, eu.id());
        return new ConversaPessoa(outro, msgs);
    }

    public Msg enviarPessoa(Long outroId, String texto) {
        UsuarioLogado eu = eu();
        outro(eu, outroId);
        String t = texto(texto);
        Long id = inserir(eu, outroId, null, t);
        push.enviar(outroId, new PushService.Aviso(eu.nome() + " (equipe)", corta(t), "#/conversas/pessoa/" + eu.id(), "chat-p" + eu.id()));
        return new Msg(id, eu.id(), eu.nome(), t, false, LocalDateTime.now(), false);
    }

    private Pessoa outro(UsuarioLogado eu, Long outroId) {
        if (outroId == null || outroId.equals(eu.id())) throw NegocioException.naoEncontrado("Pessoa");
        List<Pessoa> p = jdbc.query("select id, nome, papel from usuarios where id = ? and empresa_id = ?", (rs, i) -> pessoa(rs), outroId, eu.empresaId());
        if (p.isEmpty()) throw NegocioException.naoEncontrado("Pessoa");
        return p.get(0);
    }

    // ---------- grupos ----------

    public ConversaGrupo grupo(Long grupoId) {
        UsuarioLogado eu = eu();
        Map<String, Object> g = grupoDoUsuario(eu, grupoId);
        jdbc.update("update chat_membros set ultima_leitura = ? where grupo_id = ? and usuario_id = ?",
                Timestamp.valueOf(LocalDateTime.now()), grupoId, eu.id());
        List<Pessoa> membros = jdbc.query("""
                select u.id, u.nome, u.papel from chat_membros m join usuarios u on u.id = m.usuario_id
                where m.grupo_id = ? order by lower(u.nome)""", (rs, i) -> pessoa(rs), grupoId);
        List<Msg> msgs = jdbc.query("""
                select * from (select m.*, u.nome as de_nome from chat_mensagens m join usuarios u on u.id = m.de_id
                  where m.grupo_id = ? order by m.criado_em desc, m.id desc limit 300) x order by criado_em, id""",
                (rs, i) -> msg(rs), grupoId);
        long criador = ((Number) g.get("criado_por_id")).longValue();
        return new ConversaGrupo(grupoId, (String) g.get("nome"), criador, membros, msgs, criador == eu.id() || eu.papel() == Papel.ADMIN);
    }

    public Msg enviarGrupo(Long grupoId, String texto) {
        UsuarioLogado eu = eu();
        Map<String, Object> g = grupoDoUsuario(eu, grupoId);
        String t = texto(texto);
        Long id = inserir(eu, null, grupoId, t);
        jdbc.update("update chat_membros set ultima_leitura = ? where grupo_id = ? and usuario_id = ?",
                Timestamp.valueOf(LocalDateTime.now()), grupoId, eu.id());
        for (Long u : jdbc.queryForList("select usuario_id from chat_membros where grupo_id = ? and usuario_id <> ?", Long.class, grupoId, eu.id())) {
            push.enviar(u, new PushService.Aviso(g.get("nome") + " · " + eu.nome(), corta(t), "#/conversas/grupo/" + grupoId, "chat-g" + grupoId));
        }
        return new Msg(id, eu.id(), eu.nome(), t, false, LocalDateTime.now(), false);
    }

    public Long criarGrupo(GrupoReq r) {
        UsuarioLogado eu = eu();
        String nome = nomeGrupo(r);
        Set<Long> membros = membrosValidos(eu, r.membros());
        membros.add(eu.id());
        if (membros.size() < 2) throw invalido("Escolha pelo menos uma pessoa para o grupo.");
        jdbc.update("insert into chat_grupos (empresa_id, nome, criado_por_id, criado_em) values (?,?,?,?)",
                eu.empresaId(), nome, eu.id(), Timestamp.valueOf(LocalDateTime.now()));
        Long id = jdbc.queryForObject("select max(id) from chat_grupos where empresa_id = ? and criado_por_id = ?", Long.class, eu.empresaId(), eu.id());
        for (Long m : membros) jdbc.update("insert into chat_membros (grupo_id, usuario_id) values (?,?)", id, m);
        return id;
    }

    /** Renomear e trocar membros: quem criou o grupo ou administrador. */
    public void editarGrupo(Long grupoId, GrupoReq r) {
        UsuarioLogado eu = eu();
        Map<String, Object> g = grupoDaEmpresa(eu, grupoId);
        if (((Number) g.get("criado_por_id")).longValue() != eu.id() && eu.papel() != Papel.ADMIN) {
            throw new NegocioException(HttpStatus.FORBIDDEN, "Só quem criou o grupo (ou o administrador) muda o grupo.");
        }
        jdbc.update("update chat_grupos set nome = ? where id = ?", nomeGrupo(r), grupoId);
        Set<Long> novos = membrosValidos(eu, r.membros());
        novos.add(((Number) g.get("criado_por_id")).longValue());
        List<Long> atuais = jdbc.queryForList("select usuario_id from chat_membros where grupo_id = ?", Long.class, grupoId);
        for (Long a : atuais) if (!novos.contains(a)) jdbc.update("delete from chat_membros where grupo_id = ? and usuario_id = ?", grupoId, a);
        for (Long n : novos) if (!atuais.contains(n)) jdbc.update("insert into chat_membros (grupo_id, usuario_id) values (?,?)", grupoId, n);
    }

    public void sairGrupo(Long grupoId) {
        UsuarioLogado eu = eu();
        grupoDoUsuario(eu, grupoId);
        jdbc.update("delete from chat_membros where grupo_id = ? and usuario_id = ?", grupoId, eu.id());
    }

    private Map<String, Object> grupoDaEmpresa(UsuarioLogado eu, Long grupoId) {
        List<Map<String, Object>> g = jdbc.queryForList("select * from chat_grupos where id = ? and empresa_id = ?", grupoId, eu.empresaId());
        if (g.isEmpty()) throw NegocioException.naoEncontrado("Grupo");
        return g.get(0);
    }

    private Map<String, Object> grupoDoUsuario(UsuarioLogado eu, Long grupoId) {
        Map<String, Object> g = grupoDaEmpresa(eu, grupoId);
        Integer n = jdbc.queryForObject("select count(*) from chat_membros where grupo_id = ? and usuario_id = ?", Integer.class, grupoId, eu.id());
        if (n == null || n == 0) throw NegocioException.naoEncontrado("Grupo");
        return g;
    }

    private Set<Long> membrosValidos(UsuarioLogado eu, List<Long> ids) {
        Set<Long> s = new LinkedHashSet<>();
        if (ids == null) return s;
        for (Long id : ids) {
            if (id == null) continue;
            Integer n = jdbc.queryForObject("select count(*) from usuarios where id = ? and empresa_id = ? and ativo = true", Integer.class, id, eu.empresaId());
            if (n == null || n == 0) throw invalido("Pessoa inválida no grupo.");
            s.add(id);
        }
        if (s.size() > 100) throw invalido("No máximo 100 pessoas por grupo.");
        return s;
    }

    private static String nomeGrupo(GrupoReq r) {
        String n = r == null || r.nome() == null ? "" : r.nome().trim();
        if (n.isEmpty()) throw invalido("Dê um nome ao grupo.");
        return n.length() > 80 ? n.substring(0, 80) : n;
    }

    // ---------- comum ----------

    /** Apaga a própria mensagem (fica "mensagem apagada" para todos). */
    public void apagar(Long id) {
        UsuarioLogado eu = eu();
        int n = jdbc.update("update chat_mensagens set apagada = true where id = ? and empresa_id = ? and de_id = ?", id, eu.empresaId(), eu.id());
        if (n == 0) throw NegocioException.naoEncontrado("Mensagem");
    }

    /** Não lidas para o sino: [tipo, id, nome, texto, quando]. */
    @Transactional(readOnly = true)
    public List<Object[]> naoLidasParaSino() {
        UsuarioLogado eu = UsuarioLogado.atual();
        List<Object[]> l = new ArrayList<>();
        jdbc.query("""
                select m.de_id, u.nome, m.texto, m.criado_em, m.id from chat_mensagens m join usuarios u on u.id = m.de_id
                where m.empresa_id = ? and m.para_id = ? and m.lida_em is null and m.apagada = false order by m.criado_em desc""", rs -> {
            l.add(new Object[]{"pessoa", rs.getLong(1), rs.getString(2), rs.getString(3), rs.getTimestamp(4).toLocalDateTime(), rs.getLong(5)});
        }, eu.empresaId(), eu.id());
        jdbc.query("""
                select g.id, g.nome, m.texto, m.criado_em, m.id, u.nome from chat_mensagens m
                join chat_grupos g on g.id = m.grupo_id join chat_membros b on b.grupo_id = g.id and b.usuario_id = ?
                join usuarios u on u.id = m.de_id
                where g.empresa_id = ? and m.de_id <> ? and m.apagada = false
                  and m.criado_em > coalesce(b.ultima_leitura, timestamp '1970-01-01 00:00:00') order by m.criado_em desc""", rs -> {
            l.add(new Object[]{"grupo", rs.getLong(1), rs.getString(2), rs.getString(6) + ": " + rs.getString(3), rs.getTimestamp(4).toLocalDateTime(), rs.getLong(5)});
        }, eu.id(), eu.empresaId(), eu.id());
        return l;
    }

    private Long inserir(UsuarioLogado eu, Long para, Long grupo, String texto) {
        org.springframework.jdbc.support.GeneratedKeyHolder k = new org.springframework.jdbc.support.GeneratedKeyHolder();
        jdbc.update(c -> {
            var ps = c.prepareStatement("insert into chat_mensagens (empresa_id, de_id, para_id, grupo_id, texto, criado_em) values (?,?,?,?,?,?)",
                    new String[]{"id"});
            ps.setLong(1, eu.empresaId());
            ps.setLong(2, eu.id());
            if (para == null) ps.setNull(3, java.sql.Types.BIGINT); else ps.setLong(3, para);
            if (grupo == null) ps.setNull(4, java.sql.Types.BIGINT); else ps.setLong(4, grupo);
            ps.setString(5, texto);
            ps.setTimestamp(6, Timestamp.valueOf(LocalDateTime.now()));
            return ps;
        }, k);
        return k.getKey() == null ? null : k.getKey().longValue();
    }

    private static String texto(String t) {
        String s = t == null ? "" : t.strip();
        if (s.isEmpty()) throw invalido("Escreva a mensagem.");
        if (s.length() > 4000) throw invalido("Mensagem muito longa (máximo 4.000 caracteres).");
        return s;
    }

    private static String corta(String s) {
        return s == null ? null : (s.length() > 120 ? s.substring(0, 120) + "…" : s);
    }

    private static NegocioException invalido(String m) {
        return new NegocioException(HttpStatus.BAD_REQUEST, m);
    }
}
