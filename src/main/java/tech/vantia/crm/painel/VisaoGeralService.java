package tech.vantia.crm.painel;

import org.springframework.data.domain.PageRequest;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import tech.vantia.crm.atividade.Atividade;
import tech.vantia.crm.atividade.AtividadeRepository;
import tech.vantia.crm.auth.Acesso;
import tech.vantia.crm.comum.NegocioException;
import tech.vantia.crm.comum.Ref;
import tech.vantia.crm.funil.EtapaRepository;
import tech.vantia.crm.oportunidade.Oportunidade;
import tech.vantia.crm.oportunidade.OportunidadeRepository;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.*;
import java.util.function.Function;
import java.util.stream.Collectors;

/**
 * Visão Geral (como a do Nexo): atividades e oportunidades num período, com filtro de
 * responsável. Vendedor vê só os próprios números.
 */
@Service
@Transactional(readOnly = true)
public class VisaoGeralService {

    public record Contagem(String chave, long quantidade) { }

    public record PorResponsavel(Ref responsavel, long quantidade, BigDecimal valor) { }

    public record Atividades(long atrasadas, long hoje, long proximos7Dias, long concluidas, long ligacoes,
                             long ligacoesAtendidas, List<Contagem> concluidasPorTipo,
                             List<PorResponsavel> concluidasPorResponsavel) { }

    public record Oportunidades(long abertas, BigDecimal valorAberto, BigDecimal valorPonderado, long criadas,
                                long ganhas, BigDecimal valorGanho, long perdidas, Integer conversao,
                                List<PainelService.PorEtapa> porEtapa, List<PorResponsavel> abertasPorResponsavel) { }

    public record VisaoGeral(LocalDate de, LocalDate ate, Atividades atividades, Oportunidades oportunidades) { }

    private static final LocalDateTime INICIO = LocalDateTime.of(1970, 1, 1, 0, 0);
    private static final LocalDateTime FIM = LocalDateTime.of(9999, 1, 1, 0, 0);

    private final OportunidadeRepository oportunidades;
    private final AtividadeRepository atividades;
    private final EtapaRepository etapas;

    public VisaoGeralService(OportunidadeRepository oportunidades, AtividadeRepository atividades, EtapaRepository etapas) {
        this.oportunidades = oportunidades;
        this.atividades = atividades;
        this.etapas = etapas;
    }

    /** de/ate nulos = todo o período. Datas inclusivas. */
    public VisaoGeral calcular(LocalDate de, LocalDate ate, Long responsavelId) {
        if (de != null && ate != null && ate.isBefore(de)) {
            throw new NegocioException(HttpStatus.BAD_REQUEST, "A data final é antes da inicial.");
        }
        Acesso.Escopo resp = Acesso.Escopo.comFiltro(responsavelId);
        LocalDateTime ini = de == null ? INICIO : de.atStartOfDay();
        LocalDateTime fim = ate == null ? FIM : ate.plusDays(1).atStartOfDay();
        return new VisaoGeral(de, ate, atividades(ini, fim, resp), oportunidades(ini, fim, resp));
    }

    private Atividades atividades(LocalDateTime ini, LocalDateTime fim, Acesso.Escopo resp) {
        LocalDateTime agora = LocalDateTime.now();
        LocalDateTime amanha = LocalDate.now().plusDays(1).atStartOfDay();
        var um = PageRequest.of(0, 1);
        long hoje = atividades.pendentesEntre(agora, amanha, resp.todos(), resp.ids(), um).getTotalElements();
        long prox7 = atividades.pendentesEntre(amanha, amanha.plusDays(7), resp.todos(), resp.ids(), um).getTotalElements();

        List<Atividade> feitas = atividades.concluidasNoPeriodo(ini, fim, resp.todos(), resp.ids());
        List<Contagem> porTipo = Arrays.stream(Atividade.Tipo.values())
                .map(t -> new Contagem(t.name(), feitas.stream().filter(a -> a.getTipo() == t).count()))
                .toList();
        List<PorResponsavel> porResp = agrupar(feitas, Atividade::getResponsavel, a -> BigDecimal.ZERO);
        long ligacoes = feitas.stream().filter(a -> a.getTipo() == Atividade.Tipo.LIGACAO).count();
        long atendidas = feitas.stream().filter(a -> a.getResultadoLigacao() == Atividade.ResultadoLigacao.ATENDEU).count();

        return new Atividades(atividades.contarAtrasadas(agora, resp.todos(), resp.ids()), hoje, prox7, feitas.size(), ligacoes, atendidas,
                porTipo, porResp);
    }

    private Oportunidades oportunidades(LocalDateTime ini, LocalDateTime fim, Acesso.Escopo resp) {
        List<Oportunidade> abertas = oportunidades.abertas(resp.todos(), resp.ids());
        Map<Long, List<Oportunidade>> porEtapa = abertas.stream().collect(Collectors.groupingBy(o -> o.getEtapa().getId()));
        List<PainelService.PorEtapa> etapasDto = etapas.emOrdem().stream().map(e -> {
            List<Oportunidade> ops = porEtapa.getOrDefault(e.getId(), List.of());
            return new PainelService.PorEtapa(Ref.de(e), e.getProbabilidade(), ops.size(), soma(ops));
        }).toList();
        BigDecimal ponderado = abertas.stream()
                .map(o -> o.getValor().multiply(BigDecimal.valueOf(o.getEtapa().getProbabilidade()))
                        .divide(BigDecimal.valueOf(100), 2, RoundingMode.HALF_UP))
                .reduce(BigDecimal.ZERO, BigDecimal::add);

        List<Oportunidade> fechadas = oportunidades.fechadasNoPeriodo(
                EnumSet.of(Oportunidade.Status.GANHA, Oportunidade.Status.PERDIDA), ini, fim, resp.todos(), resp.ids());
        List<Oportunidade> ganhas = fechadas.stream().filter(o -> o.getStatus() == Oportunidade.Status.GANHA).toList();
        long criadas = oportunidades.criadasNoPeriodo(ini, fim, resp.todos(), resp.ids()).size();

        return new Oportunidades(abertas.size(), soma(abertas), ponderado, criadas, ganhas.size(), soma(ganhas),
                fechadas.size() - ganhas.size(),
                fechadas.isEmpty() ? null : (int) Math.round(100.0 * ganhas.size() / fechadas.size()),
                etapasDto, agrupar(abertas, Oportunidade::getResponsavel, Oportunidade::getValor));
    }

    private static <T> List<PorResponsavel> agrupar(List<T> itens, Function<T, tech.vantia.crm.usuario.Usuario> quem,
                                                   Function<T, BigDecimal> valor) {
        Map<Long, List<T>> grupos = itens.stream().collect(Collectors.groupingBy(i -> quem.apply(i).getId()));
        return grupos.values().stream()
                .map(g -> new PorResponsavel(Ref.de(quem.apply(g.get(0))), g.size(),
                        g.stream().map(valor).reduce(BigDecimal.ZERO, BigDecimal::add)))
                .sorted(Comparator.comparingLong(PorResponsavel::quantidade).reversed()
                        .thenComparing(p -> p.responsavel().nome()))
                .toList();
    }

    private static BigDecimal soma(List<Oportunidade> ops) {
        return ops.stream().map(Oportunidade::getValor).reduce(BigDecimal.ZERO, BigDecimal::add);
    }
}
