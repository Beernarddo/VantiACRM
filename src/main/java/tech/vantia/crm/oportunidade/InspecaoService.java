package tech.vantia.crm.oportunidade;

import org.springframework.data.domain.PageRequest;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;
import tech.vantia.crm.auth.Acesso;
import tech.vantia.crm.comum.Ref;
import tech.vantia.crm.usuario.Usuario;
import tech.vantia.crm.usuario.UsuarioRepository;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.*;
import java.util.stream.Collectors;

/**
 * Inspeção do pipeline: grava as mudanças relevantes (etapa, valor, previsão de fechamento,
 * resultado) e mostra o que mudou num período, como na reunião semanal de vendas.
 */
@Service
@Transactional
public class InspecaoService {

    public static final int LIMITE = 500;

    public record Evento(Long id, EventoOportunidade.Tipo tipo, Ref oportunidade, Ref responsavel, Ref usuario,
                         String antes, String depois, BigDecimal valorAntes, BigDecimal valorDepois, LocalDateTime quando) { }

    public record Contagem(long quantidade, BigDecimal valor) { }

    public record Inspecao(LocalDate de, LocalDate ate, Map<EventoOportunidade.Tipo, Contagem> resumo, List<Evento> eventos,
                           boolean cortado) { }

    private final EventoOportunidadeRepository repo;
    private final OportunidadeRepository oportunidades;
    private final UsuarioRepository usuarios;

    public InspecaoService(EventoOportunidadeRepository repo, OportunidadeRepository oportunidades, UsuarioRepository usuarios) {
        this.repo = repo;
        this.oportunidades = oportunidades;
        this.usuarios = usuarios;
    }

    /** Registra uma mudança. Roda na transação de quem mudou. */
    @Transactional(propagation = Propagation.MANDATORY)
    public void registrar(Oportunidade o, EventoOportunidade.Tipo tipo, String antes, String depois,
                          BigDecimal valorAntes, BigDecimal valorDepois) {
        Long quem;
        try {
            quem = Acesso.eu().id();
        } catch (RuntimeException e) {
            quem = null;
        }
        repo.save(new EventoOportunidade(o.getId(), o.getResponsavel() == null ? null : o.getResponsavel().getId(), quem,
                tipo, antes, depois, valorAntes, valorDepois));
    }

    /** Mudança de etapa: avançou ou voltou, pela ordem do funil. */
    @Transactional(propagation = Propagation.MANDATORY)
    public void etapa(Oportunidade o, tech.vantia.crm.funil.Etapa de, tech.vantia.crm.funil.Etapa para) {
        registrar(o, para.getOrdem() >= de.getOrdem() ? EventoOportunidade.Tipo.AVANCOU : EventoOportunidade.Tipo.VOLTOU,
                de.getNome(), para.getNome(), o.getValor(), o.getValor());
    }

    @Transactional(propagation = Propagation.MANDATORY)
    public void valor(Oportunidade o, BigDecimal antes, BigDecimal depois) {
        if (antes == null) antes = BigDecimal.ZERO;
        if (depois == null) depois = BigDecimal.ZERO;
        int c = depois.compareTo(antes);
        if (c == 0) return;
        registrar(o, c > 0 ? EventoOportunidade.Tipo.VALOR_SUBIU : EventoOportunidade.Tipo.VALOR_CAIU, null, null, antes, depois);
    }

    /** Previsão de fechamento empurrada para depois ("escorregou") ou trazida para antes. */
    @Transactional(propagation = Propagation.MANDATORY)
    public void previsao(Oportunidade o, LocalDate antes, LocalDate depois) {
        if (antes == null || depois == null || antes.equals(depois)) return;
        registrar(o, depois.isAfter(antes) ? EventoOportunidade.Tipo.ESCORREGOU : EventoOportunidade.Tipo.ANTECIPOU,
                antes.toString(), depois.toString(), o.getValor(), o.getValor());
    }

    @Transactional(readOnly = true)
    public Inspecao inspecionar(LocalDate de, LocalDate ate, Long responsavelId) {
        if (ate == null) ate = LocalDate.now();
        if (de == null) de = ate.minusDays(6);
        if (de.isAfter(ate)) { LocalDate t = de; de = ate; ate = t; }
        Acesso.Escopo resp = Acesso.Escopo.comFiltro(responsavelId);
        List<EventoOportunidade> lista = repo.entre(de.atStartOfDay(), ate.plusDays(1).atStartOfDay(), resp.todos(), resp.ids(),
                PageRequest.of(0, LIMITE + 1));
        boolean cortado = lista.size() > LIMITE;
        if (cortado) lista = lista.subList(0, LIMITE);

        Set<Long> opIds = lista.stream().map(EventoOportunidade::getOportunidadeId).collect(Collectors.toSet());
        Map<Long, Oportunidade> ops = new HashMap<>();
        if (!opIds.isEmpty()) oportunidades.findAllById(opIds).forEach(o -> ops.put(o.getId(), o));
        Set<Long> uIds = new HashSet<>();
        lista.forEach(e -> { if (e.getResponsavelId() != null) uIds.add(e.getResponsavelId()); if (e.getUsuarioId() != null) uIds.add(e.getUsuarioId()); });
        Map<Long, Usuario> us = new HashMap<>();
        if (!uIds.isEmpty()) usuarios.findAllById(uIds).forEach(u -> us.put(u.getId(), u));

        Map<EventoOportunidade.Tipo, Contagem> resumo = new EnumMap<>(EventoOportunidade.Tipo.class);
        List<Evento> eventos = new ArrayList<>();
        for (EventoOportunidade e : lista) {
            Oportunidade o = ops.get(e.getOportunidadeId());
            if (o == null) continue; // excluída
            BigDecimal v = switch (e.getTipo()) {
                case VALOR_SUBIU, VALOR_CAIU -> e.getValorDepois().subtract(e.getValorAntes()).abs();
                default -> e.getValorDepois() != null ? e.getValorDepois() : o.getValor();
            };
            resumo.merge(e.getTipo(), new Contagem(1, v), (a, b) -> new Contagem(a.quantidade() + 1, a.valor().add(b.valor())));
            eventos.add(new Evento(e.getId(), e.getTipo(), new Ref(o.getId(), o.getTitulo()), ref(us.get(e.getResponsavelId())),
                    ref(us.get(e.getUsuarioId())), e.getAntes(), e.getDepois(), e.getValorAntes(), e.getValorDepois(), e.getCriadoEm()));
        }
        return new Inspecao(de, ate, resumo, eventos, cortado);
    }

    private static Ref ref(Usuario u) { return u == null ? null : new Ref(u.getId(), u.getNome()); }
}
