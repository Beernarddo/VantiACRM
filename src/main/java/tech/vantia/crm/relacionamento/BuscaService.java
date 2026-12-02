package tech.vantia.crm.relacionamento;

import jakarta.persistence.criteria.JoinType;
import jakarta.persistence.criteria.Predicate;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.jpa.domain.Specification;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import tech.vantia.crm.auth.Acesso;
import tech.vantia.crm.comum.Pagina;
import tech.vantia.crm.comum.Ref;
import tech.vantia.crm.contato.ContatoDto;
import tech.vantia.crm.contato.ContatoService;
import tech.vantia.crm.lead.Lead;
import tech.vantia.crm.lead.LeadRepository;
import tech.vantia.crm.organizacao.OrganizacaoService;

import java.util.ArrayList;
import java.util.List;

/**
 * Prospecção > Buscar: procura de uma vez em clientes, leads e contatos, por nome, CNPJ,
 * e-mail ou telefone (só os dígitos). Serve para não prospectar quem já está na base: mostra
 * que o lead existe e de quem é, mesmo quando é de outro vendedor (sem abrir o registro).
 */
@Service
@Transactional(readOnly = true)
public class BuscaService {

    public record LeadAchado(Long id, String razaoSocial, String cnpj, String contatoNome, String telefone,
                             Lead.Status status, Ref responsavel, boolean podeAbrir) { }

    public record Resultado(String q, List<OrganizacaoService.OrganizacaoDto> clientes, List<LeadAchado> leads,
                            List<ContatoDto> contatos) { }

    private static final int LIMITE = 10;

    private final OrganizacaoService organizacoes;
    private final ContatoService contatos;
    private final LeadRepository leads;

    public BuscaService(OrganizacaoService organizacoes, ContatoService contatos, LeadRepository leads) {
        this.organizacoes = organizacoes;
        this.contatos = contatos;
        this.leads = leads;
    }

    public Resultado buscar(String q) {
        String termo = q == null ? "" : q.trim();
        if (termo.length() < 2) return new Resultado(termo, List.of(), List.of(), List.of());
        var clientes = organizacoes.pesquisar(new OrganizacaoService.Filtro(termo, null, null, null, false, false), 0)
                .itens().stream().limit(LIMITE).toList();
        var pessoas = contatos.pesquisar(termo, 0).itens().stream().limit(LIMITE).toList();
        Long eu = Acesso.eu().id();
        boolean veTudo = Acesso.veTudo();
        var achados = leads.findAll(especificacao(termo), PageRequest.of(0, LIMITE)).getContent().stream()
                .map(l -> new LeadAchado(l.getId(), l.getRazaoSocial(), l.getCnpj(), l.getContatoNome(), l.getTelefone(),
                        l.getStatus(), Ref.de(l.getResponsavel()), veTudo || l.getResponsavel().getId().equals(eu)))
                .toList();
        return new Resultado(termo, clientes, achados, pessoas);
    }

    private static Specification<Lead> especificacao(String termo) {
        String q = Pagina.like(termo);
        String digitos = termo.replaceAll("\\D", "");
        return (root, query, cb) -> {
            if (query.getResultType() != Long.class && query.getResultType() != long.class) {
                root.fetch("responsavel", JoinType.LEFT);
                query.orderBy(cb.desc(root.get("criadoEm")));
            }
            List<Predicate> ou = new ArrayList<>(List.of(
                    cb.like(cb.lower(root.get("razaoSocial")), q),
                    cb.like(cb.lower(cb.coalesce(root.get("contatoNome"), "")), q),
                    cb.like(cb.lower(cb.coalesce(root.get("email"), "")), q)));
            if (digitos.length() >= 3) {
                ou.add(cb.like(cb.coalesce(root.get("cnpj"), ""), "%" + digitos + "%"));
                ou.add(cb.like(cb.coalesce(root.get("buscaTelefone"), ""), "%" + digitos + "%"));
            }
            return cb.or(ou.toArray(Predicate[]::new));
        };
    }
}
