package tech.vantia.crm.oportunidade;

import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.Digits;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import tech.vantia.crm.atividade.AtividadeDto;
import tech.vantia.crm.atividade.AtividadeRepository;
import tech.vantia.crm.auth.Acesso;
import tech.vantia.crm.comum.NegocioException;
import tech.vantia.crm.comum.Pagina;
import tech.vantia.crm.comum.Ref;
import tech.vantia.crm.comum.Referencias;
import tech.vantia.crm.contato.Contato;
import tech.vantia.crm.funil.Etapa;
import tech.vantia.crm.funil.EtapaRepository;
import tech.vantia.crm.funil.FunilService;
import tech.vantia.crm.organizacao.Organizacao;
import tech.vantia.crm.usuario.Usuario;

import java.math.BigDecimal;
import java.text.NumberFormat;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;
import java.util.*;
import jakarta.persistence.criteria.From;
import jakarta.persistence.criteria.JoinType;
import jakarta.persistence.criteria.Predicate;
import org.springframework.data.jpa.domain.Specification;

@Service
@Transactional
public class OportunidadeService {

    public record OportunidadeReq(
            @NotBlank(message = "Dê um título para a oportunidade.") @Size(max = 160, message = "Título muito longo.") String titulo,
            @DecimalMin(value = "0", message = "O valor não pode ser negativo.")
            @Digits(integer = 13, fraction = 2, message = "Valor inválido.") BigDecimal valor,
            Long etapaId,
            Long organizacaoId,
            Long contatoId,
            Long responsavelId,
            LocalDate previsaoFechamento,
            @Size(max = 60, message = "Origem muito longa.") String origem,
            @Size(max = 80, message = "Código externo muito longo.") String codigoExterno,
            @Size(max = 120, message = "Produto muito longo.") String produto,
            @Size(max = 30, message = "Tipo muito longo.") String tipo,
            @DecimalMin(value = "0", message = "A mensalidade não pode ser negativa.")
            @Digits(integer = 13, fraction = 2, message = "Mensalidade inválida.") BigDecimal mensalidade,
            @DecimalMin(value = "0", message = "A instalação não pode ser negativa.")
            @Digits(integer = 13, fraction = 2, message = "Instalação inválida.") BigDecimal instalacao,
            Map<String, Object> extras) { }

    /** Filtros da tabela do CRM. Datas = data de inclusão (inclusivas). */
    public record Filtro(String status, String q, Long responsavelId, Long etapaId, String produto,
                         LocalDate de, LocalDate ate) { }

    public record Resumo(long total, long abertas, long ganhas, long perdidas, BigDecimal valorTotal,
                         BigDecimal valorAberto, BigDecimal valorGanho, Integer conversao) { }

    public record ColunaDto(FunilService.EtapaDto etapa, List<OportunidadeDto> oportunidades, BigDecimal total) { }

    public record Detalhe(OportunidadeDto oportunidade, List<HistoricoDto> historico, List<AtividadeDto> atividades,
                          List<FunilService.EtapaDto> etapas) { }

    public record HistoricoDto(Long id, String texto, Ref usuario, LocalDateTime criadoEm) {
        static HistoricoDto de(HistoricoOportunidade h) {
            return new HistoricoDto(h.getId(), h.getTexto(), Ref.de(h.getUsuario()), h.getCriadoEm());
        }
    }

    private static final DateTimeFormatter DATA = DateTimeFormatter.ofPattern("dd/MM/yyyy");

    private final OportunidadeRepository repo;
    private final HistoricoOportunidadeRepository historico;
    private final AtividadeRepository atividades;
    private final EtapaRepository etapas;
    private final Referencias refs;

    /** Campos personalizados (valida e mistura os valores). */
    @org.springframework.beans.factory.annotation.Autowired
    private tech.vantia.crm.campo.CampoService campos;
    private final tech.vantia.crm.lead.LeadRepository leads;

    public OportunidadeService(OportunidadeRepository repo, HistoricoOportunidadeRepository historico,
                               AtividadeRepository atividades, EtapaRepository etapas, Referencias refs,
                               tech.vantia.crm.lead.LeadRepository leads) {
        this.leads = leads;
        this.repo = repo;
        this.historico = historico;
        this.atividades = atividades;
        this.etapas = etapas;
        this.refs = refs;
    }

    /** Quadro (kanban): oportunidades abertas por etapa. Gestor/admin podem filtrar por responsável. */
    @Transactional(readOnly = true)
    public List<ColunaDto> quadro(Long responsavelId) {
        Acesso.Escopo resp = Acesso.Escopo.comFiltro(responsavelId);
        Map<Long, List<OportunidadeDto>> porEtapa = new HashMap<>();
        List<Oportunidade> abertas = repo.abertas(resp.todos(), resp.ids());
        Map<Long, ResumoAtividades> ativ = resumoAtividades(abertas);
        for (Oportunidade o : abertas) {
            porEtapa.computeIfAbsent(o.getEtapa().getId(), k -> new ArrayList<>()).add(OportunidadeDto.de(o, ativ.get(o.getId())));
        }
        return etapas.emOrdem().stream().map(e -> {
            List<OportunidadeDto> ops = porEtapa.getOrDefault(e.getId(), List.of());
            BigDecimal total = ops.stream().map(OportunidadeDto::valor).reduce(BigDecimal.ZERO, BigDecimal::add);
            return new ColunaDto(FunilService.EtapaDto.de(e), ops, total);
        }).toList();
    }

    @Transactional(readOnly = true)
    public Pagina<OportunidadeDto> pesquisar(Filtro f, Integer pagina) {
        var pag = repo.findAll(especificacao(f, statusDe(f.status()), true), Pagina.pedir(pagina));
        Map<Long, ResumoAtividades> ativ = resumoAtividades(pag.getContent());
        return Pagina.de(pag, o -> OportunidadeDto.de(o, ativ.get(o.getId())));
    }

    /** Atividades de cada oportunidade: última concluída, próxima pendente e quantas pendentes. */
    public record ResumoAtividades(LocalDateTime ultimaConcluida, LocalDateTime proximoPrazo, long pendentes) { }

    @Transactional(readOnly = true)
    public Map<Long, ResumoAtividades> resumoAtividades(Collection<Oportunidade> ops) {
        Map<Long, ResumoAtividades> m = new HashMap<>();
        if (ops.isEmpty()) return m;
        List<Long> ids = ops.stream().map(Oportunidade::getId).toList();
        for (int i = 0; i < ids.size(); i += 500) {
            for (Object[] l : atividades.resumoPorOportunidade(ids.subList(i, Math.min(ids.size(), i + 500)))) {
                m.put((Long) l[0], new ResumoAtividades((LocalDateTime) l[1], (LocalDateTime) l[2],
                        l[3] == null ? 0 : ((Number) l[3]).longValue()));
            }
        }
        return m;
    }

    /** Campos preenchidos agora (antes de uma edição, para o gatilho "campo preenchido"). */
    public Set<String> preenchidos(Oportunidade o) {
        return camposOp.preenchidos(o);
    }

    /** Depois de editar (aqui ou na proposta): dispara as automações dos campos que passaram a ficar preenchidos. */
    public void aposEditar(Oportunidade o, Set<String> antes) {
        Set<String> novos = new HashSet<>(camposOp.preenchidos(o));
        novos.removeAll(antes);
        if (!novos.isEmpty()) automacoes.aoPreencher(o, novos);
    }

    @org.springframework.beans.factory.annotation.Autowired
    private CamposDaOportunidade camposOp;

    @org.springframework.beans.factory.annotation.Autowired
    private InspecaoService inspecao;

    @org.springframework.beans.factory.annotation.Autowired
    private EventoOportunidadeRepository eventos;

    /** Categoria da previsão de vendas (dono da oportunidade ou gestão). */
    public OportunidadeDto categoria(Long id, Oportunidade.Categoria categoria) {
        Oportunidade o = buscar(id);
        exigirAberta(o);
        if (categoria == null) throw new NegocioException(HttpStatus.BAD_REQUEST, "Escolha a categoria.");
        if (categoria != o.getCategoria()) {
            registrar(o, "Mudou a previsão para \"" + nomeCategoria(categoria) + "\".");
            o.setCategoria(categoria);
        }
        return OportunidadeDto.de(o);
    }

    public static String nomeCategoria(Oportunidade.Categoria c) {
        return switch (c) {
            case PIPELINE -> "Pipeline";
            case MELHOR_CASO -> "Melhor caso";
            case COMPROMISSO -> "Compromisso";
            case OMITIDA -> "Fora da previsão";
        };
    }

    /**
     * Ao avançar no funil, exige os campos obrigatórios da etapa de destino e das etapas puladas.
     * Voltar de etapa não exige nada. 422 com a lista do que falta.
     */
    private void exigirCamposParaEntrar(Oportunidade o, Etapa nova) {
        int de = o.getEtapa().getOrdem();
        if (nova.getOrdem() <= de) return;
        Set<String> exigidos = new LinkedHashSet<>();
        for (Etapa e : etapas.emOrdem()) {
            if (e.getOrdem() > de && e.getOrdem() <= nova.getOrdem()) exigidos.addAll(FunilService.chaves(e.getCamposObrigatorios()));
        }
        if (exigidos.isEmpty()) return;
        List<String> falta = camposOp.faltando(o, exigidos);
        if (!falta.isEmpty()) {
            throw new NegocioException(HttpStatus.UNPROCESSABLE_ENTITY,
                    "Para avançar para \"" + nova.getNome() + "\", preencha: " + String.join(", ", falta) + ".");
        }
    }

    /** Números dos cartões da tabela do CRM, com os mesmos filtros (menos o de status). */
    @Transactional(readOnly = true)
    public Resumo resumo(Filtro f) {
        List<Oportunidade> todas = repo.findAll(especificacao(f, EnumSet.allOf(Oportunidade.Status.class), false));
        long abertas = 0, ganhas = 0, perdidas = 0;
        BigDecimal total = BigDecimal.ZERO, aberto = BigDecimal.ZERO, ganho = BigDecimal.ZERO;
        for (Oportunidade o : todas) {
            total = total.add(o.getValor());
            switch (o.getStatus()) {
                case ABERTA -> { abertas++; aberto = aberto.add(o.getValor()); }
                case GANHA -> { ganhas++; ganho = ganho.add(o.getValor()); }
                case PERDIDA -> perdidas++;
            }
        }
        Integer conversao = ganhas + perdidas == 0 ? null : (int) Math.round(100.0 * ganhas / (ganhas + perdidas));
        return new Resumo(todas.size(), abertas, ganhas, perdidas, total, aberto, ganho, conversao);
    }

    @Transactional(readOnly = true)
    public List<String> produtos() {
        return repo.produtos();
    }

    private static Collection<Oportunidade.Status> statusDe(String status) {
        return switch (status == null ? "TODAS" : status.toUpperCase()) {
            case "ABERTA" -> List.of(Oportunidade.Status.ABERTA);
            case "GANHA" -> List.of(Oportunidade.Status.GANHA);
            case "PERDIDA" -> List.of(Oportunidade.Status.PERDIDA);
            default -> EnumSet.allOf(Oportunidade.Status.class);
        };
    }

    /** Consulta por Criteria: também passa pelo filtro de empresa do Hibernate. */
    private Specification<Oportunidade> especificacao(Filtro f, Collection<Oportunidade.Status> status, boolean paginada) {
        Acesso.Escopo resp = Acesso.Escopo.comFiltro(f.responsavelId());
        String q = Pagina.like(f.q());
        return (root, query, cb) -> {
            boolean contagem = query.getResultType() == Long.class || query.getResultType() == long.class;
            From<?, ?> org;
            if (contagem) {
                org = root.join("organizacao", JoinType.LEFT);
            } else {
                root.fetch("etapa");
                root.fetch("responsavel");
                org = (From<?, ?>) root.fetch("organizacao", JoinType.LEFT);
                query.orderBy(cb.desc(root.get("criadoEm")), cb.desc(root.get("id")));
            }
            List<Predicate> p = new ArrayList<>();
            p.add(root.get("status").in(status));
            if (!resp.todos()) p.add(root.get("responsavel").get("id").in(resp.ids()));
            if (f.etapaId() != null) p.add(cb.equal(root.get("etapa").get("id"), f.etapaId()));
            if (Referencias.texto(f.produto()) != null) p.add(cb.equal(cb.lower(root.get("produto")), f.produto().trim().toLowerCase()));
            if (f.de() != null) p.add(cb.greaterThanOrEqualTo(root.get("criadoEm"), f.de().atStartOfDay()));
            if (f.ate() != null) p.add(cb.lessThan(root.get("criadoEm"), f.ate().plusDays(1).atStartOfDay()));
            if (!"%".equals(q)) {
                p.add(cb.or(
                        cb.like(cb.lower(root.get("titulo")), q),
                        cb.like(cb.lower(cb.coalesce(root.get("codigoExterno"), "")), q),
                        cb.like(cb.lower(cb.coalesce(root.get("produto"), "")), q),
                        cb.like(cb.lower(cb.coalesce(org.get("nome"), "")), q),
                        cb.like(cb.coalesce(org.get("documento"), ""), q.replaceAll("[./-]", ""))));
            }
            return cb.and(p.toArray(Predicate[]::new));
        };
    }

    @Transactional(readOnly = true)
    public Detalhe detalhe(Long id) {
        Oportunidade o = buscar(id);
        return new Detalhe(OportunidadeDto.de(o, resumoAtividades(List.of(o)).get(o.getId())),
                historico.daOportunidade(id).stream().map(HistoricoDto::de).toList(),
                atividades.daOportunidade(id, Acesso.Escopo.visivel().todos(), Acesso.Escopo.visivel().ids()).stream().map(AtividadeDto::de).toList(),
                etapas.emOrdem().stream().map(FunilService.EtapaDto::de).toList());
    }

    public OportunidadeDto criar(OportunidadeReq r) {
        Etapa etapa = r.etapaId() != null ? refs.etapa(r.etapaId())
                : etapas.emOrdem().stream().findFirst().orElseThrow(() -> new NegocioException(HttpStatus.BAD_REQUEST, "Configure o funil antes."));
        Oportunidade o = new Oportunidade(r.titulo().trim(), etapa, refs.responsavel(r.responsavelId()));
        o.setValor(r.valor() == null ? BigDecimal.ZERO : r.valor());
        vincular(o, r.organizacaoId(), r.contatoId());
        o.setPrevisaoFechamento(r.previsaoFechamento());
        o.setOrigem(Referencias.texto(r.origem()));
        preencherComercial(o, r);
        o.setExtras(campos.aplicar(tech.vantia.crm.campo.CampoPersonalizado.Entidade.OPORTUNIDADE, null, r.extras()));
        repo.save(o);
        automacoes.aoEntrarEtapa(o);
        aposEditar(o, Set.of());
        registrar(o, "Criou a oportunidade em \"" + etapa.getNome() + "\"" + (o.getValor().signum() > 0 ? ", valor " + reais(o.getValor()) : "") + ".");
        inspecao.registrar(o, EventoOportunidade.Tipo.CRIADA, null, etapa.getNome(), null, o.getValor());
        return OportunidadeDto.de(o);
    }

    public OportunidadeDto atualizar(Long id, OportunidadeReq r) {
        Oportunidade o = buscar(id);
        List<String> mudancas = new ArrayList<>();
        Set<String> preenchidosAntes = camposOp.preenchidos(o);

        String titulo = r.titulo().trim();
        if (!titulo.equals(o.getTitulo())) { mudancas.add("título para \"" + titulo + "\""); o.setTitulo(titulo); }

        BigDecimal valor = r.valor() == null ? BigDecimal.ZERO : r.valor();
        if (valor.compareTo(o.getValor()) != 0) {
            mudancas.add("valor de " + reais(o.getValor()) + " para " + reais(valor));
            inspecao.valor(o, o.getValor(), valor);
            o.setValor(valor);
        }
        // A troca de etapa vai para o fim: os campos obrigatórios valem já com o que foi preenchido nesta edição.
        Etapa novaEtapa = r.etapaId() != null && !r.etapaId().equals(o.getEtapa().getId()) ? refs.etapa(r.etapaId()) : null;
        if (Acesso.veTudo() && r.responsavelId() != null && !r.responsavelId().equals(o.getResponsavel().getId())) {
            Usuario novo = refs.responsavel(r.responsavelId());
            mudancas.add("responsável de " + o.getResponsavel().getNome() + " para " + novo.getNome());
            o.setResponsavel(novo);
        }
        if (!Objects.equals(r.previsaoFechamento(), o.getPrevisaoFechamento())) {
            mudancas.add("previsão de fechamento para " + (r.previsaoFechamento() == null ? "(sem data)" : DATA.format(r.previsaoFechamento())));
            if (o.getStatus() == Oportunidade.Status.ABERTA) inspecao.previsao(o, o.getPrevisaoFechamento(), r.previsaoFechamento());
            o.setPrevisaoFechamento(r.previsaoFechamento());
        }
        Long orgAntes = o.getOrganizacao() == null ? null : o.getOrganizacao().getId();
        Long contatoAntes = o.getContato() == null ? null : o.getContato().getId();
        vincular(o, r.organizacaoId(), r.contatoId());
        Long orgDepois = o.getOrganizacao() == null ? null : o.getOrganizacao().getId();
        if (!Objects.equals(orgAntes, orgDepois)) {
            mudancas.add("empresa para " + (o.getOrganizacao() == null ? "(nenhuma)" : o.getOrganizacao().getNome()));
        }
        if (!Objects.equals(contatoAntes, r.contatoId())) {
            mudancas.add("contato para " + (o.getContato() == null ? "(nenhum)" : o.getContato().getNome()));
        }
        o.setOrigem(Referencias.texto(r.origem()));
        String produtoAntes = o.getProduto();
        preencherComercial(o, r);
        o.setExtras(campos.aplicar(tech.vantia.crm.campo.CampoPersonalizado.Entidade.OPORTUNIDADE, o.getExtras(), r.extras()));
        if (!Objects.equals(produtoAntes, o.getProduto())) {
            mudancas.add("produto para " + (o.getProduto() == null ? "(nenhum)" : o.getProduto()));
        }

        if (novaEtapa != null) {
            if (o.getStatus() == Oportunidade.Status.ABERTA) exigirCamposParaEntrar(o, novaEtapa);
            mudancas.add("etapa de \"" + o.getEtapa().getNome() + "\" para \"" + novaEtapa.getNome() + "\"");
            inspecao.etapa(o, o.getEtapa(), novaEtapa);
            o.setEtapa(novaEtapa);
        }

        if (!mudancas.isEmpty()) registrar(o, "Alterou " + String.join("; ", mudancas) + ".");
        if (novaEtapa != null) automacoes.aoEntrarEtapa(o);
        aposEditar(o, preenchidosAntes);
        return OportunidadeDto.de(o);
    }

    public OportunidadeDto mover(Long id, Long etapaId) {
        Oportunidade o = buscar(id);
        exigirAberta(o);
        Etapa nova = refs.etapa(etapaId);
        if (!nova.getId().equals(o.getEtapa().getId())) {
            exigirCamposParaEntrar(o, nova);
            registrar(o, "Moveu de \"" + o.getEtapa().getNome() + "\" para \"" + nova.getNome() + "\".");
            inspecao.etapa(o, o.getEtapa(), nova);
            o.setEtapa(nova);
            automacoes.aoEntrarEtapa(o);
        }
        return OportunidadeDto.de(o);
    }

    public OportunidadeDto ganhar(Long id) {
        Oportunidade o = buscar(id);
        exigirAberta(o);
        o.setStatus(Oportunidade.Status.GANHA);
        o.setFechadaEm(LocalDateTime.now());
        o.setMotivoPerda(null);
        registrar(o, "Marcou como GANHA (" + reais(o.getValor()) + ").");
        inspecao.registrar(o, EventoOportunidade.Tipo.GANHA, o.getEtapa().getNome(), null, null, o.getValor());
        organizacaoService.marcarComoCliente(o.getOrganizacao());
        automacoes.aoGanhar(o);
        return OportunidadeDto.de(o);
    }

    @org.springframework.beans.factory.annotation.Autowired
    private tech.vantia.crm.produto.ItemOportunidadeRepository itensProposta;

    @org.springframework.beans.factory.annotation.Autowired
    private tech.vantia.crm.automacao.AutomacaoService automacoes;

    @org.springframework.beans.factory.annotation.Autowired
    private tech.vantia.crm.anexo.AnexoRepository anexos;

    /** Venda ganha faz a empresa virar "Cliente ativo" no cadastro. */
    @org.springframework.beans.factory.annotation.Autowired
    private tech.vantia.crm.organizacao.OrganizacaoService organizacaoService;

    @org.springframework.beans.factory.annotation.Autowired
    private tech.vantia.crm.perda.MotivoPerdaService motivosPerda;

    /**
     * Motivo: um da lista da empresa (Configurações › Motivos de perda). Sem lista cadastrada, vale
     * texto livre. O detalhe é opcional e livre.
     */
    public OportunidadeDto perder(Long id, String motivo, String detalhe) {
        return perder(id, motivo, detalhe, true);
    }

    /** Integração: o motivo vem do outro CRM e é gravado como veio, sem exigir a lista. */
    public OportunidadeDto perderImportada(Long id, String motivo) {
        return perder(id, motivo, null, false);
    }

    private OportunidadeDto perder(Long id, String motivo, String detalhe, boolean daLista) {
        Oportunidade o = buscar(id);
        exigirAberta(o);
        String m = Referencias.texto(motivo);
        if (m == null) throw new NegocioException(HttpStatus.BAD_REQUEST, "Diga o motivo da perda.");
        List<String> lista = daLista ? motivosPerda.nomesAtivos() : List.of();
        if (!lista.isEmpty()) {
            String escolhido = m;
            m = lista.stream().filter(x -> x.equalsIgnoreCase(escolhido)).findFirst()
                    .orElseThrow(() -> new NegocioException(HttpStatus.BAD_REQUEST, "Escolha um motivo da lista."));
        }
        if (m.length() > 200) m = m.substring(0, 200);
        String d = Referencias.texto(detalhe);
        if (d != null && d.length() > 500) d = d.substring(0, 500);
        o.setStatus(Oportunidade.Status.PERDIDA);
        o.setFechadaEm(LocalDateTime.now());
        o.setMotivoPerda(m);
        o.setDetalhePerda(d);
        registrar(o, "Marcou como PERDIDA. Motivo: " + m + (d == null ? "" : " — " + d));
        inspecao.registrar(o, EventoOportunidade.Tipo.PERDIDA, o.getEtapa().getNome(), m, null, o.getValor());
        return OportunidadeDto.de(o);
    }

    public OportunidadeDto reabrir(Long id) {
        Oportunidade o = buscar(id);
        if (o.getStatus() == Oportunidade.Status.ABERTA) return OportunidadeDto.de(o);
        String antes = o.getStatus() == Oportunidade.Status.GANHA ? "ganha" : "perdida";
        o.setStatus(Oportunidade.Status.ABERTA);
        o.setFechadaEm(null);
        o.setMotivoPerda(null);
        o.setDetalhePerda(null);
        registrar(o, "Reabriu a oportunidade (estava " + antes + ").");
        inspecao.registrar(o, EventoOportunidade.Tipo.REABERTA, antes, o.getEtapa().getNome(), null, o.getValor());
        return OportunidadeDto.de(o);
    }

    public void excluir(Long id) {
        Acesso.exigirGestao();
        Oportunidade o = buscar(id);
        tech.vantia.crm.auditoria.AuditoriaService.anotar("EXCLUSAO", "Oportunidade #" + o.getId() + " " + o.getTitulo());
        atividades.daOportunidade(id, true, java.util.List.of(-1L)).forEach(a -> a.setOportunidade(null));
        historico.deleteAll(historico.daOportunidade(id));
        itensProposta.deleteAll(itensProposta.daOportunidade(id));
        anexos.apagarDaOportunidade(id);
        // Lead que tinha gerado esta oportunidade volta a ser só "qualificado".
        leads.daOportunidade(id).forEach(l -> {
            l.setOportunidadeId(null);
            l.setStatus(tech.vantia.crm.lead.Lead.Status.QUALIFICADO);
        });
        leads.flush();
        eventos.apagarDaOportunidade(id);
        repo.delete(o);
    }

    /** Busca respeitando empresa (Hibernate) e carteira (vendedor só vê as próprias). */
    public Oportunidade buscar(Long id) {
        Oportunidade o = repo.buscar(id).orElseThrow(() -> NegocioException.naoEncontrado("Oportunidade"));
        Acesso.exigirVer(o.getResponsavel(), "Oportunidade");
        return o;
    }

    /** Campos da tabela padrão (iguais aos que o Nexo puxa). O código externo é único por empresa. */
    private void preencherComercial(Oportunidade o, OportunidadeReq r) {
        String codigo = Referencias.texto(r.codigoExterno());
        if (codigo != null && !codigo.equals(o.getCodigoExterno())) {
            repo.porCodigoExterno(codigo).filter(outra -> !outra.getId().equals(o.getId())).ifPresent(outra -> {
                throw new NegocioException(HttpStatus.CONFLICT, "Já existe uma oportunidade com o código \"" + codigo + "\".");
            });
        }
        o.setCodigoExterno(codigo);
        o.setProduto(Referencias.texto(r.produto()));
        o.setTipo(Referencias.texto(r.tipo()));
        o.setMensalidade(r.mensalidade());
        o.setInstalacao(r.instalacao());
    }

    private void vincular(Oportunidade o, Long organizacaoId, Long contatoId) {
        Organizacao org = refs.organizacao(organizacaoId);
        Contato contato = refs.contato(contatoId);
        // Sem organização escolhida, herda a do contato.
        if (org == null && contato != null) org = contato.getOrganizacao();
        o.setOrganizacao(org);
        o.setContato(contato);
    }

    /** Linha no histórico da oportunidade (também usado pela proposta). */
    public void registrar(Oportunidade o, String texto) {
        historico.save(new HistoricoOportunidade(o, refs.eu(), texto));
    }

    private static void exigirAberta(Oportunidade o) {
        if (o.getStatus() != Oportunidade.Status.ABERTA) {
            throw new NegocioException(HttpStatus.CONFLICT, "Esta oportunidade está fechada. Reabra para mudar.");
        }
    }

    static String reais(BigDecimal v) {
        return NumberFormat.getCurrencyInstance(Locale.of("pt", "BR")).format(v);
    }
}
