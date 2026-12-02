package tech.vantia.crm.meta;

import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import tech.vantia.crm.auth.Acesso;
import tech.vantia.crm.comum.NegocioException;
import tech.vantia.crm.comum.Ref;
import tech.vantia.crm.oportunidade.Oportunidade;
import tech.vantia.crm.oportunidade.OportunidadeRepository;
import tech.vantia.crm.usuario.Papel;
import tech.vantia.crm.usuario.Usuario;
import tech.vantia.crm.usuario.UsuarioRepository;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.YearMonth;
import java.time.format.DateTimeParseException;
import java.util.*;

/**
 * Metas do mês e ranking (realizado x meta). Todos veem o ranking da empresa (como a disputa do
 * Nexo); gestor com time vê o próprio time. Só administrador e gestor definem metas.
 */
@Service
@Transactional
public class MetaService {

    public record MetaReq(@NotNull Long usuarioId,
                          @DecimalMin(value = "0", message = "Meta inválida.") BigDecimal metaValor,
                          @Min(value = 0, message = "Meta inválida.") Integer metaQuantidade) { }

    public record Linha(int posicao, Ref usuario, BigDecimal metaValor, Integer metaQuantidade, BigDecimal valorGanho,
                        long ganhas, Integer pctValor, Integer pctQuantidade) { }

    public record Ranking(String mes, List<Linha> linhas, BigDecimal metaTotal, BigDecimal ganhoTotal, Integer pctTotal,
                          boolean podeEditar) { }

    private final MetaRepository repo;
    private final UsuarioRepository usuarios;
    private final OportunidadeRepository oportunidades;

    public MetaService(MetaRepository repo, UsuarioRepository usuarios, OportunidadeRepository oportunidades) {
        this.repo = repo;
        this.usuarios = usuarios;
        this.oportunidades = oportunidades;
    }

    @Transactional(readOnly = true)
    public Ranking ranking(String mesTexto) {
        YearMonth mes = mes(mesTexto);
        List<Usuario> pessoas = pessoasDoRanking();
        Map<Long, Meta> metas = new HashMap<>();
        repo.doMes(mes.toString()).forEach(m -> metas.put(m.getUsuarioId(), m));
        List<Long> ids = pessoas.stream().map(Usuario::getId).toList();
        List<Oportunidade> ganhas = ids.isEmpty() ? List.of() : oportunidades.fechadasNoPeriodo(
                EnumSet.of(Oportunidade.Status.GANHA), mes.atDay(1).atStartOfDay(), mes.plusMonths(1).atDay(1).atStartOfDay(), false, ids);

        List<Linha> linhas = new ArrayList<>();
        BigDecimal metaTotal = BigDecimal.ZERO, ganhoTotal = BigDecimal.ZERO;
        for (Usuario u : pessoas) {
            Meta m = metas.get(u.getId());
            List<Oportunidade> dele = ganhas.stream().filter(o -> o.getResponsavel().getId().equals(u.getId())).toList();
            BigDecimal valor = dele.stream().map(Oportunidade::getValor).reduce(BigDecimal.ZERO, BigDecimal::add);
            BigDecimal metaValor = m == null ? null : m.getMetaValor();
            Integer metaQtd = m == null ? null : m.getMetaQuantidade();
            // Administrador só entra no ranking se também vende (tem meta ou venda no mês).
            if (u.getPapel() == Papel.ADMIN && m == null && dele.isEmpty()) continue;
            if (metaValor != null) metaTotal = metaTotal.add(metaValor);
            ganhoTotal = ganhoTotal.add(valor);
            linhas.add(new Linha(0, Ref.de(u), metaValor, metaQtd, valor, dele.size(), pct(valor, metaValor),
                    metaQtd == null || metaQtd == 0 ? null : (int) Math.round(100.0 * dele.size() / metaQtd)));
        }
        // Ranking: primeiro quem vendeu; entre eles, quem tem meta pelo % atingido, depois pelo valor ganho.
        linhas.sort(Comparator.comparing((Linha l) -> l.valorGanho().signum() > 0 ? 0 : 1)
                .thenComparing(l -> l.pctValor() == null ? 1 : 0)
                .thenComparing(l -> l.pctValor() == null ? 0 : -l.pctValor())
                .thenComparing(l -> l.valorGanho().negate())
                .thenComparing(l -> l.usuario().nome()));
        List<Linha> numeradas = new ArrayList<>();
        for (int i = 0; i < linhas.size(); i++) {
            Linha l = linhas.get(i);
            numeradas.add(new Linha(i + 1, l.usuario(), l.metaValor(), l.metaQuantidade(), l.valorGanho(), l.ganhas(), l.pctValor(), l.pctQuantidade()));
        }
        return new Ranking(mes.toString(), numeradas, metaTotal, ganhoTotal, pct(ganhoTotal, metaTotal), Acesso.eu().papel() != Papel.VENDEDOR);
    }

    /** Grava as metas do mês (só quem veio na lista é alterado; meta vazia apaga). */
    public Ranking definir(String mesTexto, List<MetaReq> lista) {
        Acesso.exigirGestao();
        YearMonth mes = mes(mesTexto);
        Set<Long> permitidos = new HashSet<>(pessoasDoRanking().stream().map(Usuario::getId).toList());
        Map<Long, Meta> atuais = new HashMap<>();
        repo.doMes(mes.toString()).forEach(m -> atuais.put(m.getUsuarioId(), m));
        for (MetaReq r : lista) {
            if ((r.metaValor() != null && r.metaValor().signum() < 0) || (r.metaQuantidade() != null && r.metaQuantidade() < 0))
                throw new NegocioException(HttpStatus.BAD_REQUEST, "Meta inválida.");
            if (r.usuarioId() == null || !permitidos.contains(r.usuarioId())) throw new NegocioException(HttpStatus.BAD_REQUEST, "Pessoa fora da sua equipe.");
            boolean vazia = (r.metaValor() == null || r.metaValor().signum() == 0) && (r.metaQuantidade() == null || r.metaQuantidade() == 0);
            Meta m = atuais.get(r.usuarioId());
            if (vazia) { if (m != null) repo.delete(m); continue; }
            if (m == null) m = repo.save(new Meta(r.usuarioId(), mes.toString()));
            m.setMetaValor(r.metaValor());
            m.setMetaQuantidade(r.metaQuantidade());
        }
        repo.flush();
        return ranking(mesTexto);
    }

    /** Quem pode entrar no ranking: usuários ativos, no escopo do gestor com time. */
    private List<Usuario> pessoasDoRanking() {
        List<Long> visiveis = Acesso.eu().papel() == Papel.GESTOR ? Acesso.idsVisiveis() : null;
        return usuarios.findAllByOrderByNomeAsc().stream()
                .filter(Usuario::isAtivo)
                .filter(u -> visiveis == null || visiveis.contains(u.getId()))
                .toList();
    }

    private static Integer pct(BigDecimal valor, BigDecimal meta) {
        if (meta == null || meta.signum() == 0) return null;
        return valor.multiply(BigDecimal.valueOf(100)).divide(meta, 0, RoundingMode.HALF_UP).intValue();
    }

    private static YearMonth mes(String texto) {
        if (texto == null || texto.isBlank()) return YearMonth.now();
        try { return YearMonth.parse(texto); }
        catch (DateTimeParseException e) { throw new NegocioException(HttpStatus.BAD_REQUEST, "Mês inválido (use AAAA-MM)."); }
    }
}
