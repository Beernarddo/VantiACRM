package tech.vantia.crm.integracao;

import jakarta.validation.ConstraintViolation;
import jakarta.validation.Validator;
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionTemplate;
import tech.vantia.crm.comum.NegocioException;
import tech.vantia.crm.contato.Contato;
import tech.vantia.crm.contato.ContatoRepository;
import tech.vantia.crm.funil.Etapa;
import tech.vantia.crm.funil.EtapaRepository;
import tech.vantia.crm.lead.Lead;
import tech.vantia.crm.lead.LeadRepository;
import tech.vantia.crm.lead.LeadService;
import tech.vantia.crm.oportunidade.Oportunidade;
import tech.vantia.crm.oportunidade.OportunidadeDto;
import tech.vantia.crm.oportunidade.OportunidadeRepository;
import tech.vantia.crm.oportunidade.OportunidadeService;
import tech.vantia.crm.organizacao.Organizacao;
import tech.vantia.crm.organizacao.OrganizacaoRepository;
import tech.vantia.crm.usuario.Usuario;
import tech.vantia.crm.usuario.UsuarioRepository;

import java.math.BigDecimal;
import java.util.*;

/**
 * Porta de entrada única dos dados de fora (API de integração e planilha): cria ou atualiza
 * leads e oportunidades pelo código externo. Cada item roda na própria transação, então um
 * item com erro não desfaz os outros. Tudo passa pelos serviços normais (mesmas regras,
 * mesmo isolamento por empresa, mesmo histórico).
 */
@Service
public class RecebimentoService {

    /** Tudo texto: aceita número e data como vierem (planilha BR ou JSON). */
    public record LeadEntrada(String codigoExterno, String razaoSocial, String cnpj, String contatoNome, String telefone,
                              String email, String interesse, String status, String campanha, String origem,
                              String observacoes, String responsavel) { }

    public record OportunidadeEntrada(String codigoExterno, String titulo, String empresa, String cnpj, String contato,
                                      String telefone, String email, String produto, String tipo, String etapa,
                                      String status, String motivoPerda, String mensalidade, String instalacao,
                                      String valor, String previsaoFechamento, String origem, String responsavel) { }

    public enum Acao { CRIADO, ATUALIZADO, ERRO }

    public record Item(int linha, String codigoExterno, Long id, Acao acao, String erro) { }

    public record Resultado(int recebidos, int criados, int atualizados, int erros, List<Item> itens,
                            List<String> colunasIgnoradas) {
        static Resultado de(List<Item> itens, List<String> ignoradas) {
            int c = 0, a = 0, e = 0;
            for (Item i : itens) switch (i.acao()) { case CRIADO -> c++; case ATUALIZADO -> a++; case ERRO -> e++; }
            return new Resultado(itens.size(), c, a, e, itens, ignoradas);
        }
    }

    public static final int MAXIMO = 5000;

    private final LeadService leadService;
    private final LeadRepository leads;
    private final OportunidadeService opService;
    private final OportunidadeRepository oportunidades;
    private final OrganizacaoRepository organizacoes;
    private final ContatoRepository contatos;
    private final EtapaRepository etapas;
    private final UsuarioRepository usuarios;
    private final TransactionTemplate tx;
    private final Validator validator;

    public RecebimentoService(LeadService leadService, LeadRepository leads, OportunidadeService opService,
                              OportunidadeRepository oportunidades, OrganizacaoRepository organizacoes,
                              ContatoRepository contatos, EtapaRepository etapas, UsuarioRepository usuarios,
                              TransactionTemplate tx, Validator validator) {
        this.leadService = leadService;
        this.leads = leads;
        this.opService = opService;
        this.oportunidades = oportunidades;
        this.organizacoes = organizacoes;
        this.contatos = contatos;
        this.etapas = etapas;
        this.usuarios = usuarios;
        this.tx = tx;
        this.validator = validator;
    }

    // ---------- leads ----------

    public Resultado leads(List<LeadEntrada> entrada, List<String> ignoradas, int primeiraLinha) {
        exigirTamanho(entrada);
        List<Item> itens = new ArrayList<>();
        for (int i = 0; i < entrada.size(); i++) {
            LeadEntrada e = entrada.get(i);
            int linha = primeiraLinha + i;
            itens.add(executar(linha, e == null ? null : e.codigoExterno(), () -> gravarLead(e)));
        }
        return Resultado.de(itens, ignoradas);
    }

    private Object[] gravarLead(LeadEntrada e) {
        if (e == null) throw Texto.invalido("Item vazio.");
        String codigo = Texto.limpo(e.codigoExterno());
        Optional<Lead> existente = codigo == null ? Optional.empty() : leads.porCodigoExterno(codigo);
        Lead.Status status = statusLead(e.status());
        LeadService.LeadReq req = new LeadService.LeadReq(codigo, Texto.limpo(e.razaoSocial()), Texto.limpo(e.cnpj()),
                Texto.limpo(e.contatoNome()), Texto.limpo(e.telefone()), Texto.limpo(e.email()), Texto.limpo(e.interesse()),
                status, Texto.limpo(e.campanha()), Texto.limpo(e.origem()), Texto.limpo(e.observacoes()),
                responsavel(e.responsavel()), null);
        if (existente.isPresent()) {
            req = mesclar(req, leadService.detalhe(existente.get().getId()));
            validar(req);
            return new Object[]{leadService.atualizar(existente.get().getId(), req).id(), Acao.ATUALIZADO};
        }
        validar(req);
        return new Object[]{leadService.criar(req).id(), Acao.CRIADO};
    }

    /** Na atualização, campo que não veio mantém o valor atual. */
    private static LeadService.LeadReq mesclar(LeadService.LeadReq r, LeadService.LeadDto a) {
        return new LeadService.LeadReq(r.codigoExterno(), ou(r.razaoSocial(), a.razaoSocial()), ou(r.cnpj(), a.cnpj()),
                ou(r.contatoNome(), a.contatoNome()), ou(r.telefone(), a.telefone()), ou(r.email(), a.email()),
                ou(r.interesse(), a.interesse()), r.status(), ou(r.campanha(), a.campanha()), ou(r.origem(), a.origem()),
                ou(r.observacoes(), a.observacoes()), r.responsavelId(), null);
    }

    private static Lead.Status statusLead(String s) {
        String k = Texto.chave(s);
        if (k.isEmpty()) return null;
        return switch (k) {
            case "novo", "new", "aberto" -> Lead.Status.NOVO;
            case "emcontato", "contatado", "contato", "emandamento", "trabalhando" -> Lead.Status.EM_CONTATO;
            case "qualificado", "qualified" -> Lead.Status.QUALIFICADO;
            case "descartado", "perdido", "desqualificado", "seminteresse" -> Lead.Status.DESCARTADO;
            case "convertido" -> throw Texto.invalido("Status \"Convertido\" não se importa: use \"Gerar oportunidade\" no CRM.");
            default -> throw Texto.invalido("Status de lead desconhecido: " + s);
        };
    }

    // ---------- oportunidades ----------

    public Resultado oportunidades(List<OportunidadeEntrada> entrada, List<String> ignoradas, int primeiraLinha) {
        exigirTamanho(entrada);
        List<Item> itens = new ArrayList<>();
        for (int i = 0; i < entrada.size(); i++) {
            OportunidadeEntrada e = entrada.get(i);
            int linha = primeiraLinha + i;
            itens.add(executar(linha, e == null ? null : e.codigoExterno(), () -> gravarOportunidade(e)));
        }
        return Resultado.de(itens, ignoradas);
    }

    private Object[] gravarOportunidade(OportunidadeEntrada e) {
        if (e == null) throw Texto.invalido("Item vazio.");
        String codigo = Texto.limpo(e.codigoExterno());
        Optional<Oportunidade> existente = codigo == null ? Optional.empty() : oportunidades.porCodigoExterno(codigo);
        OportunidadeDto atual = existente.map(o -> opService.detalhe(o.getId()).oportunidade()).orElse(null);

        Organizacao org = organizacao(e.empresa(), e.cnpj(), e.telefone(), e.email());
        Contato contato = contato(e.contato(), org, e.telefone(), e.email());
        String produto = Texto.limpo(e.produto());
        String titulo = Texto.limpo(e.titulo());
        if (titulo == null && atual == null) {
            String nomeEmpresa = org != null ? org.getNome() : null;
            titulo = produto != null && nomeEmpresa != null ? produto + " - " + nomeEmpresa : ou(produto, nomeEmpresa);
            if (titulo == null) throw Texto.invalido("Informe o título, a empresa ou o produto.");
            if (titulo.length() > 160) titulo = titulo.substring(0, 160);
        }
        Long etapaId = etapa(e.etapa());

        OportunidadeService.OportunidadeReq req = new OportunidadeService.OportunidadeReq(
                ou(titulo, atual == null ? null : atual.titulo()),
                ou(Texto.numero(e.valor(), "valor"), atual == null ? null : atual.valor()),
                etapaId,
                org != null ? org.getId() : (atual != null && atual.organizacao() != null ? atual.organizacao().id() : null),
                contato != null ? contato.getId() : (atual != null && atual.contato() != null ? atual.contato().id() : null),
                responsavel(e.responsavel()),
                ou(Texto.data(e.previsaoFechamento(), "previsaoFechamento"), atual == null ? null : atual.previsaoFechamento()),
                ou(Texto.limpo(e.origem()), atual == null ? null : atual.origem()),
                codigo,
                ou(produto, atual == null ? null : atual.produto()),
                ou(Texto.limpo(e.tipo()), atual == null ? null : atual.tipo()),
                ou(Texto.numero(e.mensalidade(), "mensalidade"), atual == null ? null : atual.mensalidade()),
                ou(Texto.numero(e.instalacao(), "instalacao"), atual == null ? null : atual.instalacao()), null);
        validar(req);

        Long id;
        Acao acao;
        if (atual != null) {
            id = atual.id();
            if (atual.status() != Oportunidade.Status.ABERTA && etapaId != null) opService.reabrir(id);
            opService.atualizar(id, req);
            acao = Acao.ATUALIZADO;
        } else {
            id = opService.criar(req).id();
            acao = Acao.CRIADO;
        }
        aplicarStatus(id, e.status(), e.motivoPerda());
        return new Object[]{id, acao};
    }

    private void aplicarStatus(Long id, String status, String motivo) {
        String k = Texto.chave(status);
        if (k.isEmpty()) return;
        Oportunidade.Status alvo = switch (k) {
            case "aberta", "aberto", "emandamento", "andamento", "open" -> Oportunidade.Status.ABERTA;
            case "ganha", "ganho", "won", "fechada", "fechado", "vendida", "contratoassinado" -> Oportunidade.Status.GANHA;
            case "perdida", "perdido", "lost", "declinou", "declinada", "cancelada" -> Oportunidade.Status.PERDIDA;
            default -> throw Texto.invalido("Status de oportunidade desconhecido: " + status + " (use Aberta, Ganha ou Perdida)");
        };
        Oportunidade.Status agora = opService.detalhe(id).oportunidade().status();
        if (agora == alvo) return;
        if (agora != Oportunidade.Status.ABERTA) opService.reabrir(id);
        if (alvo == Oportunidade.Status.GANHA) opService.ganhar(id);
        if (alvo == Oportunidade.Status.PERDIDA) opService.perderImportada(id, ou(Texto.limpo(motivo), "Importada como perdida"));
    }

    /** Acha a empresa pelo CNPJ, depois pelo nome; se não achar e tiver nome, cadastra. */
    private Organizacao organizacao(String nome, String cnpj, String telefone, String email) {
        String doc = Texto.limpo(cnpj) == null ? null : cnpj.replaceAll("\\D", "");
        if (doc != null && doc.isEmpty()) doc = null;
        String n = Texto.limpo(nome);
        if (doc != null) {
            List<Organizacao> achadas = organizacoes.porDocumento(doc);
            if (!achadas.isEmpty()) return achadas.get(0);
        }
        if (n != null) {
            List<Organizacao> porNome = organizacoes.porNome(n.toLowerCase());
            if (!porNome.isEmpty()) return porNome.get(0);
        }
        if (n == null && doc == null) return null;
        if (n == null) throw Texto.invalido("Empresa com CNPJ " + doc + " não está cadastrada: informe o nome da empresa.");
        if (n.length() > 160) n = n.substring(0, 160);
        Organizacao o = new Organizacao(n);
        o.setDocumento(doc);
        o.setTelefone(Texto.limpo(telefone));
        o.setEmail(Texto.limpo(email));
        return organizacoes.save(o);
    }

    private Contato contato(String nome, Organizacao org, String telefone, String email) {
        String n = Texto.limpo(nome);
        if (n == null) return null;
        if (org != null) {
            for (Contato c : contatos.daOrganizacao(org.getId())) {
                if (Texto.chave(c.getNome()).equals(Texto.chave(n))) return c;
            }
        }
        Contato c = new Contato(n.length() > 120 ? n.substring(0, 120) : n);
        c.setOrganizacao(org);
        c.setTelefone(Texto.limpo(telefone));
        c.setEmail(Texto.limpo(email));
        return contatos.save(c);
    }

    private Long etapa(String nome) {
        String k = Texto.chave(nome);
        if (k.isEmpty()) return null;
        for (Etapa e : etapas.emOrdem()) if (Texto.chave(e.getNome()).equals(k)) return e.getId();
        throw Texto.invalido("Etapa \"" + nome + "\" não existe no funil (Configurações > Conta e funil).");
    }

    /** Responsável por e-mail ou pelo nome exato de um usuário ativo. Vazio = quem envia. */
    private Long responsavel(String quem) {
        String q = Texto.limpo(quem);
        if (q == null) return null;
        if (q.contains("@")) {
            return usuarios.findByEmail(Usuario.normalizarEmail(q)).filter(Usuario::isAtivo).map(Usuario::getId)
                    .orElseThrow(() -> Texto.invalido("Responsável não encontrado: " + q));
        }
        String k = Texto.chave(q);
        return usuarios.findAllByOrderByNomeAsc().stream().filter(Usuario::isAtivo)
                .filter(u -> Texto.chave(u.getNome()).equals(k)).map(Usuario::getId).findFirst()
                .orElseThrow(() -> Texto.invalido("Responsável não encontrado: " + q + " (use o e-mail do usuário)"));
    }

    // ---------- comum ----------

    private Item executar(int linha, String codigo, java.util.function.Supplier<Object[]> acao) {
        try {
            Object[] r = tx.execute(s -> acao.get());
            return new Item(linha, Texto.limpo(codigo), (Long) r[0], (Acao) r[1], null);
        } catch (NegocioException e) {
            return new Item(linha, Texto.limpo(codigo), null, Acao.ERRO, e.getMessage());
        } catch (org.springframework.dao.DataIntegrityViolationException e) {
            return new Item(linha, Texto.limpo(codigo), null, Acao.ERRO, "Dado repetido ou inválido para o banco.");
        } catch (RuntimeException e) {
            log.error("Erro inesperado no recebimento (linha {})", linha, e);
            return new Item(linha, Texto.limpo(codigo), null, Acao.ERRO, "Erro inesperado nesta linha.");
        }
    }

    private static final org.slf4j.Logger log = org.slf4j.LoggerFactory.getLogger(RecebimentoService.class);

    private void validar(Object req) {
        Set<ConstraintViolation<Object>> v = validator.validate(req);
        if (!v.isEmpty()) throw Texto.invalido(v.iterator().next().getMessage());
    }

    private static void exigirTamanho(List<?> entrada) {
        if (entrada == null || entrada.isEmpty()) throw Texto.invalido("Nenhum registro recebido.");
        if (entrada.size() > MAXIMO) throw Texto.invalido("Máximo de " + MAXIMO + " registros por envio.");
    }

    private static <T> T ou(T a, T b) {
        return a != null ? a : b;
    }
}
