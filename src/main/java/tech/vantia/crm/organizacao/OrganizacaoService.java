package tech.vantia.crm.organizacao;

import jakarta.persistence.criteria.JoinType;
import jakarta.persistence.criteria.Predicate;
import jakarta.validation.constraints.*;
import org.springframework.data.jpa.domain.Specification;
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
import tech.vantia.crm.contato.ContatoDto;
import tech.vantia.crm.contato.ContatoRepository;
import tech.vantia.crm.oportunidade.OportunidadeDto;
import tech.vantia.crm.oportunidade.OportunidadeRepository;
import tech.vantia.crm.relacionamento.*;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.*;

/** Cliente (empresa para quem a equipe vende): cadastro, pós-venda e ficha. */
@Service
@Transactional
public class OrganizacaoService {

    public record OrganizacaoReq(
            @NotBlank(message = "Informe a razão social.") @Size(max = 160, message = "Razão social muito longa.") String nome,
            @Size(max = 160, message = "Nome fantasia muito longo.") String nomeFantasia,
            @Size(max = 20, message = "CNPJ inválido.") String documento,
            Organizacao.Situacao situacao,
            @Size(max = 80, message = "Segmento muito longo.") String segmento,
            @Size(max = 30, message = "Telefone muito longo.") String telefone,
            @Email(message = "E-mail inválido.") @Size(max = 160) String email,
            @Size(max = 160, message = "Site muito longo.") String site,
            @Size(max = 300, message = "Endereço muito longo.") String endereco,
            @Size(max = 80, message = "Cidade muito longa.") String cidade,
            @Size(max = 2, message = "Use a sigla do estado (ex.: SP).") String uf,
            @Size(max = 2000, message = "Observações muito longas.") String observacoes,
            Long responsavelId,
            Map<String, Object> extras) { }

    public record PosVendaReq(
            String farol, String periodicidade, String statusPosVenda,
            @DecimalMin(value = "0", message = "Potencial inválido.") @Digits(integer = 13, fraction = 2, message = "Potencial inválido.") BigDecimal potencial,
            @DecimalMin(value = "0", message = "Share vai de 0 a 100.") @DecimalMax(value = "100", message = "Share vai de 0 a 100.") BigDecimal share,
            @Min(value = 0, message = "Quantidade inválida.") Integer quantidadePa,
            @Size(max = 3000, message = "Comentário muito longo.") String comentario) { }

    public record OrganizacaoDto(Long id, String nome, String nomeFantasia, String documento, Organizacao.Situacao situacao,
                                 String segmento, String telefone, String email, String site, String endereco,
                                 String cidade, String uf, String observacoes, Ref responsavel, LocalDate clienteDesde,
                                 String farol, String periodicidade, String statusPosVenda, BigDecimal potencial,
                                 BigDecimal share, Integer quantidadePa, String comentarioPosVenda,
                                 LocalDate ultimoContato, boolean foraDaPeriodicidade,
                                 LocalDateTime criadoEm, LocalDateTime atualizadoEm, Map<String, Object> extras) {
        public static OrganizacaoDto de(Organizacao o) {
            return new OrganizacaoDto(o.getId(), o.getNome(), o.getNomeFantasia(), o.getDocumento(), o.getSituacao(),
                    o.getSegmento(), o.getTelefone(), o.getEmail(), o.getSite(), o.getEndereco(), o.getCidade(), o.getUf(),
                    o.getObservacoes(), Ref.de(o.getResponsavel()), o.getClienteDesde(), o.getFarol(), o.getPeriodicidade(),
                    o.getStatusPosVenda(), o.getPotencial(), o.getShare(), o.getQuantidadePa(), o.getComentarioPosVenda(),
                    o.getUltimoContato(), OrganizacaoService.foraDaPeriodicidade(o), o.getCriadoEm(), o.getAtualizadoEm(),
                    tech.vantia.crm.comum.Extras.ler(o.getExtras()));
        }
    }

    public record RelacionamentoDto(Long id, LocalDate data, String tipo, String motivo, String descricao, Ref contato,
                                    Ref autor, boolean meu, LocalDateTime criadoEm, LocalDateTime editadoEm) { }

    public record AlteracaoDto(String campo, String antes, String depois, Ref autor, LocalDateTime data) { }

    public record OrganizacaoDetalhe(OrganizacaoDto organizacao, boolean podeEditarPosVenda, List<ContatoDto> contatos,
                                     List<RelacionamentoDto> relacionamentos, List<AlteracaoDto> alteracoes,
                                     List<OportunidadeDto> oportunidades, List<AtividadeDto> atividades,
                                     Ref matriz, List<Filial> filiais, Grupo grupo) { }

    public record Filial(Long id, String nome, String documento, String cidade, String uf, Organizacao.Situacao situacao) { }

    /** Totais da matriz com as filiais (só aparece quando há filiais). */
    public record Grupo(int empresas, long abertas, java.math.BigDecimal valorAberto, long ganhas, java.math.BigDecimal valorGanho) { }

    /** Define (ou tira, com null) a matriz desta empresa. Não pode ser ela mesma nem criar um ciclo. */
    public OrganizacaoDto definirMatriz(Long id, Long matrizId) {
        Organizacao o = buscar(id);
        if (matrizId == null) {
            if (o.getMatrizId() != null) registrarAlteracao(o, "matriz", nomeDe(o.getMatrizId()), null);
            o.setMatrizId(null);
            return OrganizacaoDto.de(o);
        }
        if (matrizId.equals(id)) throw new NegocioException(HttpStatus.BAD_REQUEST, "A empresa não pode ser matriz dela mesma.");
        Organizacao m = buscar(matrizId);
        Long atual = m.getMatrizId();
        for (int i = 0; atual != null && i < 20; i++) {
            if (atual.equals(id)) throw new NegocioException(HttpStatus.BAD_REQUEST, "\"" + m.getNome() + "\" já é filial desta empresa.");
            atual = repo.buscar(atual).map(Organizacao::getMatrizId).orElse(null);
        }
        if (!matrizId.equals(o.getMatrizId())) registrarAlteracao(o, "matriz", nomeDe(o.getMatrizId()), m.getNome());
        o.setMatrizId(matrizId);
        return OrganizacaoDto.de(o);
    }

    private String nomeDe(Long orgId) {
        return orgId == null ? null : repo.buscar(orgId).map(Organizacao::getNome).orElse(null);
    }

    /** Filtros da lista de clientes (como os do Pós Venda do Nexo). farol "SEM" = sem farol. */
    public record Filtro(String q, Long responsavelId, String situacao, String farol, boolean semContato30,
                         boolean foraDaPeriodicidade) { }

    public record Resumo(long total, Map<String, Long> porFarol, Map<String, Long> porSituacao, long semContato30,
                         long foraDaPeriodicidade) { }

    private final OrganizacaoRepository repo;
    private final ContatoRepository contatos;
    private final OportunidadeRepository oportunidades;
    private final AtividadeRepository atividades;
    private final RelacionamentoRepository relacionamentos;
    private final OrganizacaoAlteracaoRepository alteracoes;
    private final Referencias refs;

    /** Campos personalizados (valida e mistura os valores). */
    @org.springframework.beans.factory.annotation.Autowired
    private tech.vantia.crm.campo.CampoService campos;

    public OrganizacaoService(OrganizacaoRepository repo, ContatoRepository contatos, OportunidadeRepository oportunidades,
                              AtividadeRepository atividades, RelacionamentoRepository relacionamentos,
                              OrganizacaoAlteracaoRepository alteracoes, Referencias refs) {
        this.repo = repo;
        this.contatos = contatos;
        this.oportunidades = oportunidades;
        this.atividades = atividades;
        this.relacionamentos = relacionamentos;
        this.alteracoes = alteracoes;
        this.refs = refs;
    }

    // ---------- lista ----------

    @Transactional(readOnly = true)
    public Pagina<OrganizacaoDto> pesquisar(Filtro f, Integer pagina) {
        return Pagina.de(repo.findAll(especificacao(f), Pagina.pedir(pagina)), OrganizacaoDto::de);
    }

    @Transactional(readOnly = true)
    public Resumo resumo(Filtro f) {
        List<Organizacao> todas = repo.findAll(especificacao(new Filtro(f.q(), f.responsavelId(), f.situacao(), null, false, false)));
        Map<String, Long> porFarol = new LinkedHashMap<>();
        OpcoesCrm.FAROIS.forEach(x -> porFarol.put(x, 0L));
        porFarol.put("SEM", 0L);
        Map<String, Long> porSituacao = new LinkedHashMap<>();
        for (Organizacao.Situacao s : Organizacao.Situacao.values()) porSituacao.put(s.name(), 0L);
        long sem30 = 0, fora = 0;
        LocalDate corte30 = LocalDate.now().minusDays(30);
        for (Organizacao o : todas) {
            String fa = o.getFarol() == null || !porFarol.containsKey(o.getFarol()) ? "SEM" : o.getFarol();
            porFarol.merge(fa, 1L, Long::sum);
            porSituacao.merge(o.getSituacao().name(), 1L, Long::sum);
            if (o.getUltimoContato() == null || o.getUltimoContato().isBefore(corte30)) sem30++;
            if (foraDaPeriodicidade(o)) fora++;
        }
        return new Resumo(todas.size(), porFarol, porSituacao, sem30, fora);
    }

    static boolean foraDaPeriodicidade(Organizacao o) {
        Integer dias = o.getPeriodicidade() == null ? null : OpcoesCrm.PERIODICIDADES.get(o.getPeriodicidade());
        if (dias == null) return false;
        return o.getUltimoContato() == null || o.getUltimoContato().isBefore(LocalDate.now().minusDays(dias));
    }

    private Specification<Organizacao> especificacao(Filtro f) {
        String q = Pagina.like(f.q());
        String digitos = f.q() == null ? "" : f.q().replaceAll("\\D", "");
        return (root, query, cb) -> {
            boolean contagem = query.getResultType() == Long.class || query.getResultType() == long.class;
            if (!contagem) {
                root.fetch("responsavel", JoinType.LEFT);
                query.orderBy(cb.asc(cb.lower(root.get("nome"))));
            }
            List<Predicate> p = new ArrayList<>();
            if (f.responsavelId() != null) p.add(cb.equal(root.get("responsavel").get("id"), f.responsavelId()));
            if (Referencias.texto(f.situacao()) != null) {
                try { p.add(cb.equal(root.get("situacao"), Organizacao.Situacao.valueOf(f.situacao().toUpperCase()))); }
                catch (IllegalArgumentException e) { throw new NegocioException(HttpStatus.BAD_REQUEST, "Situação inválida."); }
            }
            if ("SEM".equalsIgnoreCase(f.farol())) p.add(cb.isNull(root.get("farol")));
            else if (Referencias.texto(f.farol()) != null) p.add(cb.equal(root.get("farol"), f.farol()));
            LocalDate hoje = LocalDate.now();
            if (f.semContato30()) {
                p.add(cb.or(cb.isNull(root.get("ultimoContato")), cb.lessThan(root.get("ultimoContato"), hoje.minusDays(30))));
            }
            if (f.foraDaPeriodicidade()) {
                List<Predicate> ou = new ArrayList<>();
                OpcoesCrm.PERIODICIDADES.forEach((nome, dias) -> ou.add(cb.and(
                        cb.equal(root.get("periodicidade"), nome),
                        cb.or(cb.isNull(root.get("ultimoContato")), cb.lessThan(root.get("ultimoContato"), hoje.minusDays(dias))))));
                p.add(cb.or(ou.toArray(Predicate[]::new)));
            }
            if (!"%".equals(q)) {
                List<Predicate> ou = new ArrayList<>(List.of(
                        cb.like(cb.lower(root.get("nome")), q),
                        cb.like(cb.lower(cb.coalesce(root.get("nomeFantasia"), "")), q),
                        cb.like(cb.lower(cb.coalesce(root.get("cidade"), "")), q)));
                if (digitos.length() >= 3) {
                    ou.add(cb.like(cb.coalesce(root.get("documento"), ""), "%" + digitos + "%"));
                    ou.add(cb.like(cb.coalesce(root.get("buscaTelefones"), ""), "%" + digitos + "%"));
                }
                p.add(cb.or(ou.toArray(Predicate[]::new)));
            }
            return cb.and(p.toArray(Predicate[]::new));
        };
    }

    // ---------- ficha ----------

    @Transactional(readOnly = true)
    public OrganizacaoDetalhe detalhe(Long id) {
        Organizacao o = buscar(id);
        Acesso.Escopo resp = Acesso.Escopo.visivel();
        Long eu = Acesso.eu().id();
        List<RelacionamentoDto> rels = relacionamentos.daOrganizacao(id).stream().map(r -> new RelacionamentoDto(
                r.getId(), r.getData(), r.getTipo(), r.getMotivo(), r.getDescricao(), Ref.de(r.getContato()),
                Ref.de(r.getUsuario()), r.getUsuario().getId().equals(eu), r.getCriadoEm(), r.getEditadoEm())).toList();
        List<AlteracaoDto> alts = alteracoes.daOrganizacao(id).stream().map(a -> new AlteracaoDto(
                a.getCampo(), a.getAntes(), a.getDepois(), Ref.de(a.getUsuario()), a.getCriadoEm())).toList();
        return new OrganizacaoDetalhe(OrganizacaoDto.de(o), podeEditarPosVenda(o),
                contatos.daOrganizacao(id).stream().map(ContatoDto::de).toList(), rels, alts,
                oportunidades.daOrganizacao(id, resp.todos(), resp.ids()).stream().map(OportunidadeDto::de).toList(),
                atividades.daOrganizacao(id, resp.todos(), resp.ids()).stream().map(AtividadeDto::de).toList(),
                o.getMatrizId() == null ? null : repo.buscar(o.getMatrizId()).map(Ref::de).orElse(null),
                repo.filiais(id).stream().map(f -> new Filial(f.getId(), f.getNome(), f.getDocumento(), f.getCidade(), f.getUf(), f.getSituacao())).toList(),
                grupo(o, resp));
    }

    /** Totais da matriz + filiais (respeitando a carteira de quem vê). null se não houver filiais. */
    private Grupo grupo(Organizacao o, Acesso.Escopo resp) {
        List<Organizacao> filiais = repo.filiais(o.getId());
        if (filiais.isEmpty()) return null;
        List<Long> ids = new ArrayList<>();
        ids.add(o.getId());
        filiais.forEach(f -> ids.add(f.getId()));
        long abertas = 0, ganhas = 0;
        java.math.BigDecimal vAberto = java.math.BigDecimal.ZERO, vGanho = java.math.BigDecimal.ZERO;
        for (Object[] l : oportunidades.totaisDasEmpresas(ids, resp.todos(), resp.ids())) {
            var st = (tech.vantia.crm.oportunidade.Oportunidade.Status) l[0];
            long n = ((Number) l[1]).longValue();
            java.math.BigDecimal v = new java.math.BigDecimal(l[2].toString());
            if (st == tech.vantia.crm.oportunidade.Oportunidade.Status.ABERTA) { abertas = n; vAberto = v; }
            if (st == tech.vantia.crm.oportunidade.Oportunidade.Status.GANHA) { ganhas = n; vGanho = v; }
        }
        return new Grupo(ids.size(), abertas, vAberto, ganhas, vGanho);
    }

    // ---------- cadastro ----------

    public OrganizacaoDto criar(OrganizacaoReq r) {
        exigirCnpjLivre(r.documento(), null);
        Organizacao o = new Organizacao(r.nome().trim());
        preencher(o, r);
        o.setExtras(campos.aplicar(tech.vantia.crm.campo.CampoPersonalizado.Entidade.CLIENTE, null, r.extras()));
        o.setResponsavel(refs.responsavel(r.responsavelId()));
        return OrganizacaoDto.de(repo.save(o));
    }

    public OrganizacaoDto atualizar(Long id, OrganizacaoReq r) {
        Organizacao o = buscar(id);
        exigirCnpjLivre(r.documento(), id);
        Organizacao.Situacao antes = o.getSituacao();
        o.setNome(r.nome().trim());
        preencher(o, r);
        o.setExtras(campos.aplicar(tech.vantia.crm.campo.CampoPersonalizado.Entidade.CLIENTE, o.getExtras(), r.extras()));
        if (antes != o.getSituacao()) registrarAlteracao(o, "situacao", antes.name(), o.getSituacao().name());
        if (Acesso.veTudo() && r.responsavelId() != null && (o.getResponsavel() == null || !o.getResponsavel().getId().equals(r.responsavelId()))) {
            String nomeAntes = o.getResponsavel() == null ? null : o.getResponsavel().getNome();
            o.setResponsavel(refs.responsavel(r.responsavelId()));
            registrarAlteracao(o, "responsavel", nomeAntes, o.getResponsavel().getNome());
        }
        return OrganizacaoDto.de(o);
    }

    /** Pós-venda (farol, periodicidade, status...). Grava "quem mudou o quê" campo a campo. */
    public OrganizacaoDto atualizarPosVenda(Long id, PosVendaReq r) {
        Organizacao o = buscar(id);
        if (!podeEditarPosVenda(o)) {
            throw new NegocioException(HttpStatus.FORBIDDEN, "Só o responsável pelo cliente ou um gestor altera o pós-venda.");
        }
        String farol = opcao(r.farol(), OpcoesCrm.FAROIS, "Farol");
        String periodicidade = opcao(r.periodicidade(), OpcoesCrm.PERIODICIDADES.keySet(), "Periodicidade");
        String status = opcao(r.statusPosVenda(), OpcoesCrm.MOTIVOS, "Status do pós-venda");
        mudar(o, "farol", o.getFarol(), farol, o::setFarol);
        mudar(o, "periodicidade", o.getPeriodicidade(), periodicidade, o::setPeriodicidade);
        mudar(o, "statusPosVenda", o.getStatusPosVenda(), status, o::setStatusPosVenda);
        mudarNumero(o, "potencial", o.getPotencial(), r.potencial(), o::setPotencial);
        mudarNumero(o, "share", o.getShare(), r.share(), o::setShare);
        if (!Objects.equals(o.getQuantidadePa(), r.quantidadePa())) {
            registrarAlteracao(o, "quantidadePa", str(o.getQuantidadePa()), str(r.quantidadePa()));
            o.setQuantidadePa(r.quantidadePa());
        }
        mudar(o, "comentario", o.getComentarioPosVenda(), Referencias.texto(r.comentario()), o::setComentarioPosVenda);
        return OrganizacaoDto.de(o);
    }

    public void excluir(Long id) {
        Acesso.exigirGestao();
        Organizacao o = buscar(id);
        tech.vantia.crm.auditoria.AuditoriaService.anotar("EXCLUSAO", "Cliente #" + o.getId() + " " + o.getNome());
        long ligados = contatos.contarDaOrganizacao(id) + oportunidades.contarDaOrganizacao(id)
                + atividades.contarDaOrganizacao(id) + relacionamentos.contarDaOrganizacao(id);
        if (ligados > 0) {
            throw new NegocioException(HttpStatus.CONFLICT,
                    "Este cliente tem contatos, oportunidades, atividades ou relacionamento. Para tirar da carteira, mude a situação para Inativo.");
        }
        alteracoes.deleteAll(alteracoes.daOrganizacao(id));
        em.createQuery("delete from Anexo a where a.organizacao = :o").setParameter("o", o).executeUpdate();
        em.createQuery("update Organizacao x set x.matrizId = null where x.matrizId = :id").setParameter("id", id).executeUpdate();
        repo.delete(o);
    }

    /** Venda ganha: o cliente vira ativo (e ganha a data "cliente desde"). */
    public void marcarComoCliente(Organizacao o) {
        if (o == null) return;
        if (o.getSituacao() != Organizacao.Situacao.CLIENTE) {
            registrarAlteracao(o, "situacao", o.getSituacao().name(), Organizacao.Situacao.CLIENTE.name());
            o.setSituacao(Organizacao.Situacao.CLIENTE);
        }
        if (o.getClienteDesde() == null) o.setClienteDesde(LocalDate.now());
    }

    public boolean podeEditarPosVenda(Organizacao o) {
        return Acesso.veTudo() || o.getResponsavel() == null || o.getResponsavel().getId().equals(Acesso.eu().id());
    }

    private void exigirCnpjLivre(String documento, Long proprioId) {
        String doc = Referencias.texto(documento) == null ? null : documento.replaceAll("\\D", "");
        if (doc == null || doc.isEmpty()) return;
        repo.porDocumento(doc).stream().filter(x -> !x.getId().equals(proprioId)).findFirst().ifPresent(x -> {
            throw new NegocioException(HttpStatus.CONFLICT, "Já existe um cliente com este CNPJ: " + x.getNome() + ".");
        });
    }

    private void preencher(Organizacao o, OrganizacaoReq r) {
        String doc = Referencias.texto(r.documento());
        o.setDocumento(doc == null ? null : Referencias.texto(doc.replaceAll("\\D", "")));
        o.setNomeFantasia(Referencias.texto(r.nomeFantasia()));
        if (r.situacao() != null) {
            o.setSituacao(r.situacao());
            if (r.situacao() == Organizacao.Situacao.CLIENTE && o.getClienteDesde() == null) o.setClienteDesde(LocalDate.now());
        }
        o.setSegmento(Referencias.texto(r.segmento()));
        o.setTelefone(Referencias.texto(r.telefone()));
        o.setEmail(Referencias.texto(r.email()));
        o.setSite(Referencias.texto(r.site()));
        o.setEndereco(Referencias.texto(r.endereco()));
        o.setCidade(Referencias.texto(r.cidade()));
        String uf = Referencias.texto(r.uf());
        o.setUf(uf == null ? null : uf.toUpperCase());
        o.setObservacoes(Referencias.texto(r.observacoes()));
    }

    private void mudar(Organizacao o, String campo, String antes, String depois, java.util.function.Consumer<String> set) {
        if (!Objects.equals(antes, depois)) {
            registrarAlteracao(o, campo, antes, depois);
            set.accept(depois);
        }
    }

    private void mudarNumero(Organizacao o, String campo, BigDecimal antes, BigDecimal depois,
                             java.util.function.Consumer<BigDecimal> set) {
        boolean igual = antes == null ? depois == null : depois != null && antes.compareTo(depois) == 0;
        if (!igual) {
            registrarAlteracao(o, campo, str(antes), str(depois));
            set.accept(depois);
        }
    }

    private void registrarAlteracao(Organizacao o, String campo, String antes, String depois) {
        alteracoes.save(new OrganizacaoAlteracao(o, campo, antes, depois, refs.eu()));
    }

    private static String opcao(String valor, Collection<String> validas, String nome) {
        String v = Referencias.texto(valor);
        if (v == null) return null;
        if (!validas.contains(v)) throw new NegocioException(HttpStatus.BAD_REQUEST, nome + " inválido(a): " + v);
        return v;
    }

    private static String str(Object v) {
        return v == null ? null : (v instanceof BigDecimal b ? b.stripTrailingZeros().toPlainString() : v.toString());
    }

    @jakarta.persistence.PersistenceContext
    private jakarta.persistence.EntityManager em;

    public record Mesclagem(OrganizacaoDto organizacao, int contatos, int oportunidades, int atividades, int leads,
                            int relacionamentos, int anexos) { }

    /**
     * Junta um cadastro duplicado no principal (só gestão): contatos, oportunidades, atividades,
     * leads, relacionamento, histórico e anexos passam para o principal; campos vazios do
     * principal são completados com os do duplicado; o duplicado é apagado.
     */
    public Mesclagem mesclar(Long principalId, Long duplicadoId) {
        Acesso.exigirGestao();
        if (duplicadoId == null || principalId.equals(duplicadoId)) {
            throw new NegocioException(HttpStatus.BAD_REQUEST, "Escolha outro cadastro para juntar a este.");
        }
        Organizacao p = buscar(principalId);
        Organizacao d = buscar(duplicadoId);
        String nomeDuplicado = d.getNome();
        String docDuplicado = d.getDocumento();
        int nContatos = mover("Contato", d, p);
        int nOps = mover("Oportunidade", d, p);
        int nAtiv = mover("Atividade", d, p);
        int nLeads = mover("Lead", d, p);
        int nRel = mover("Relacionamento", d, p);
        mover("OrganizacaoAlteracao", d, p);
        int nAnexos = mover("Anexo", d, p);

        // Completa o que o principal não tem.
        completar(p.getNomeFantasia(), d.getNomeFantasia(), p::setNomeFantasia);
        completar(p.getSegmento(), d.getSegmento(), p::setSegmento);
        completar(p.getTelefone(), d.getTelefone(), p::setTelefone);
        completar(p.getEmail(), d.getEmail(), p::setEmail);
        completar(p.getSite(), d.getSite(), p::setSite);
        completar(p.getEndereco(), d.getEndereco(), p::setEndereco);
        completar(p.getCidade(), d.getCidade(), p::setCidade);
        completar(p.getUf(), d.getUf(), p::setUf);
        completar(p.getPeriodicidade(), d.getPeriodicidade(), p::setPeriodicidade);
        completar(p.getFarol(), d.getFarol(), p::setFarol);
        if (p.getResponsavel() == null) p.setResponsavel(d.getResponsavel());
        if (d.getSituacao() == Organizacao.Situacao.CLIENTE && p.getSituacao() != Organizacao.Situacao.CLIENTE) {
            p.setSituacao(Organizacao.Situacao.CLIENTE);
        }
        if (d.getClienteDesde() != null && (p.getClienteDesde() == null || d.getClienteDesde().isBefore(p.getClienteDesde()))) {
            p.setClienteDesde(d.getClienteDesde());
        }
        if (d.getUltimoContato() != null && (p.getUltimoContato() == null || d.getUltimoContato().isAfter(p.getUltimoContato()))) {
            p.setUltimoContato(d.getUltimoContato());
        }
        if (d.getObservacoes() != null) {
            String obs = p.getObservacoes() == null ? d.getObservacoes() : p.getObservacoes() + "\n\n[De " + nomeDuplicado + "] " + d.getObservacoes();
            p.setObservacoes(obs.length() > 2000 ? obs.substring(0, 2000) : obs);
        }
        // Filiais do duplicado passam para o principal; a matriz do duplicado vale se o principal não tiver.
        em.createQuery("update Organizacao x set x.matrizId = :p where x.matrizId = :d")
                .setParameter("p", p.getId()).setParameter("d", d.getId()).executeUpdate();
        if (p.getMatrizId() == null && d.getMatrizId() != null && !d.getMatrizId().equals(p.getId())) p.setMatrizId(d.getMatrizId());
        if (d.getId().equals(p.getMatrizId())) p.setMatrizId(null);
        repo.delete(d);
        repo.flush();
        if (p.getDocumento() == null && docDuplicado != null) p.setDocumento(docDuplicado);
        registrarAlteracao(p, "mesclagem", nomeDuplicado + (docDuplicado == null ? "" : " (" + docDuplicado + ")"), p.getNome());
        return new Mesclagem(OrganizacaoDto.de(p), nContatos, nOps, nAtiv, nLeads, nRel, nAnexos);
    }

    private int mover(String entidade, Organizacao de, Organizacao para) {
        return em.createQuery("update " + entidade + " x set x.organizacao = :para where x.organizacao = :de")
                .setParameter("para", para).setParameter("de", de).executeUpdate();
    }

    private static void completar(String atual, String outro, java.util.function.Consumer<String> set) {
        if ((atual == null || atual.isBlank()) && outro != null && !outro.isBlank()) set.accept(outro);
    }

    private Organizacao buscar(Long id) {
        return repo.buscar(id).orElseThrow(() -> new NegocioException(HttpStatus.NOT_FOUND, "Cliente não encontrado."));
    }
}
