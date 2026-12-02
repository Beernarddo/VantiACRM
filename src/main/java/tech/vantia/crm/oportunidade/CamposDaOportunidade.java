package tech.vantia.crm.oportunidade;

import org.springframework.stereotype.Component;
import tech.vantia.crm.campo.CampoPersonalizado;
import tech.vantia.crm.campo.CampoService;
import tech.vantia.crm.comum.Extras;
import tech.vantia.crm.produto.ItemOportunidadeRepository;

import java.math.BigDecimal;
import java.util.*;

/**
 * Campos da oportunidade que podem ser exigidos numa etapa do funil ou disparar uma automação
 * ("quando preencher X"). Chaves fixas (valor, organizacao...) e "c{id}" para campos personalizados.
 */
@Component
public class CamposDaOportunidade {

    public record Campo(String chave, String nome) { }

    private static final Map<String, String> FIXOS = new LinkedHashMap<>();
    static {
        FIXOS.put("valor", "Valor");
        FIXOS.put("organizacao", "Empresa");
        FIXOS.put("contato", "Contato");
        FIXOS.put("previsaoFechamento", "Previsão de fechamento");
        FIXOS.put("produto", "Produto");
        FIXOS.put("itens", "Itens da proposta");
    }

    private final CampoService campos;
    private final ItemOportunidadeRepository itens;

    public CamposDaOportunidade(CampoService campos, ItemOportunidadeRepository itens) {
        this.campos = campos;
        this.itens = itens;
    }

    /** Todos os campos que podem ser usados nas regras, com o nome para mostrar. */
    public List<Campo> disponiveis() {
        List<Campo> lista = new ArrayList<>();
        FIXOS.forEach((k, v) -> lista.add(new Campo(k, v)));
        campos.listar(CampoPersonalizado.Entidade.OPORTUNIDADE).forEach(c -> lista.add(new Campo("c" + c.id(), c.nome())));
        return lista;
    }

    public Map<String, String> nomes() {
        Map<String, String> m = new LinkedHashMap<>();
        disponiveis().forEach(c -> m.put(c.chave(), c.nome()));
        return m;
    }

    public boolean existe(String chave) {
        return chave != null && nomes().containsKey(chave);
    }

    public boolean preenchido(Oportunidade o, String chave) {
        return switch (chave) {
            case "valor" -> o.getValor() != null && o.getValor().compareTo(BigDecimal.ZERO) > 0;
            case "organizacao" -> o.getOrganizacao() != null;
            case "contato" -> o.getContato() != null;
            case "previsaoFechamento" -> o.getPrevisaoFechamento() != null;
            case "produto" -> o.getProduto() != null && !o.getProduto().isBlank();
            case "itens" -> o.getId() != null && !itens.daOportunidade(o.getId()).isEmpty();
            default -> {
                if (!chave.startsWith("c")) yield false;
                Object v = Extras.ler(o.getExtras()).get(chave.substring(1));
                yield v != null && !String.valueOf(v).isBlank() && !"false".equals(String.valueOf(v));
            }
        };
    }

    /** Chaves preenchidas agora (para descobrir o que passou a ficar preenchido numa edição). */
    public Set<String> preenchidos(Oportunidade o) {
        Set<String> s = new HashSet<>();
        for (String k : nomes().keySet()) if (preenchido(o, k)) s.add(k);
        return s;
    }

    /** Nomes dos campos exigidos que estão vazios. Chaves que não existem mais são ignoradas. */
    public List<String> faltando(Oportunidade o, Collection<String> exigidos) {
        Map<String, String> nomes = nomes();
        List<String> falta = new ArrayList<>();
        for (String k : exigidos) {
            if (nomes.containsKey(k) && !preenchido(o, k)) falta.add(nomes.get(k));
        }
        return falta;
    }
}
