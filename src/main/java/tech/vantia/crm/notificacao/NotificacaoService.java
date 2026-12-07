package tech.vantia.crm.notificacao;

import org.springframework.data.domain.PageRequest;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import tech.vantia.crm.atividade.Atividade;
import tech.vantia.crm.atividade.AtividadeRepository;
import tech.vantia.crm.auth.Acesso;
import tech.vantia.crm.lead.Lead;
import tech.vantia.crm.lead.LeadRepository;
import tech.vantia.crm.organizacao.Organizacao;
import tech.vantia.crm.organizacao.OrganizacaoRepository;
import tech.vantia.crm.relacionamento.OpcoesCrm;

import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

/**
 * Sino do topo: o que é MEU e pede ação agora. Atividades atrasadas e de hoje, leads novos
 * aguardando primeiro contato e clientes da carteira fora da periodicidade de contato.
 */
@Service
@Transactional(readOnly = true)
public class NotificacaoService {

    public enum Tipo { ATRASADA, HOJE, LEAD_NOVO, FORA_PERIODICIDADE, APROVACAO, MENSAGEM }

    /** chave = identificador estável (o navegador usa para avisar só do que é novo). */
    public record Item(String chave, Tipo tipo, String titulo, String detalhe, String link, LocalDateTime quando) { }

    public record Resumo(int total, long atrasadas, long hoje, long leadsNovos, long foraPeriodicidade, List<Item> itens,
                         long aprovacoes) { }

    @org.springframework.beans.factory.annotation.Autowired
    private tech.vantia.crm.oportunidade.OportunidadeRepository oportunidades;

    /** Gestão: descontos aguardando aprovação. Vendedor: descontos recusados nas suas oportunidades. */
    private List<Item> aprovacoes() {
        List<Item> itens = new ArrayList<>();
        if (Acesso.veTudo()) {
            var resp = Acesso.Escopo.visivel();
            oportunidades.aprovacoesPendentes(resp.todos(), resp.ids()).stream().limit(MAX).forEach(o -> itens.add(new Item(
                    "ap" + o.getId() + "-" + o.getAprovacaoDesconto(), Tipo.APROVACAO, o.getTitulo(),
                    "Desconto de " + o.getAprovacaoDesconto().stripTrailingZeros().toPlainString().replace('.', ',') + "% aguardando aprovação · "
                            + o.getResponsavel().getNome(), "#/oportunidade/" + o.getId(), o.getAtualizadoEm())));
        }
        oportunidades.descontosRecusadosDe(Acesso.eu().id()).stream().limit(MAX).forEach(o -> itens.add(new Item(
                "rc" + o.getId() + "-" + o.getAprovacaoEm(), Tipo.APROVACAO, o.getTitulo(),
                "Desconto recusado" + (o.getAprovacaoObs() == null ? "" : ": " + o.getAprovacaoObs()),
                "#/oportunidade/" + o.getId(), o.getAprovacaoEm())));
        return itens;
    }

    private static final int MAX = 15;

    @org.springframework.beans.factory.annotation.Autowired
    private tech.vantia.crm.canal.MensagemService mensagens;

    @org.springframework.beans.factory.annotation.Autowired
    private tech.vantia.crm.chat.ChatService chat;

    private final AtividadeRepository atividades;
    private final LeadRepository leads;
    private final OrganizacaoRepository organizacoes;

    public NotificacaoService(AtividadeRepository atividades, LeadRepository leads, OrganizacaoRepository organizacoes) {
        this.atividades = atividades;
        this.leads = leads;
        this.organizacoes = organizacoes;
    }

    public Resumo minhas() {
        Long eu = Acesso.eu().id();
        List<Long> so = List.of(eu);
        LocalDateTime agora = LocalDateTime.now();
        LocalDateTime inicioHoje = LocalDate.now().atStartOfDay();
        LocalDateTime amanha = inicioHoje.plusDays(1);

        var atrasadas = atividades.pendentesEntre(LocalDateTime.of(2000, 1, 1, 0, 0), agora, false, so, PageRequest.of(0, MAX));
        var hoje = atividades.pendentesEntre(agora, amanha, false, so, PageRequest.of(0, MAX));
        var novos = leads.novosDe(eu, PageRequest.of(0, MAX));
        // "Fora da periodicidade" saiu do produto (pedido do usuário em 2026-12-02).
        List<Organizacao> fora = List.of();

        List<Item> itens = new ArrayList<>();
        atrasadas.forEach(a -> itens.add(new Item("a" + a.getId() + "-atr", Tipo.ATRASADA, a.getTitulo(),
                "Atrasada · " + onde(a), "#/agenda/atrasadas", a.getPrazo())));
        hoje.forEach(a -> itens.add(new Item("a" + a.getId() + "-hoje", Tipo.HOJE, a.getTitulo(),
                "Hoje às " + String.format("%02d:%02d", a.getPrazo().getHour(), a.getPrazo().getMinute()) + " · " + onde(a),
                "#/agenda/hoje", a.getPrazo())));
        novos.forEach(l -> itens.add(new Item("l" + l.getId(), Tipo.LEAD_NOVO, nomeLead(l),
                "Lead novo aguardando contato" + (l.getInteresse() == null ? "" : " · " + l.getInteresse()),
                "#/visao-geral/leads", l.getCriadoEm())));
        fora.stream().limit(MAX).forEach(o -> itens.add(new Item("o" + o.getId() + "-" + LocalDate.now(), Tipo.FORA_PERIODICIDADE,
                o.getNome(), o.getUltimoContato() == null ? "Sem contato registrado · periodicidade " + o.getPeriodicidade().toLowerCase()
                        : "Último contato há " + ChronoUnit.DAYS.between(o.getUltimoContato(), LocalDate.now()) + " dias · periodicidade " + o.getPeriodicidade().toLowerCase(),
                "#/organizacao/" + o.getId(), null)));

        List<Item> aprov = aprovacoes();
        itens.addAll(0, aprov);
        // Mensagens de WhatsApp recebidas e ainda não abertas (uma linha por número).
        java.util.Map<String, Item> porNumero = new java.util.LinkedHashMap<>();
        mensagens.naoLidasMinhas().forEach(m -> porNumero.putIfAbsent(m.numero(), new Item("m" + m.id(), Tipo.MENSAGEM,
                m.contato() != null ? m.contato().nome() : (m.nomeExterno() != null ? m.nomeExterno() : "+" + m.numero()),
                m.texto().length() > 90 ? m.texto().substring(0, 90) + "…" : m.texto(),
                "#/conversas/" + m.canal() + "/" + m.numero(), m.criadoEm())));
        // Chat interno: uma linha por pessoa ou grupo com mensagem não lida.
        for (Object[] c : chat.naoLidasParaSino()) {
            String txt = (String) c[3];
            porNumero.putIfAbsent(c[0] + ":" + c[1], new Item("c" + c[5], Tipo.MENSAGEM, (String) c[2],
                    txt.length() > 90 ? txt.substring(0, 90) + "…" : txt, "#/conversas/" + c[0] + "/" + c[1], (LocalDateTime) c[4]));
        }
        List<Item> msgs = new ArrayList<>(porNumero.values()).subList(0, Math.min(MAX, porNumero.size()));
        itens.addAll(0, msgs);
        long total = atrasadas.getTotalElements() + hoje.getTotalElements() + novos.size() + fora.size() + aprov.size() + msgs.size();
        return new Resumo((int) total, atrasadas.getTotalElements(), hoje.getTotalElements(), novos.size(), fora.size(), itens,
                aprov.size());
    }

    private static boolean fora(Organizacao o) {
        Integer dias = OpcoesCrm.PERIODICIDADES.get(o.getPeriodicidade());
        if (dias == null || o.getSituacao() != Organizacao.Situacao.CLIENTE) return false;
        return o.getUltimoContato() == null || o.getUltimoContato().isBefore(LocalDate.now().minusDays(dias));
    }

    private static String onde(Atividade a) {
        if (a.getOrganizacao() != null) return a.getOrganizacao().getNome();
        if (a.getOportunidade() != null) return a.getOportunidade().getTitulo();
        if (a.getContato() != null) return a.getContato().getNome();
        return switch (a.getTipo()) {
            case TAREFA -> "Tarefa";
            case REUNIAO -> "Reunião";
            case LIGACAO -> "Ligação";
            case EMAIL -> "E-mail";
            case WHATSAPP -> "WhatsApp";
            case NOTA -> "Nota";
        };
    }

    private static String nomeLead(Lead l) {
        if (l.getRazaoSocial() != null) return l.getRazaoSocial();
        if (l.getContatoNome() != null) return l.getContatoNome();
        return "Lead #" + l.getId();
    }
}
