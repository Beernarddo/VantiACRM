package tech.vantia.crm.plano;

import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import tech.vantia.crm.comum.NegocioException;

import java.math.BigDecimal;
import java.sql.Timestamp;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.*;
import java.util.concurrent.ConcurrentHashMap;

/**
 * Planos e o que cada conta pode usar (plano + extras, limite de usuários). SQL direto: é consultado
 * a cada requisição (com cache de 30 s) e alterado pelo Console Vantia, fora de qualquer empresa.
 */
@Service
public class PlanoService {

    public record Plano(Long id, String nome, String descricao, List<String> modulos, Integer maxUsuarios, boolean ativo, long contas,
                        BigDecimal precoMensal) { }

    public record PlanoReq(String nome, String descricao, List<String> modulos, Integer maxUsuarios, Boolean ativo, BigDecimal precoMensal) { }

    /** O que a conta tem: plano, módulos (plano + extras) e limite de usuários (null = sem limite). */
    /** testeAte = conta em teste grátis até essa data (null = pagante). */
    public record Liberado(Long planoId, String plano, Set<String> modulos, Set<String> extras, Integer maxUsuarios, LocalDate testeAte) {
        public boolean tem(Modulo m) { return modulos.contains(m.chave()); }
    }

    private record Cache(Liberado l, long ate) { }

    private final JdbcTemplate jdbc;
    private final Map<Long, Cache> cache = new ConcurrentHashMap<>();

    public PlanoService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public Liberado liberado(Long empresaId) {
        Cache c = cache.get(empresaId);
        if (c != null && c.ate() > System.currentTimeMillis()) return c.l();
        List<Liberado> l = jdbc.query("""
                select e.plano_id, e.modulos_extras, e.max_usuarios, e.teste_ate, p.nome, p.modulos, p.max_usuarios as plano_max
                from empresas e left join planos p on p.id = e.plano_id where e.id = ?""", (rs, i) -> {
            Set<String> extras = lista(rs.getString("modulos_extras"));
            Set<String> mods = new TreeSet<>(lista(rs.getString("modulos")));
            mods.addAll(extras);
            Integer max = (Integer) rs.getObject("max_usuarios");
            if (max == null) max = (Integer) rs.getObject("plano_max");
            java.sql.Date teste = rs.getDate("teste_ate");
            return new Liberado((Long) rs.getObject("plano_id"), rs.getString("nome"), mods, extras, max, teste == null ? null : teste.toLocalDate());
        }, empresaId);
        Liberado r = l.isEmpty() ? new Liberado(null, null, Set.of(), Set.of(), null, null) : l.get(0);
        cache.put(empresaId, new Cache(r, System.currentTimeMillis() + 30_000));
        return r;
    }

    public void esquecer(Long empresaId) {
        if (empresaId == null) cache.clear(); else cache.remove(empresaId);
    }

    /** Conta nova sem plano escolhido entra no primeiro plano ativo mais barato (Essencial). */
    public Long planoPadrao() {
        List<Long> ids = jdbc.queryForList("select id from planos where ativo = true and nome = 'Essencial'", Long.class);
        if (!ids.isEmpty()) return ids.get(0);
        ids = jdbc.queryForList("select id from planos where ativo = true order by id", Long.class);
        return ids.isEmpty() ? null : ids.get(0);
    }

    // ---------- planos (Console) ----------

    public List<Plano> planos() {
        return jdbc.query("""
                select p.*, (select count(*) from empresas e where e.plano_id = p.id) as contas
                from planos p order by p.ativo desc, p.nome""", (rs, i) -> new Plano(rs.getLong("id"), rs.getString("nome"),
                rs.getString("descricao"), ordenados(lista(rs.getString("modulos"))), (Integer) rs.getObject("max_usuarios"),
                rs.getBoolean("ativo"), rs.getLong("contas"), rs.getBigDecimal("preco_mensal")));
    }

    public Long criar(PlanoReq r) {
        validar(r);
        try {
            jdbc.update("insert into planos (nome, descricao, modulos, max_usuarios, ativo, preco_mensal, criado_em) values (?,?,?,?,?,?,?)",
                    r.nome().trim(), vazio(r.descricao()), String.join(",", modulos(r.modulos())), max(r.maxUsuarios()),
                    r.ativo() == null || r.ativo(), preco(r.precoMensal()), Timestamp.valueOf(LocalDateTime.now()));
        } catch (org.springframework.dao.DataIntegrityViolationException e) {
            throw new NegocioException(HttpStatus.CONFLICT, "Já existe um plano com esse nome.");
        }
        return jdbc.queryForObject("select id from planos where nome = ?", Long.class, r.nome().trim());
    }

    public void atualizar(Long id, PlanoReq r) {
        validar(r);
        int n;
        try {
            n = jdbc.update("update planos set nome = ?, descricao = ?, modulos = ?, max_usuarios = ?, ativo = ?, preco_mensal = ? where id = ?",
                    r.nome().trim(), vazio(r.descricao()), String.join(",", modulos(r.modulos())), max(r.maxUsuarios()),
                    r.ativo() == null || r.ativo(), preco(r.precoMensal()), id);
        } catch (org.springframework.dao.DataIntegrityViolationException e) {
            throw new NegocioException(HttpStatus.CONFLICT, "Já existe um plano com esse nome.");
        }
        if (n == 0) throw NegocioException.naoEncontrado("Plano");
        esquecer(null);
    }

    /** Plano, extras e limite de uma conta. */
    public void definirConta(Long empresaId, Long planoId, List<String> extras, Integer maxUsuarios) {
        if (planoId != null) {
            Integer n = jdbc.queryForObject("select count(*) from planos where id = ?", Integer.class, planoId);
            if (n == null || n == 0) throw NegocioException.naoEncontrado("Plano");
        }
        int n = jdbc.update("update empresas set plano_id = ?, modulos_extras = ?, max_usuarios = ? where id = ?",
                planoId, extras == null || extras.isEmpty() ? null : String.join(",", modulos(extras)), max(maxUsuarios), empresaId);
        if (n == 0) throw NegocioException.naoEncontrado("Conta");
        esquecer(empresaId);
    }

    // ---------- preço dos módulos vendidos como extra ----------

    public Map<String, BigDecimal> precosModulos() {
        Map<String, BigDecimal> m = new LinkedHashMap<>();
        jdbc.query("select modulo, preco_mensal from modulo_precos", rs -> { m.put(rs.getString(1), rs.getBigDecimal(2)); });
        return m;
    }

    /** preco null = sem preço definido (o extra não entra na receita). */
    public void definirPrecoModulo(String chave, BigDecimal preco) {
        if (Modulo.daChave(chave) == null) throw new NegocioException(HttpStatus.BAD_REQUEST, "Módulo desconhecido: " + chave);
        jdbc.update("delete from modulo_precos where modulo = ?", chave);
        BigDecimal p = preco(preco);
        if (p != null) jdbc.update("insert into modulo_precos (modulo, preco_mensal) values (?,?)", chave, p);
    }

    public static BigDecimal preco(BigDecimal p) {
        if (p == null) return null;
        if (p.signum() < 0 || p.compareTo(new BigDecimal("1000000")) >= 0) throw new NegocioException(HttpStatus.BAD_REQUEST, "Preço inválido.");
        return p.setScale(2, java.math.RoundingMode.HALF_UP);
    }

    private static void validar(PlanoReq r) {
        if (r == null || r.nome() == null || r.nome().isBlank()) throw new NegocioException(HttpStatus.BAD_REQUEST, "Dê um nome ao plano.");
        if (r.nome().trim().length() > 60) throw new NegocioException(HttpStatus.BAD_REQUEST, "Nome muito longo.");
    }

    private static List<String> modulos(List<String> l) {
        List<String> r = new ArrayList<>();
        if (l != null) for (String k : l) {
            if (Modulo.daChave(k) == null) throw new NegocioException(HttpStatus.BAD_REQUEST, "Módulo desconhecido: " + k);
            if (!r.contains(k)) r.add(k);
        }
        return ordenados(new LinkedHashSet<>(r));
    }

    private static Integer max(Integer m) {
        if (m != null && (m < 1 || m > 10000)) throw new NegocioException(HttpStatus.BAD_REQUEST, "Limite de usuários inválido.");
        return m;
    }

    private static List<String> ordenados(Collection<String> s) {
        List<String> r = new ArrayList<>();
        for (Modulo m : Modulo.values()) if (s.contains(m.chave())) r.add(m.chave());
        return r;
    }

    private static Set<String> lista(String csv) {
        Set<String> s = new LinkedHashSet<>();
        if (csv != null) for (String x : csv.split(",")) if (!x.isBlank()) s.add(x.trim());
        return s;
    }

    private static String vazio(String s) {
        return s == null || s.isBlank() ? null : (s.trim().length() > 300 ? s.trim().substring(0, 300) : s.trim());
    }
}
