package tech.vantia.crm.previsao;

import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import tech.vantia.crm.auth.Acesso;
import tech.vantia.crm.comum.NegocioException;
import tech.vantia.crm.comum.Ref;
import tech.vantia.crm.meta.Meta;
import tech.vantia.crm.meta.MetaRepository;
import tech.vantia.crm.oportunidade.Oportunidade;
import tech.vantia.crm.oportunidade.OportunidadeDto;
import tech.vantia.crm.oportunidade.OportunidadeRepository;
import tech.vantia.crm.usuario.Papel;
import tech.vantia.crm.usuario.Usuario;
import tech.vantia.crm.usuario.UsuarioRepository;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.YearMonth;
import java.time.format.DateTimeParseException;
import java.util.*;

/**
 * Previsão de vendas do mês (forecast), por vendedor: ganho no mês + oportunidades abertas com
 * previsão de fechamento no mês, separadas pela categoria que o vendedor dá (Compromisso, Melhor
 * caso, Pipeline; "Fora da previsão" não conta). Previsão = ganho + compromisso. O gestor pode
 * ajustar o número de cada vendedor ("acredito em X"), e o ajuste substitui o calculado no total.
 * No mês corrente, as abertas com previsão vencida entram (ainda são esperadas agora).
 */
@Service
@Transactional
public class PrevisaoService {

    public record Linha(Ref vendedor, BigDecimal meta, BigDecimal ganho, BigDecimal compromisso, BigDecimal melhorCaso,
                        BigDecimal pipeline, BigDecimal previsao, BigDecimal ajuste, String observacaoAjuste,
                        Ref ajustadoPor, BigDecimal previsaoFinal, Integer pctMeta, long abertas) { }

    public record Previsao(String mes, List<Linha> vendedores, Linha total, List<OportunidadeDto> oportunidades,
                           long semPrevisao, boolean podeAjustar) { }

    public record AjusteReq(BigDecimal valor, String observacao) { }

    private final OportunidadeRepository oportunidades;
    private final MetaRepository metas;
    private final AjustePrevisaoRepository ajustes;
    private final UsuarioRepository usuarios;

    public PrevisaoService(OportunidadeRepository oportunidades, MetaRepository metas, AjustePrevisaoRepository ajustes,
                           UsuarioRepository usuarios) {
        this.oportunidades = oportunidades;
        this.metas = metas;
        this.ajustes = ajustes;
        this.usuarios = usuarios;
    }

    @Transactional(readOnly = true)
    public Previsao calcular(String mesTexto, Long responsavelId) {
        YearMonth mes = mes(mesTexto);
        Acesso.Escopo resp = Acesso.Escopo.comFiltro(responsavelId);
        LocalDate de = mes.atDay(1), ate = mes.atEndOfMonth();
        boolean corrente = mes.equals(YearMonth.now());
        List<Oportunidade> abertas = oportunidades.abertasComPrevisao(de, ate, corrente, resp.todos(), resp.ids());
        List<Oportunidade> ganhas = oportunidades.ganhasEntre(de.atStartOfDay(), ate.plusDays(1).atStartOfDay(), resp.todos(), resp.ids());
        Map<Long, Meta> metaPor = new HashMap<>();
        metas.doMes(mes.toString()).forEach(m -> metaPor.put(m.getUsuarioId(), m));
        Map<Long, AjustePrevisao> ajustePor = new HashMap<>();
        ajustes.doMes(mes.toString()).forEach(a -> ajustePor.put(a.getUsuarioId(), a));

        // Quem aparece: vendedores e gestores ativos no escopo; admin só se tiver número no mês.
        Map<Long, Usuario> todos = new HashMap<>();
        usuarios.findAllByOrderByNomeAsc().forEach(u -> todos.put(u.getId(), u));
        Set<Long> comDados = new HashSet<>();
        abertas.forEach(o -> comDados.add(o.getResponsavel().getId()));
        ganhas.forEach(o -> comDados.add(o.getResponsavel().getId()));
        comDados.addAll(metaPor.keySet());
        comDados.addAll(ajustePor.keySet());
        List<Usuario> pessoas = todos.values().stream()
                .filter(u -> resp.inclui(u.getId()))
                .filter(u -> comDados.contains(u.getId()) || (u.isAtivo() && u.getPapel() != Papel.ADMIN))
                .sorted(Comparator.comparing(Usuario::getNome, String.CASE_INSENSITIVE_ORDER)).toList();

        List<Linha> linhas = new ArrayList<>();
        for (Usuario u : pessoas) {
            BigDecimal ganho = soma(ganhas, u.getId(), null);
            BigDecimal comp = soma(abertas, u.getId(), Oportunidade.Categoria.COMPROMISSO);
            BigDecimal melhor = soma(abertas, u.getId(), Oportunidade.Categoria.MELHOR_CASO);
            BigDecimal pipe = soma(abertas, u.getId(), Oportunidade.Categoria.PIPELINE);
            long qtd = abertas.stream().filter(o -> o.getResponsavel().getId().equals(u.getId())
                    && o.getCategoria() != Oportunidade.Categoria.OMITIDA).count();
            BigDecimal previsao = ganho.add(comp);
            AjustePrevisao aj = ajustePor.get(u.getId());
            BigDecimal fim = aj == null ? previsao : aj.getValor();
            Meta m = metaPor.get(u.getId());
            BigDecimal meta = m == null ? null : m.getMetaValor();
            linhas.add(new Linha(new Ref(u.getId(), u.getNome()), meta, ganho, comp, melhor, pipe, previsao,
                    aj == null ? null : aj.getValor(), aj == null ? null : aj.getObservacao(),
                    aj == null ? null : ref(todos.get(aj.getAjustadoPorId())), fim, pct(fim, meta), qtd));
        }
        BigDecimal metaTotal = linhas.stream().map(Linha::meta).filter(Objects::nonNull).reduce(BigDecimal.ZERO, BigDecimal::add);
        BigDecimal fimTotal = somar(linhas, Linha::previsaoFinal);
        Linha total = new Linha(null, metaTotal.signum() == 0 ? null : metaTotal, somar(linhas, Linha::ganho), somar(linhas, Linha::compromisso),
                somar(linhas, Linha::melhorCaso), somar(linhas, Linha::pipeline), somar(linhas, Linha::previsao), null, null, null,
                fimTotal, pct(fimTotal, metaTotal.signum() == 0 ? null : metaTotal), linhas.stream().mapToLong(Linha::abertas).sum());

        List<OportunidadeDto> lista = abertas.stream().map(OportunidadeDto::de).toList();
        return new Previsao(mes.toString(), linhas, total, lista, oportunidades.abertasSemPrevisao(resp.todos(), resp.ids()), Acesso.veTudo());
    }

    /** Ajuste do gestor para um vendedor no mês. valor null = volta ao calculado. */
    public void ajustar(String mesTexto, Long usuarioId, AjusteReq r) {
        Acesso.exigirGestao();
        YearMonth mes = mes(mesTexto);
        Usuario u = usuarios.buscar(usuarioId).orElseThrow(() -> NegocioException.naoEncontrado("Usuário"));
        if (!Acesso.Escopo.visivel().inclui(u.getId())) throw NegocioException.naoEncontrado("Usuário");
        Optional<AjustePrevisao> atual = ajustes.de(mes.toString(), usuarioId);
        if (r == null || r.valor() == null) {
            atual.ifPresent(ajustes::delete);
            return;
        }
        if (r.valor().signum() < 0) throw new NegocioException(HttpStatus.BAD_REQUEST, "O ajuste não pode ser negativo.");
        String obs = r.observacao() == null || r.observacao().isBlank() ? null : r.observacao().trim();
        if (obs != null && obs.length() > 300) obs = obs.substring(0, 300);
        AjustePrevisao a = atual.orElseGet(() -> new AjustePrevisao(mes.toString(), usuarioId));
        a.ajustar(r.valor(), obs, Acesso.eu().id());
        ajustes.save(a);
    }

    private static YearMonth mes(String texto) {
        if (texto == null || texto.isBlank()) return YearMonth.now();
        try {
            return YearMonth.parse(texto.trim());
        } catch (DateTimeParseException e) {
            throw new NegocioException(HttpStatus.BAD_REQUEST, "Mês inválido (use AAAA-MM).");
        }
    }

    private static BigDecimal soma(List<Oportunidade> ops, Long usuarioId, Oportunidade.Categoria cat) {
        return ops.stream().filter(o -> o.getResponsavel().getId().equals(usuarioId))
                .filter(o -> cat == null || o.getCategoria() == cat)
                .map(Oportunidade::getValor).reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    private static BigDecimal somar(List<Linha> l, java.util.function.Function<Linha, BigDecimal> f) {
        return l.stream().map(f).filter(Objects::nonNull).reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    private static Integer pct(BigDecimal v, BigDecimal meta) {
        if (meta == null || meta.signum() == 0) return null;
        return v.multiply(BigDecimal.valueOf(100)).divide(meta, 0, java.math.RoundingMode.HALF_UP).intValue();
    }

    private static Ref ref(Usuario u) { return u == null ? null : new Ref(u.getId(), u.getNome()); }

}
