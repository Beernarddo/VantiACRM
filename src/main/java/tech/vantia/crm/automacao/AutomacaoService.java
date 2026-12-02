package tech.vantia.crm.automacao;

import jakarta.validation.constraints.*;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.data.domain.PageRequest;
import org.springframework.http.HttpStatus;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionTemplate;
import tech.vantia.crm.atividade.Atividade;
import tech.vantia.crm.atividade.AtividadeRepository;
import tech.vantia.crm.auth.Acesso;
import tech.vantia.crm.comum.NegocioException;
import tech.vantia.crm.empresa.Empresa;
import tech.vantia.crm.empresa.EmpresaRepository;
import tech.vantia.crm.funil.EtapaRepository;
import tech.vantia.crm.lead.Lead;
import tech.vantia.crm.oportunidade.Oportunidade;
import tech.vantia.crm.organizacao.Organizacao;
import tech.vantia.crm.relacionamento.OpcoesCrm;
import tech.vantia.crm.tenant.TenantContext;
import tech.vantia.crm.usuario.Usuario;

import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.*;

/**
 * Automações que criam tarefas para o responsável. As de evento (venda ganha, entrou na etapa)
 * agem na hora; as de tempo (parado, fora da periodicidade) rodam a cada hora para todas as
 * empresas, uma de cada vez e cada uma na sua própria transação. Cada regra age uma vez por alvo
 * e situação (tabela automacao_execucoes), então não enche a agenda de tarefas repetidas.
 */
@Service
@Transactional
public class AutomacaoService {

    private static final Logger log = LoggerFactory.getLogger(AutomacaoService.class);
    private static final int LIMITE_POR_REGRA = 200;

    public record AutomacaoReq(@NotNull(message = "Escolha o tipo.") Automacao.Tipo tipo,
                               @Min(value = 1, message = "Dias de 1 a 365.") @Max(value = 365, message = "Dias de 1 a 365.") Integer dias,
                               @Min(value = 0, message = "Prazo de 0 a 90 dias.") @Max(value = 90, message = "Prazo de 0 a 90 dias.") Integer prazoDias,
                               Long etapaId,
                               @Size(max = 160, message = "Título muito longo.") String titulo,
                               Boolean ativo,
                               Automacao.Acao acao,
                               @Size(max = 40) String campo,
                               Long usuarioId,
                               Long etapaDestinoId,
                               Long modeloId) { }

    public record AutomacaoDto(Long id, Automacao.Tipo tipo, Automacao.Acao acao, boolean ativo, Integer dias, int prazoDias,
                               Long etapaId, String campo, Long usuarioId, Long etapaDestinoId, Long modeloId, String titulo) {
        static AutomacaoDto de(Automacao a) {
            return new AutomacaoDto(a.getId(), a.getTipo(), a.getAcao(), a.isAtivo(), a.getDias(), a.getPrazoDias(), a.getEtapaId(),
                    a.getCampo(), a.getUsuarioId(), a.getEtapaDestinoId(), a.getModeloId(), a.getTitulo());
        }
    }

    /** Ações permitidas em cada gatilho. As por tempo e de lead/cliente só criam tarefa. */
    static final Map<Automacao.Tipo, Set<Automacao.Acao>> ACOES = Map.of(
            Automacao.Tipo.LEAD_PARADO, EnumSet.of(Automacao.Acao.TAREFA),
            Automacao.Tipo.OPORTUNIDADE_PARADA, EnumSet.of(Automacao.Acao.TAREFA),
            Automacao.Tipo.FORA_PERIODICIDADE, EnumSet.of(Automacao.Acao.TAREFA),
            Automacao.Tipo.VENDA_GANHA, EnumSet.of(Automacao.Acao.TAREFA, Automacao.Acao.RESPONSAVEL, Automacao.Acao.MENSAGEM),
            Automacao.Tipo.ENTROU_ETAPA, EnumSet.of(Automacao.Acao.TAREFA, Automacao.Acao.RESPONSAVEL, Automacao.Acao.MENSAGEM),
            Automacao.Tipo.CAMPO_PREENCHIDO, EnumSet.allOf(Automacao.Acao.class));

    @org.springframework.beans.factory.annotation.Autowired private tech.vantia.crm.oportunidade.CamposDaOportunidade camposOp;
    @org.springframework.beans.factory.annotation.Autowired private tech.vantia.crm.usuario.UsuarioRepository usuarios;
    @org.springframework.beans.factory.annotation.Autowired private tech.vantia.crm.mensagem.ModeloMensagemRepository modelos;
    @org.springframework.beans.factory.annotation.Autowired private tech.vantia.crm.oportunidade.HistoricoOportunidadeRepository historico;
    @org.springframework.beans.factory.annotation.Autowired private tech.vantia.crm.oportunidade.InspecaoService inspecao;

    private final AutomacaoRepository repo;
    private final AutomacaoExecucaoRepository execucoes;
    private final AtividadeRepository atividades;
    private final EtapaRepository etapas;
    private final EmpresaRepository empresas;
    private final TransactionTemplate tx;

    public AutomacaoService(AutomacaoRepository repo, AutomacaoExecucaoRepository execucoes, AtividadeRepository atividades,
                            EtapaRepository etapas, EmpresaRepository empresas, PlatformTransactionManager tm) {
        this.repo = repo;
        this.execucoes = execucoes;
        this.atividades = atividades;
        this.etapas = etapas;
        this.empresas = empresas;
        this.tx = new TransactionTemplate(tm);
    }

    // ---------- cadastro ----------

    @Transactional(readOnly = true)
    public List<AutomacaoDto> listar() {
        return repo.todas().stream().map(AutomacaoDto::de).toList();
    }

    public AutomacaoDto criar(AutomacaoReq r) {
        Acesso.exigirGestao();
        Automacao a = new Automacao(r.tipo());
        preencher(a, r);
        return AutomacaoDto.de(repo.save(a));
    }

    public AutomacaoDto atualizar(Long id, AutomacaoReq r) {
        Acesso.exigirGestao();
        Automacao a = repo.buscar(id).orElseThrow(() -> NegocioException.naoEncontrado("Automação"));
        if (a.getTipo() != r.tipo()) throw new NegocioException(HttpStatus.BAD_REQUEST, "O tipo da automação não muda. Crie outra.");
        preencher(a, r);
        return AutomacaoDto.de(a);
    }

    public void excluir(Long id) {
        Acesso.exigirGestao();
        repo.delete(repo.buscar(id).orElseThrow(() -> NegocioException.naoEncontrado("Automação")));
    }

    private void preencher(Automacao a, AutomacaoReq r) {
        boolean porTempo = r.tipo() == Automacao.Tipo.LEAD_PARADO || r.tipo() == Automacao.Tipo.OPORTUNIDADE_PARADA;
        if (porTempo && r.dias() == null) throw invalido("Informe depois de quantos dias parado.");
        if (r.tipo() == Automacao.Tipo.ENTROU_ETAPA) {
            if (r.etapaId() == null || etapas.buscar(r.etapaId()).isEmpty()) throw invalido("Escolha a etapa.");
        }
        if (r.tipo() == Automacao.Tipo.CAMPO_PREENCHIDO && !camposOp.existe(r.campo())) throw invalido("Escolha o campo.");
        Automacao.Acao acao = r.acao() == null ? Automacao.Acao.TAREFA : r.acao();
        if (!ACOES.get(r.tipo()).contains(acao)) throw invalido("Esta ação não vale para este gatilho.");
        String titulo = r.titulo() == null ? "" : r.titulo().trim();
        switch (acao) {
            case TAREFA -> { if (titulo.isEmpty()) throw invalido("Dê um título para a tarefa."); }
            case RESPONSAVEL -> {
                var u = r.usuarioId() == null ? null : usuarios.buscar(r.usuarioId()).orElse(null);
                if (u == null || !u.isAtivo()) throw invalido("Escolha o novo responsável (usuário ativo).");
                titulo = "Passar para " + u.getNome();
            }
            case ETAPA -> {
                var e = r.etapaDestinoId() == null ? null : etapas.buscar(r.etapaDestinoId()).orElse(null);
                if (e == null) throw invalido("Escolha a etapa de destino.");
                titulo = "Mover para " + e.getNome();
            }
            case MENSAGEM -> {
                var m = r.modeloId() == null ? null : modelos.buscar(r.modeloId()).orElse(null);
                if (m == null || !m.isAtivo()) throw invalido("Escolha o modelo de mensagem.");
                titulo = (m.getCanal() == tech.vantia.crm.mensagem.ModeloMensagem.Canal.EMAIL ? "E-mail: " : "WhatsApp: ") + m.getNome();
            }
        }
        a.setAcao(acao);
        a.setDias(porTempo ? r.dias() : null);
        a.setEtapaId(r.tipo() == Automacao.Tipo.ENTROU_ETAPA ? r.etapaId() : null);
        a.setCampo(r.tipo() == Automacao.Tipo.CAMPO_PREENCHIDO ? r.campo() : null);
        a.setUsuarioId(acao == Automacao.Acao.RESPONSAVEL ? r.usuarioId() : null);
        a.setEtapaDestinoId(acao == Automacao.Acao.ETAPA ? r.etapaDestinoId() : null);
        a.setModeloId(acao == Automacao.Acao.MENSAGEM ? r.modeloId() : null);
        a.setPrazoDias(r.prazoDias() == null ? 0 : r.prazoDias());
        a.setTitulo(titulo.length() > 160 ? titulo.substring(0, 160) : titulo);
        if (r.ativo() != null) a.setAtivo(r.ativo());
    }

    private static NegocioException invalido(String msg) {
        return new NegocioException(HttpStatus.BAD_REQUEST, msg);
    }

    // ---------- eventos (rodam dentro da transação de quem fez a ação) ----------

    /** Chamado quando a oportunidade é marcada como ganha. */
    @Transactional(propagation = Propagation.MANDATORY)
    public void aoGanhar(Oportunidade o) {
        for (Automacao a : emOrdem(repo.ativas(Automacao.Tipo.VENDA_GANHA))) executar(a, o, "ganha");
    }

    /** Chamado quando a oportunidade entra numa etapa (criada nela ou movida para ela). */
    @Transactional(propagation = Propagation.MANDATORY)
    public void aoEntrarEtapa(Oportunidade o) {
        if (profundidade.get() > 3) return; // automação que move etapa que dispara automação...
        profundidade.set(profundidade.get() + 1);
        try {
            for (Automacao a : emOrdem(repo.ativas(Automacao.Tipo.ENTROU_ETAPA))) {
                if (o.getEtapa().getId().equals(a.getEtapaId())) executar(a, o, "etapa");
            }
        } finally {
            profundidade.set(profundidade.get() - 1);
        }
    }

    /** Chamado quando campos da oportunidade passam de vazios a preenchidos (chaves de CamposDaOportunidade). */
    @Transactional(propagation = Propagation.MANDATORY)
    public void aoPreencher(Oportunidade o, Set<String> campos) {
        if (o.getStatus() != Oportunidade.Status.ABERTA) return;
        for (Automacao a : emOrdem(repo.ativas(Automacao.Tipo.CAMPO_PREENCHIDO))) {
            if (campos.contains(a.getCampo())) executar(a, o, "campo");
        }
    }

    private final ThreadLocal<Integer> profundidade = ThreadLocal.withInitial(() -> 0);

    /** Troca de responsável e de etapa primeiro: a tarefa/mensagem criada depois já vai para a pessoa certa. */
    private static List<Automacao> emOrdem(List<Automacao> lista) {
        return lista.stream().sorted(Comparator.comparingInt(a -> switch (a.getAcao()) {
            case RESPONSAVEL -> 0;
            case ETAPA -> 1;
            default -> 2;
        })).toList();
    }

    /** Executa a ação da regra na oportunidade, uma vez por regra + oportunidade + situação. */
    private void executar(Automacao a, Oportunidade o, String chave) {
        if (repo.jaExecutou(a.getId(), o.getId(), chave)) return;
        switch (a.getAcao()) {
            case TAREFA -> criarSeNovo(a, o.getId(), chave, o.getResponsavel(), texto(a.getTitulo(), o.getTitulo(), nome(o.getOrganizacao())),
                    t -> { t.setOportunidade(o); t.setOrganizacao(o.getOrganizacao()); t.setContato(o.getContato()); });
            case RESPONSAVEL -> {
                Usuario novo = usuarios.buscar(a.getUsuarioId()).filter(Usuario::isAtivo).orElse(null);
                if (novo == null || novo.getId().equals(o.getResponsavel().getId())) return;
                String antes = o.getResponsavel().getNome();
                o.setResponsavel(novo);
                registrarNoHistorico(o, "Automação passou de " + antes + " para " + novo.getNome() + ".");
                execucoes.save(new AutomacaoExecucao(a.getId(), o.getId(), chave));
            }
            case ETAPA -> {
                var destino = etapas.buscar(a.getEtapaDestinoId()).orElse(null);
                if (destino == null || destino.getId().equals(o.getEtapa().getId())) return;
                registrarNoHistorico(o, "Automação moveu de \"" + o.getEtapa().getNome() + "\" para \"" + destino.getNome() + "\".");
                inspecao.etapa(o, o.getEtapa(), destino);
                o.setEtapa(destino);
                execucoes.save(new AutomacaoExecucao(a.getId(), o.getId(), chave));
                aoEntrarEtapa(o);
            }
            case MENSAGEM -> {
                var m = modelos.buscar(a.getModeloId()).filter(x -> x.isAtivo()).orElse(null);
                if (m == null || o.getResponsavel() == null || !o.getResponsavel().isAtivo()) return;
                boolean email = m.getCanal() == tech.vantia.crm.mensagem.ModeloMensagem.Canal.EMAIL;
                var c = o.getContato();
                String destino = c == null ? null : email ? c.getEmail() : (c.getCelular() != null ? c.getCelular() : c.getTelefone());
                String minhaEmpresa = empresas.findById(o.getEmpresaId()).map(Empresa::getNome).orElse("");
                String assunto = preencherModelo(m.getAssunto(), o, minhaEmpresa);
                String titulo = (email ? "Enviar e-mail: " : "Enviar WhatsApp: ") + (assunto != null && !assunto.isBlank() ? assunto : m.getNome());
                Atividade t = new Atividade(email ? Atividade.Tipo.EMAIL : Atividade.Tipo.WHATSAPP,
                        titulo.length() > 160 ? titulo.substring(0, 160) : titulo, o.getResponsavel(), o.getResponsavel());
                t.setPrazo(LocalDate.now().plusDays(a.getPrazoDias()).atTime(a.getPrazoDias() == 0 ? 18 : 9, 0));
                String corpo = (destino != null ? "Para: " + destino + "\n" : "Contato sem " + (email ? "e-mail" : "telefone") + " cadastrado.\n")
                        + (email && assunto != null && !assunto.isBlank() ? "Assunto: " + assunto + "\n" : "")
                        + "\n" + preencherModelo(m.getCorpo(), o, minhaEmpresa)
                        + "\n\nMensagem pronta criada pela automação (modelo \"" + m.getNome() + "\").";
                t.setDescricao(corpo.length() > 4000 ? corpo.substring(0, 4000) : corpo);
                t.setOportunidade(o);
                t.setOrganizacao(o.getOrganizacao());
                t.setContato(c);
                atividades.save(t);
                execucoes.save(new AutomacaoExecucao(a.getId(), o.getId(), chave));
            }
        }
    }

    /** Mesmas variáveis dos modelos na tela de mensagem. */
    private static String preencherModelo(String texto, Oportunidade o, String minhaEmpresa) {
        if (texto == null) return null;
        String nome = o.getContato() == null ? "" : o.getContato().getNome();
        return texto.replace("{primeiro_nome}", nome.split(" ")[0])
                .replace("{nome}", nome)
                .replace("{empresa}", o.getOrganizacao() == null ? "" : o.getOrganizacao().getNome())
                .replace("{vendedor}", o.getResponsavel() == null ? "" : o.getResponsavel().getNome())
                .replace("{minha_empresa}", minhaEmpresa);
    }

    /** Linha no histórico da oportunidade, em nome de quem fez a ação (ou do responsável, se não houver). */
    private void registrarNoHistorico(Oportunidade o, String texto) {
        Usuario quem;
        try {
            quem = usuarios.buscar(Acesso.eu().id()).orElse(o.getResponsavel());
        } catch (RuntimeException e) {
            quem = o.getResponsavel();
        }
        historico.save(new tech.vantia.crm.oportunidade.HistoricoOportunidade(o, quem, texto));
    }

    // ---------- por tempo ----------

    /** A cada hora (minuto 7), para todas as empresas. */
    @Scheduled(cron = "${vantia.automacoes.cron:0 7 * * * *}")
    @Transactional(propagation = Propagation.NEVER)
    public void rodarTodas() {
        List<Long> ids = TenantContext.comoSistema(() -> tx.execute(s -> empresas.findAll().stream().map(Empresa::getId).toList()));
        int total = 0;
        for (Long id : ids) {
            try {
                total += TenantContext.comoEmpresa(id, () -> tx.execute(s -> varrer()));
            } catch (RuntimeException e) {
                log.warn("Automações da empresa {} falharam: {}", id, e.getMessage());
            }
        }
        if (total > 0) log.info("Automações criaram {} tarefa(s).", total);
    }

    /** "Rodar agora" (gestão) para a empresa de quem pediu. */
    @Transactional(propagation = Propagation.NEVER)
    public int rodarAgora() {
        Acesso.exigirGestao();
        return tx.execute(s -> varrer());
    }

    /** Roda as regras por tempo da empresa atual. Devolve quantas tarefas criou. */
    int varrer() {
        int criadas = 0;
        LocalDateTime agora = LocalDateTime.now();
        for (Automacao a : repo.ativas(Automacao.Tipo.LEAD_PARADO)) {
            for (Lead l : repo.leadsParados(agora.minusDays(a.getDias()), PageRequest.of(0, LIMITE_POR_REGRA))) {
                String quem = l.getRazaoSocial() != null ? l.getRazaoSocial() : l.getContatoNome() != null ? l.getContatoNome() : "Lead #" + l.getId();
                if (criarSeNovo(a, l.getId(), "u" + l.getAtualizadoEm().toLocalDate(), l.getResponsavel(), texto(a.getTitulo(), quem, quem),
                        t -> {
                            t.setOrganizacao(l.getOrganizacao());
                            t.setDescricao("Lead parado há " + a.getDias() + "+ dias: " + quem
                                    + (l.getTelefone() != null ? " · " + l.getTelefone() : "") + (l.getEmail() != null ? " · " + l.getEmail() : "")
                                    + "\nCriada automaticamente pela automação.");
                        })) criadas++;
            }
        }
        for (Automacao a : repo.ativas(Automacao.Tipo.OPORTUNIDADE_PARADA)) {
            for (Oportunidade o : repo.oportunidadesParadas(agora.minusDays(a.getDias()), PageRequest.of(0, LIMITE_POR_REGRA))) {
                if (criarSeNovo(a, o.getId(), "u" + o.getAtualizadoEm().toLocalDate(), o.getResponsavel(),
                        texto(a.getTitulo(), o.getTitulo(), nome(o.getOrganizacao())),
                        t -> { t.setOportunidade(o); t.setOrganizacao(o.getOrganizacao()); })) criadas++;
            }
        }
        List<Automacao> periodicidade = repo.ativas(Automacao.Tipo.FORA_PERIODICIDADE);
        if (!periodicidade.isEmpty()) {
            List<Organizacao> fora = repo.clientesComPeriodicidade().stream().filter(AutomacaoService::foraDaPeriodicidade).toList();
            for (Automacao a : periodicidade) {
                for (Organizacao o : fora.stream().limit(LIMITE_POR_REGRA).toList()) {
                    String chave = "c" + (o.getUltimoContato() == null ? "nunca" : o.getUltimoContato().toString());
                    if (criarSeNovo(a, o.getId(), chave, o.getResponsavel(), texto(a.getTitulo(), o.getNome(), o.getNome()),
                            t -> t.setOrganizacao(o))) criadas++;
                }
            }
        }
        return criadas;
    }

    private static boolean foraDaPeriodicidade(Organizacao o) {
        Integer dias = OpcoesCrm.PERIODICIDADES.get(o.getPeriodicidade());
        if (dias == null) return false;
        return o.getUltimoContato() == null || o.getUltimoContato().isBefore(LocalDate.now().minusDays(dias));
    }

    private boolean criarSeNovo(Automacao a, Long alvoId, String chave, Usuario responsavel, String titulo,
                                java.util.function.Consumer<Atividade> vincular) {
        if (responsavel == null || !responsavel.isAtivo() || repo.jaExecutou(a.getId(), alvoId, chave)) return false;
        Atividade t = new Atividade(Atividade.Tipo.TAREFA, titulo.length() > 160 ? titulo.substring(0, 160) : titulo, responsavel, responsavel);
        t.setPrazo(LocalDate.now().plusDays(a.getPrazoDias()).atTime(a.getPrazoDias() == 0 ? 18 : 9, 0));
        t.setDescricao("Criada automaticamente pela automação.");
        vincular.accept(t);
        atividades.save(t);
        execucoes.save(new AutomacaoExecucao(a.getId(), alvoId, chave));
        return true;
    }

    /** Variáveis no título: {oportunidade}/{lead} e {cliente}. */
    private static String texto(String modelo, String alvo, String cliente) {
        return modelo.replace("{oportunidade}", alvo == null ? "" : alvo).replace("{lead}", alvo == null ? "" : alvo)
                .replace("{cliente}", cliente == null ? "" : cliente).trim();
    }

    private static String nome(Organizacao o) { return o == null ? null : o.getNome(); }

}
