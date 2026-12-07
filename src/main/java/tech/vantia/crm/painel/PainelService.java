package tech.vantia.crm.painel;

import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import tech.vantia.crm.atividade.Atividade;
import tech.vantia.crm.atividade.AtividadeDto;
import tech.vantia.crm.atividade.AtividadeRepository;
import tech.vantia.crm.auth.Acesso;
import tech.vantia.crm.comum.NegocioException;
import tech.vantia.crm.comum.Ref;
import tech.vantia.crm.funil.EtapaRepository;
import tech.vantia.crm.oportunidade.Oportunidade;
import tech.vantia.crm.oportunidade.OportunidadeRepository;
import tech.vantia.crm.usuario.UsuarioRepository;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.*;
import java.util.stream.Collectors;

/** Números do painel (início) e dos relatórios. Vendedor vê só os próprios números. */
@Service
@Transactional(readOnly = true)
public class PainelService {

    public record PorEtapa(Ref etapa, int probabilidade, long quantidade, BigDecimal valor) { }

    public record Painel(long abertas, BigDecimal valorAberto, BigDecimal valorPonderado,
                         long ganhasMes, BigDecimal valorGanhoMes, long perdidasMes, Integer conversaoMes,
                         long atividadesAtrasadas, long paradas, List<PorEtapa> porEtapa,
                         List<AtividadeDto> minhasProximas) { }

    public record LinhaVendedor(Ref vendedor, long criadas, long ganhas, BigDecimal valorGanho, long perdidas,
                                Integer conversao, BigDecimal ticketMedio, long atividades, long ligacoes) { }

    public record MotivoPerda(String motivo, long quantidade, BigDecimal valor) { }

    /** Um trecho do período (dia, semana ou mês) para o gráfico de evolução. */
    public record Ponto(LocalDate inicio, long criadas, long ganhas, long perdidas, BigDecimal valorGanho) { }

    /**
     * porOrigem/porProduto/porTipo usam a mesma linha do vendedor (sem id; atividades ficam em 0,
     * porque atividade não tem origem nem produto). agrupamento = DIA, SEMANA ou MES.
     */
    public record Relatorio(LocalDate de, LocalDate ate, List<LinhaVendedor> vendedores, LinhaVendedor total,
                            List<MotivoPerda> motivosPerda, List<LinhaVendedor> porOrigem,
                            List<LinhaVendedor> porProduto, List<LinhaVendedor> porTipo,
                            String agrupamento, List<Ponto> evolucao) { }

    /** Oportunidade sem mudar de etapa há este tanto de dias conta como "parada". */
    static final int DIAS_PARADA = 14;

    private final OportunidadeRepository oportunidades;
    private final AtividadeRepository atividades;
    private final EtapaRepository etapas;
    private final UsuarioRepository usuarios;

    public PainelService(OportunidadeRepository oportunidades, AtividadeRepository atividades,
                         EtapaRepository etapas, UsuarioRepository usuarios) {
        this.oportunidades = oportunidades;
        this.atividades = atividades;
        this.etapas = etapas;
        this.usuarios = usuarios;
    }

    public Painel painel() {
        Acesso.Escopo resp = Acesso.Escopo.visivel();
        LocalDateTime agora = LocalDateTime.now();
        LocalDateTime iniMes = LocalDate.now().withDayOfMonth(1).atStartOfDay();
        LocalDateTime fimMes = iniMes.plusMonths(1);

        List<Oportunidade> abertas = oportunidades.abertas(resp.todos(), resp.ids());
        Map<Long, List<Oportunidade>> porEtapa = abertas.stream().collect(Collectors.groupingBy(o -> o.getEtapa().getId()));
        BigDecimal valorAberto = soma(abertas);
        BigDecimal ponderado = abertas.stream()
                .map(o -> o.getValor().multiply(BigDecimal.valueOf(o.getEtapa().getProbabilidade())).divide(BigDecimal.valueOf(100), 2, RoundingMode.HALF_UP))
                .reduce(BigDecimal.ZERO, BigDecimal::add);
        long paradas = abertas.stream().filter(o -> o.getEtapaDesde().isBefore(agora.minusDays(DIAS_PARADA))).count();

        List<Oportunidade> fechadas = oportunidades.fechadasNoPeriodo(
                EnumSet.of(Oportunidade.Status.GANHA, Oportunidade.Status.PERDIDA), iniMes, fimMes, resp.todos(), resp.ids());
        List<Oportunidade> ganhas = fechadas.stream().filter(o -> o.getStatus() == Oportunidade.Status.GANHA).toList();
        long perdidas = fechadas.size() - ganhas.size();

        List<PorEtapa> etapasDto = etapas.emOrdem().stream().map(e -> {
            List<Oportunidade> ops = porEtapa.getOrDefault(e.getId(), List.of());
            return new PorEtapa(Ref.de(e), e.getProbabilidade(), ops.size(), soma(ops));
        }).toList();

        // "Minhas próximas" é sempre do usuário logado, mesmo para gestor.
        List<AtividadeDto> proximas = atividades.pendentesEntre(LocalDateTime.of(1970, 1, 1, 0, 0),
                        LocalDateTime.of(9999, 1, 1, 0, 0), false, java.util.List.of(Acesso.eu().id()), org.springframework.data.domain.PageRequest.of(0, 8))
                .map(AtividadeDto::de).getContent();

        return new Painel(abertas.size(), valorAberto, ponderado, ganhas.size(), soma(ganhas), perdidas,
                percentual(ganhas.size(), fechadas.size()), atividades.contarAtrasadas(agora, resp.todos(), resp.ids()), paradas,
                etapasDto, proximas);
    }

    /** Relatório por vendedor no período [de, ate] (datas inclusivas). Só gestor e administrador. */
    public Relatorio relatorio(LocalDate de, LocalDate ate) {
        Acesso.exigirGestao();
        if (de == null || ate == null) throw new NegocioException(HttpStatus.BAD_REQUEST, "Informe o período.");
        if (ate.isBefore(de)) throw new NegocioException(HttpStatus.BAD_REQUEST, "A data final é antes da inicial.");
        if (de.plusYears(2).isBefore(ate)) throw new NegocioException(HttpStatus.BAD_REQUEST, "Período máximo: 2 anos.");
        LocalDateTime ini = de.atStartOfDay();
        LocalDateTime fim = ate.plusDays(1).atStartOfDay();

        Acesso.Escopo vis = Acesso.Escopo.visivel();
        List<Oportunidade> criadas = oportunidades.criadasNoPeriodo(ini, fim, vis.todos(), vis.ids());
        List<Oportunidade> fechadas = oportunidades.fechadasNoPeriodo(
                EnumSet.of(Oportunidade.Status.GANHA, Oportunidade.Status.PERDIDA), ini, fim, vis.todos(), vis.ids());
        List<Atividade> feitas = atividades.concluidasNoPeriodo(ini, fim, vis.todos(), vis.ids());

        Map<Long, Ref> nomes = new LinkedHashMap<>();
        usuarios.findAllByOrderByNomeAsc().stream().filter(u -> u.isAtivo() && vis.inclui(u.getId())).forEach(u -> nomes.put(u.getId(), Ref.de(u)));
        criadas.forEach(o -> nomes.putIfAbsent(o.getResponsavel().getId(), Ref.de(o.getResponsavel())));
        fechadas.forEach(o -> nomes.putIfAbsent(o.getResponsavel().getId(), Ref.de(o.getResponsavel())));
        feitas.forEach(a -> nomes.putIfAbsent(a.getResponsavel().getId(), Ref.de(a.getResponsavel())));

        List<LinhaVendedor> linhas = nomes.values().stream()
                .map(v -> linha(v, filtrar(criadas, v.id()), filtrar(fechadas, v.id()),
                        feitas.stream().filter(a -> a.getResponsavel().getId().equals(v.id())).toList()))
                .sorted(Comparator.comparing(LinhaVendedor::valorGanho).reversed().thenComparing(l -> l.vendedor().nome()))
                .toList();
        LinhaVendedor total = linha(new Ref(null, "Total"), criadas, fechadas, feitas);

        List<MotivoPerda> motivos = fechadas.stream()
                .filter(o -> o.getStatus() == Oportunidade.Status.PERDIDA)
                .collect(Collectors.groupingBy(o -> o.getMotivoPerda() == null ? "(sem motivo)" : o.getMotivoPerda().trim()))
                .entrySet().stream()
                .map(e -> new MotivoPerda(e.getKey(), e.getValue().size(), soma(e.getValue())))
                .sorted(Comparator.comparingLong(MotivoPerda::quantidade).reversed())
                .toList();

        String agrupamento = de.plusDays(31).isAfter(ate) ? "DIA" : de.plusDays(183).isAfter(ate) ? "SEMANA" : "MES";
        return new Relatorio(de, ate, linhas, total, motivos,
                porGrupo(criadas, fechadas, Oportunidade::getOrigem),
                porGrupo(criadas, fechadas, Oportunidade::getProduto),
                porGrupo(criadas, fechadas, Oportunidade::getTipo),
                agrupamento, evolucao(de, ate, agrupamento, criadas, fechadas));
    }

    /** Mesmos números do vendedor, agrupados por um texto da oportunidade (origem, produto, tipo). */
    private static List<LinhaVendedor> porGrupo(List<Oportunidade> criadas, List<Oportunidade> fechadas,
                                                java.util.function.Function<Oportunidade, String> campo) {
        java.util.function.Function<Oportunidade, String> chave = o -> {
            String v = campo.apply(o);
            return v == null || v.isBlank() ? "(não informado)" : v.trim();
        };
        Map<String, List<Oportunidade>> c = criadas.stream().collect(Collectors.groupingBy(chave));
        Map<String, List<Oportunidade>> f = fechadas.stream().collect(Collectors.groupingBy(chave));
        Set<String> nomes = new TreeSet<>(c.keySet());
        nomes.addAll(f.keySet());
        return nomes.stream()
                .map(n -> linha(new Ref(null, n), c.getOrDefault(n, List.of()), f.getOrDefault(n, List.of()), List.of()))
                .sorted(Comparator.comparing(LinhaVendedor::valorGanho).reversed().thenComparing(l -> l.vendedor().nome()))
                .toList();
    }

    private static LocalDate inicioDoTrecho(LocalDate d, String agrupamento) {
        return switch (agrupamento) {
            case "SEMANA" -> d.with(java.time.temporal.TemporalAdjusters.previousOrSame(java.time.DayOfWeek.MONDAY));
            case "MES" -> d.withDayOfMonth(1);
            default -> d;
        };
    }

    private static LocalDate proximoTrecho(LocalDate d, String agrupamento) {
        return switch (agrupamento) {
            case "SEMANA" -> d.plusWeeks(1);
            case "MES" -> d.plusMonths(1);
            default -> d.plusDays(1);
        };
    }

    /** Criadas contam na data de criação; ganhas e perdidas, na data do fechamento. Trechos vazios entram com zero. */
    private static List<Ponto> evolucao(LocalDate de, LocalDate ate, String agrupamento,
                                        List<Oportunidade> criadas, List<Oportunidade> fechadas) {
        Map<LocalDate, List<Oportunidade>> c = criadas.stream()
                .collect(Collectors.groupingBy(o -> inicioDoTrecho(o.getCriadoEm().toLocalDate(), agrupamento)));
        Map<LocalDate, List<Oportunidade>> f = fechadas.stream()
                .collect(Collectors.groupingBy(o -> inicioDoTrecho(o.getFechadaEm().toLocalDate(), agrupamento)));
        List<Ponto> pontos = new ArrayList<>();
        for (LocalDate d = inicioDoTrecho(de, agrupamento); !d.isAfter(ate); d = proximoTrecho(d, agrupamento)) {
            List<Oportunidade> fech = f.getOrDefault(d, List.of());
            List<Oportunidade> ganhas = fech.stream().filter(o -> o.getStatus() == Oportunidade.Status.GANHA).toList();
            pontos.add(new Ponto(d, c.getOrDefault(d, List.of()).size(), ganhas.size(), fech.size() - ganhas.size(), soma(ganhas)));
        }
        return pontos;
    }

    private static List<Oportunidade> filtrar(List<Oportunidade> ops, Long responsavelId) {
        return ops.stream().filter(o -> o.getResponsavel().getId().equals(responsavelId)).toList();
    }

    private static LinhaVendedor linha(Ref v, List<Oportunidade> criadas, List<Oportunidade> fechadas, List<Atividade> feitas) {
        List<Oportunidade> ganhas = fechadas.stream().filter(o -> o.getStatus() == Oportunidade.Status.GANHA).toList();
        long perdidas = fechadas.size() - ganhas.size();
        BigDecimal valorGanho = soma(ganhas);
        BigDecimal ticket = ganhas.isEmpty() ? BigDecimal.ZERO
                : valorGanho.divide(BigDecimal.valueOf(ganhas.size()), 2, RoundingMode.HALF_UP);
        long ligacoes = feitas.stream().filter(a -> a.getTipo() == Atividade.Tipo.LIGACAO).count();
        return new LinhaVendedor(v, criadas.size(), ganhas.size(), valorGanho, perdidas,
                percentual(ganhas.size(), fechadas.size()), ticket, feitas.size(), ligacoes);
    }

    private static BigDecimal soma(List<Oportunidade> ops) {
        return ops.stream().map(Oportunidade::getValor).reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    /** null quando não há base (nenhuma fechada): a tela mostra "—" em vez de 0%. */
    private static Integer percentual(long parte, long todo) {
        return todo == 0 ? null : (int) Math.round(100.0 * parte / todo);
    }
}
