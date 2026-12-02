package tech.vantia.crm.lead;

import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import tech.vantia.crm.auth.Acesso;
import tech.vantia.crm.campo.CampoPersonalizado;
import tech.vantia.crm.campo.CampoService;
import tech.vantia.crm.comum.Extras;
import tech.vantia.crm.comum.NegocioException;

import java.util.*;

/**
 * Nota do lead (0 a 100) por regras da empresa, sem IA: cada regra que bate soma ou tira pontos
 * (ex.: origem contém "Indicação" +30, tem e-mail +10, interesse contém "estudante" -20).
 * Sem regras cadastradas, os leads ficam sem nota.
 */
@Service
@Transactional
public class PontuacaoService {

    public static final int MAXIMO = 40;

    public record Campo(String chave, String nome) { }

    public record RegraDto(Long id, String campo, RegraPontuacao.Operador operador, String valor, int pontos) { }

    public record RegraReq(String campo, RegraPontuacao.Operador operador, String valor, Integer pontos) { }

    private static final Map<String, String> FIXOS = new LinkedHashMap<>();
    static {
        FIXOS.put("ORIGEM", "Origem");
        FIXOS.put("CAMPANHA", "Campanha");
        FIXOS.put("INTERESSE", "Interesse");
        FIXOS.put("CONTATO", "Nome do contato");
        FIXOS.put("TELEFONE", "Telefone");
        FIXOS.put("EMAIL", "E-mail");
        FIXOS.put("CNPJ", "CNPJ");
    }

    private final RegraPontuacaoRepository repo;
    private final CampoService campos;

    public PontuacaoService(RegraPontuacaoRepository repo, CampoService campos) {
        this.repo = repo;
        this.campos = campos;
    }

    @Transactional(readOnly = true)
    public List<Campo> camposDisponiveis() {
        List<Campo> l = new ArrayList<>();
        FIXOS.forEach((k, v) -> l.add(new Campo(k, v)));
        campos.listar(CampoPersonalizado.Entidade.LEAD).forEach(c -> l.add(new Campo("c" + c.id(), c.nome())));
        return l;
    }

    @Transactional(readOnly = true)
    public List<RegraDto> listar() {
        return repo.todas().stream().map(r -> new RegraDto(r.getId(), r.getCampo(), r.getOperador(), r.getValor(), r.getPontos())).toList();
    }

    /** Substitui as regras pela lista recebida. */
    public List<RegraDto> salvar(List<RegraReq> lista) {
        Acesso.exigirGestao();
        if (lista == null) lista = List.of();
        if (lista.size() > MAXIMO) throw invalido("No máximo " + MAXIMO + " regras.");
        Set<String> validos = new HashSet<>();
        camposDisponiveis().forEach(c -> validos.add(c.chave()));
        List<RegraPontuacao> novas = new ArrayList<>();
        int ordem = 1;
        for (RegraReq r : lista) {
            if (r == null || r.campo() == null || !validos.contains(r.campo())) throw invalido("Escolha o campo de cada regra.");
            if (r.operador() == null) throw invalido("Escolha a condição de cada regra.");
            if (r.pontos() == null || r.pontos() < -100 || r.pontos() > 100 || r.pontos() == 0) throw invalido("Pontos de -100 a 100 (diferente de zero).");
            String valor = r.valor() == null || r.valor().isBlank() ? null : r.valor().trim();
            if (r.operador() != RegraPontuacao.Operador.PREENCHIDO && valor == null) throw invalido("Informe o valor da condição.");
            if (valor != null && valor.length() > 120) throw invalido("Valor muito longo.");
            novas.add(new RegraPontuacao(ordem++, r.campo(), r.operador(),
                    r.operador() == RegraPontuacao.Operador.PREENCHIDO ? null : valor, r.pontos()));
        }
        repo.deleteAll(repo.todas());
        repo.flush();
        repo.saveAll(novas);
        return listar();
    }

    /** Regras da empresa, para calcular várias notas de uma vez. */
    @Transactional(readOnly = true)
    public List<RegraPontuacao> regras() {
        return repo.todas();
    }

    /** Nota de 0 a 100; null quando a empresa não tem regras. */
    public static Integer nota(Lead l, List<RegraPontuacao> regras) {
        if (regras.isEmpty()) return null;
        Map<String, Object> extras = null;
        int soma = 0;
        for (RegraPontuacao r : regras) {
            String v;
            if (r.getCampo().startsWith("c")) {
                if (extras == null) extras = Extras.ler(l.getExtras());
                Object x = extras.get(r.getCampo().substring(1));
                v = x == null ? null : String.valueOf(x);
            } else {
                v = switch (r.getCampo()) {
                    case "ORIGEM" -> l.getOrigem();
                    case "CAMPANHA" -> l.getCampanha();
                    case "INTERESSE" -> l.getInteresse();
                    case "CONTATO" -> l.getContatoNome();
                    case "TELEFONE" -> l.getTelefone();
                    case "EMAIL" -> l.getEmail();
                    case "CNPJ" -> l.getCnpj();
                    default -> null;
                };
            }
            if (atende(r, v)) soma += r.getPontos();
        }
        return Math.max(0, Math.min(100, soma));
    }

    private static boolean atende(RegraPontuacao r, String v) {
        boolean cheio = v != null && !v.isBlank() && !"false".equals(v);
        return switch (r.getOperador()) {
            case PREENCHIDO -> cheio;
            case IGUAL -> cheio && v.trim().equalsIgnoreCase(r.getValor());
            case CONTEM -> cheio && v.toLowerCase().contains(r.getValor().toLowerCase());
        };
    }

    private static NegocioException invalido(String msg) {
        return new NegocioException(HttpStatus.BAD_REQUEST, msg);
    }
}
