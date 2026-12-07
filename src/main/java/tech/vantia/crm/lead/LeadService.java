package tech.vantia.crm.lead;

import jakarta.persistence.criteria.JoinType;
import jakarta.persistence.criteria.Predicate;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.Digits;
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import org.springframework.data.jpa.domain.Specification;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import tech.vantia.crm.auth.Acesso;
import tech.vantia.crm.comum.NegocioException;
import tech.vantia.crm.comum.Pagina;
import tech.vantia.crm.comum.Ref;
import tech.vantia.crm.comum.Referencias;
import tech.vantia.crm.contato.Contato;
import tech.vantia.crm.contato.ContatoRepository;
import tech.vantia.crm.oportunidade.OportunidadeDto;
import tech.vantia.crm.oportunidade.OportunidadeRepository;
import tech.vantia.crm.oportunidade.OportunidadeService;
import tech.vantia.crm.organizacao.Organizacao;
import tech.vantia.crm.organizacao.OrganizacaoRepository;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.*;

@Service
@Transactional
public class LeadService {

    public record LeadReq(
            @Size(max = 80, message = "Código externo muito longo.") String codigoExterno,
            @NotBlank(message = "Informe a razão social.") @Size(max = 160, message = "Razão social muito longa.") String razaoSocial,
            @Size(max = 20, message = "CNPJ inválido.") String cnpj,
            @Size(max = 120, message = "Nome do contato muito longo.") String contatoNome,
            @Size(max = 30, message = "Telefone muito longo.") String telefone,
            @Email(message = "E-mail inválido.") @Size(max = 160) String email,
            @Size(max = 120, message = "Interesse muito longo.") String interesse,
            Lead.Status status,
            @Size(max = 80, message = "Campanha muito longa.") String campanha,
            @Size(max = 60, message = "Origem muito longa.") String origem,
            @Size(max = 2000, message = "Observações muito longas.") String observacoes,
            Long responsavelId,
            Map<String, Object> extras) { }

    /** Dados opcionais da oportunidade gerada a partir do lead. */
    public record ConverterReq(Long etapaId,
                               @DecimalMin(value = "0", message = "Valor inválido.") @Digits(integer = 13, fraction = 2) BigDecimal valor,
                               @DecimalMin(value = "0", message = "Valor inválido.") @Digits(integer = 13, fraction = 2) BigDecimal mensalidade,
                               @DecimalMin(value = "0", message = "Valor inválido.") @Digits(integer = 13, fraction = 2) BigDecimal instalacao,
                               @Size(max = 30) String tipo,
                               LocalDate previsaoFechamento) { }

    public record LeadDto(Long id, String codigoExterno, String razaoSocial, String cnpj, String contatoNome,
                          String telefone, String email, String interesse, Lead.Status status, String campanha,
                          String origem, String observacoes, Ref responsavel, Ref organizacao, Long oportunidadeId,
                          LocalDateTime criadoEm, LocalDateTime atualizadoEm, Map<String, Object> extras, Integer pontuacao) {
        static LeadDto de(Lead l, List<RegraPontuacao> regras) {
            return new LeadDto(l.getId(), l.getCodigoExterno(), l.getRazaoSocial(), l.getCnpj(), l.getContatoNome(),
                    l.getTelefone(), l.getEmail(), l.getInteresse(), l.getStatus(), l.getCampanha(), l.getOrigem(),
                    l.getObservacoes(), Ref.de(l.getResponsavel()), Ref.de(l.getOrganizacao()), l.getOportunidadeId(),
                    l.getCriadoEm(), l.getAtualizadoEm(), tech.vantia.crm.comum.Extras.ler(l.getExtras()),
                    PontuacaoService.nota(l, regras));
        }
    }

    @org.springframework.beans.factory.annotation.Autowired
    private PontuacaoService pontuacao;

    @org.springframework.beans.factory.annotation.Autowired
    private tech.vantia.crm.distribuicao.DistribuicaoService distribuicao;

    private LeadDto dto(Lead l) {
        return LeadDto.de(l, pontuacao.regras());
    }

    /** Lista ordenada pela nota (maior primeiro). Ordena em memória até 5000 leads do filtro. */
    @Transactional(readOnly = true)
    public Pagina<LeadDto> pesquisarPorNota(Filtro f, Integer pagina) {
        List<RegraPontuacao> regras = pontuacao.regras();
        List<LeadDto> todos = repo.findAll(especificacao(f, true), org.springframework.data.domain.PageRequest.of(0, 5000))
                .map(l -> LeadDto.de(l, regras)).getContent().stream()
                .sorted(Comparator.comparing((LeadDto d) -> d.pontuacao() == null ? -1 : d.pontuacao()).reversed()).toList();
        var pedido = Pagina.pedir(pagina);
        int ini = (int) Math.min(pedido.getOffset(), todos.size());
        int fim = Math.min(ini + pedido.getPageSize(), todos.size());
        return Pagina.de(new org.springframework.data.domain.PageImpl<>(todos.subList(ini, fim), pedido, todos.size()), d -> d);
    }

    public record Filtro(String status, String q, Long responsavelId, String interesse, String campanha,
                         LocalDate de, LocalDate ate) { }

    public record Resumo(long total, long novos, long emContato, long qualificados, long convertidos,
                         long descartados, Integer conversao) { }

    private final LeadRepository repo;
    private final OrganizacaoRepository organizacoes;
    private final ContatoRepository contatos;
    private final OportunidadeService oportunidades;
    private final OportunidadeRepository oportunidadeRepo;
    private final Referencias refs;

    /** Campos personalizados (valida e mistura os valores). */
    @org.springframework.beans.factory.annotation.Autowired
    private tech.vantia.crm.campo.CampoService campos;

    public LeadService(LeadRepository repo, OrganizacaoRepository organizacoes, ContatoRepository contatos,
                       OportunidadeService oportunidades, OportunidadeRepository oportunidadeRepo, Referencias refs) {
        this.repo = repo;
        this.organizacoes = organizacoes;
        this.contatos = contatos;
        this.oportunidades = oportunidades;
        this.oportunidadeRepo = oportunidadeRepo;
        this.refs = refs;
    }

    @Transactional(readOnly = true)
    public Pagina<LeadDto> pesquisar(Filtro f, Integer pagina) {
        List<RegraPontuacao> regras = pontuacao.regras();
        return Pagina.de(repo.findAll(especificacao(f, true), Pagina.pedir(pagina)), l -> LeadDto.de(l, regras));
    }

    @Transactional(readOnly = true)
    public Resumo resumo(Filtro f) {
        List<Lead> todos = repo.findAll(especificacao(new Filtro(null, f.q(), f.responsavelId(), f.interesse(), f.campanha(), f.de(), f.ate()), false));
        Map<Lead.Status, Long> n = new EnumMap<>(Lead.Status.class);
        for (Lead.Status s : Lead.Status.values()) n.put(s, 0L);
        todos.forEach(l -> n.merge(l.getStatus(), 1L, Long::sum));
        long fechados = n.get(Lead.Status.CONVERTIDO) + n.get(Lead.Status.DESCARTADO);
        Integer conversao = fechados == 0 ? null : (int) Math.round(100.0 * n.get(Lead.Status.CONVERTIDO) / fechados);
        return new Resumo(todos.size(), n.get(Lead.Status.NOVO), n.get(Lead.Status.EM_CONTATO), n.get(Lead.Status.QUALIFICADO),
                n.get(Lead.Status.CONVERTIDO), n.get(Lead.Status.DESCARTADO), conversao);
    }

    @Transactional(readOnly = true)
    public Map<String, List<String>> opcoes() {
        return Map.of("interesses", repo.interesses(), "campanhas", repo.campanhas());
    }

    @Transactional(readOnly = true)
    public LeadDto detalhe(Long id) {
        return dto(buscar(id));
    }

    public LeadDto criar(LeadReq r) {
        // Sem responsável escolhido por gestão/admin/integração: rodízio de leads (se houver regra que sirva).
        tech.vantia.crm.usuario.Usuario rodizio = r.responsavelId() == null && Acesso.veTudo()
                ? distribuicao.escolher(r.origem(), r.campanha(), r.interesse()) : null;
        Lead l = new Lead(r.razaoSocial().trim(), rodizio != null ? rodizio : refs.responsavel(r.responsavelId()));
        preencher(l, r);
        if (r.status() != null && r.status() != Lead.Status.CONVERTIDO) l.setStatus(r.status());
        return dto(repo.save(l));
    }

    public LeadDto atualizar(Long id, LeadReq r) {
        Lead l = buscar(id);
        l.setRazaoSocial(r.razaoSocial().trim());
        preencher(l, r);
        if (Acesso.veTudo() && r.responsavelId() != null) l.setResponsavel(refs.responsavel(r.responsavelId()));
        // CONVERTIDO só pela conversão; e lead convertido não volta de status pela edição.
        if (r.status() != null && r.status() != Lead.Status.CONVERTIDO && l.getStatus() != Lead.Status.CONVERTIDO) {
            l.setStatus(r.status());
        }
        return dto(l);
    }

    public void excluir(Long id) {
        Lead l = buscar(id);
        if (l.getStatus() == Lead.Status.CONVERTIDO) {
            throw new NegocioException(HttpStatus.CONFLICT, "Lead já convertido em oportunidade não pode ser excluído.");
        }
        repo.delete(l);
        tech.vantia.crm.auditoria.AuditoriaService.anotar("EXCLUSAO", "Lead #" + l.getId() + " " + l.getRazaoSocial());
    }

    /**
     * Gera a oportunidade a partir do lead: acha a empresa pelo CNPJ (ou cadastra), cria o
     * contato (se o lead tiver nome de contato) e a oportunidade, e marca o lead CONVERTIDO.
     */
    public OportunidadeDto converter(Long id, ConverterReq r) {
        Lead l = buscar(id);
        if (l.getStatus() == Lead.Status.CONVERTIDO) {
            throw new NegocioException(HttpStatus.CONFLICT, "Este lead já virou oportunidade.");
        }
        Organizacao org = l.getOrganizacao();
        String cnpj = l.getCnpj();
        if (org == null && cnpj != null) org = organizacoes.porDocumento(cnpj).stream().findFirst().orElse(null);
        if (org == null) {
            org = new Organizacao(l.getRazaoSocial());
            org.setDocumento(cnpj);
            org.setTelefone(l.getTelefone());
            org.setEmail(l.getEmail());
            org.setResponsavel(l.getResponsavel());
            organizacoes.save(org);
        }
        Contato contato = null;
        if (l.getContatoNome() != null) {
            contato = new Contato(l.getContatoNome());
            contato.setTelefone(l.getTelefone());
            contato.setEmail(l.getEmail());
            contato.setOrganizacao(org);
            contato.setResponsavel(l.getResponsavel());
            contatos.save(contato);
        }
        String titulo = (l.getInteresse() != null ? l.getInteresse() + " - " : "") + l.getRazaoSocial();
        if (titulo.length() > 160) titulo = titulo.substring(0, 160);
        r = r == null ? new ConverterReq(null, null, null, null, null, null) : r;
        OportunidadeDto op = oportunidades.criar(new OportunidadeService.OportunidadeReq(titulo, r.valor(), r.etapaId(),
                org.getId(), contato == null ? null : contato.getId(), l.getResponsavel().getId(), r.previsaoFechamento(),
                l.getOrigem() != null ? l.getOrigem() : l.getCampanha(), null, l.getInteresse(), r.tipo(),
                r.mensalidade(), r.instalacao(), null));
        var criada = oportunidadeRepo.findById(op.id()).orElseThrow();
        criada.setLeadId(l.getId());
        l.setOrganizacao(org);
        l.setOportunidadeId(op.id());
        l.setStatus(Lead.Status.CONVERTIDO);
        return OportunidadeDto.de(criada);
    }

    private void preencher(Lead l, LeadReq r) {
        String codigo = Referencias.texto(r.codigoExterno());
        if (codigo != null && !codigo.equals(l.getCodigoExterno())) {
            repo.porCodigoExterno(codigo).filter(outro -> !outro.getId().equals(l.getId())).ifPresent(outro -> {
                throw new NegocioException(HttpStatus.CONFLICT, "Já existe um lead com o código \"" + codigo + "\".");
            });
        }
        l.setCodigoExterno(codigo);
        String cnpj = Referencias.texto(r.cnpj());
        l.setCnpj(cnpj == null ? null : cnpj.replaceAll("\\D", ""));
        l.setContatoNome(Referencias.texto(r.contatoNome()));
        l.setTelefone(Referencias.texto(r.telefone()));
        l.setEmail(Referencias.texto(r.email()));
        l.setInteresse(Referencias.texto(r.interesse()));
        l.setCampanha(Referencias.texto(r.campanha()));
        l.setOrigem(Referencias.texto(r.origem()));
        l.setObservacoes(Referencias.texto(r.observacoes()));
        l.setExtras(campos.aplicar(tech.vantia.crm.campo.CampoPersonalizado.Entidade.LEAD, l.getExtras(), r.extras()));
    }

    private Lead buscar(Long id) {
        Lead l = repo.buscar(id).orElseThrow(() -> NegocioException.naoEncontrado("Lead"));
        Acesso.exigirVer(l.getResponsavel(), "Lead");
        return l;
    }

    private Specification<Lead> especificacao(Filtro f, boolean paginada) {
        Acesso.Escopo resp = Acesso.Escopo.comFiltro(f.responsavelId());
        String q = Pagina.like(f.q());
        Lead.Status status = parseStatus(f.status());
        return (root, query, cb) -> {
            boolean contagem = query.getResultType() == Long.class || query.getResultType() == long.class;
            if (!contagem) {
                root.fetch("responsavel");
                root.fetch("organizacao", JoinType.LEFT);
                query.orderBy(cb.desc(root.get("criadoEm")), cb.desc(root.get("id")));
            }
            List<Predicate> p = new ArrayList<>();
            if (status != null) p.add(cb.equal(root.get("status"), status));
            if (!resp.todos()) p.add(root.get("responsavel").get("id").in(resp.ids()));
            if (Referencias.texto(f.interesse()) != null) p.add(cb.equal(cb.lower(root.get("interesse")), f.interesse().trim().toLowerCase()));
            if (Referencias.texto(f.campanha()) != null) p.add(cb.equal(cb.lower(root.get("campanha")), f.campanha().trim().toLowerCase()));
            if (f.de() != null) p.add(cb.greaterThanOrEqualTo(root.get("criadoEm"), f.de().atStartOfDay()));
            if (f.ate() != null) p.add(cb.lessThan(root.get("criadoEm"), f.ate().plusDays(1).atStartOfDay()));
            if (!"%".equals(q)) {
                p.add(cb.or(
                        cb.like(cb.lower(root.get("razaoSocial")), q),
                        cb.like(cb.lower(cb.coalesce(root.get("codigoExterno"), "")), q),
                        cb.like(cb.lower(cb.coalesce(root.get("contatoNome"), "")), q),
                        cb.like(cb.lower(cb.coalesce(root.get("email"), "")), q),
                        cb.like(cb.coalesce(root.get("telefone"), ""), q),
                        cb.like(cb.coalesce(root.get("cnpj"), ""), q.replaceAll("[./-]", ""))));
            }
            return cb.and(p.toArray(Predicate[]::new));
        };
    }

    private static Lead.Status parseStatus(String s) {
        if (s == null || s.isBlank() || s.equalsIgnoreCase("TODOS")) return null;
        try { return Lead.Status.valueOf(s.toUpperCase()); }
        catch (IllegalArgumentException e) { throw new NegocioException(HttpStatus.BAD_REQUEST, "Status de lead inválido."); }
    }
}
