package tech.vantia.crm.campo;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import tech.vantia.crm.comum.NegocioException;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.*;

/**
 * Campos personalizados por empresa. Os valores de um registro ficam num JSON {"<id do campo>": valor}.
 * Valida tipo, opção de lista e obrigatório; campo desativado some das telas mas o valor fica guardado.
 */
@Service
@Transactional
public class CampoService {

    public static final int MAX_POR_ENTIDADE = 30;

    public record CampoReq(@NotNull(message = "Escolha onde o campo aparece.") CampoPersonalizado.Entidade entidade,
                           @NotBlank(message = "Dê um nome para o campo.") @Size(max = 60, message = "Nome muito longo.") String nome,
                           @NotNull(message = "Escolha o tipo do campo.") CampoPersonalizado.Tipo tipo,
                           @Size(max = 2000, message = "Opções demais.") String opcoes,
                           boolean obrigatorio, Integer ordem) { }

    public record CampoDto(Long id, CampoPersonalizado.Entidade entidade, String nome, CampoPersonalizado.Tipo tipo,
                           List<String> opcoes, boolean obrigatorio, int ordem) {
        static CampoDto de(CampoPersonalizado c) {
            return new CampoDto(c.getId(), c.getEntidade(), c.getNome(), c.getTipo(), opcoesDe(c), c.isObrigatorio(), c.getOrdem());
        }
    }

    private final CampoPersonalizadoRepository repo;
    private final ObjectMapper json;

    public CampoService(CampoPersonalizadoRepository repo, ObjectMapper json) {
        this.repo = repo;
        this.json = json;
    }

    @Transactional(readOnly = true)
    public List<CampoDto> listar(CampoPersonalizado.Entidade entidade) {
        return (entidade == null ? repo.todosAtivos() : repo.ativos(entidade)).stream().map(CampoDto::de).toList();
    }

    public CampoDto criar(CampoReq r) {
        if (repo.contarAtivos(r.entidade()) >= MAX_POR_ENTIDADE) {
            throw invalido("Máximo de " + MAX_POR_ENTIDADE + " campos por cadastro.");
        }
        CampoPersonalizado c = new CampoPersonalizado(r.entidade(), r.nome().trim(), r.tipo());
        preencher(c, r);
        return CampoDto.de(repo.save(c));
    }

    public CampoDto atualizar(Long id, CampoReq r) {
        CampoPersonalizado c = buscar(id);
        if (c.getTipo() != r.tipo()) throw invalido("O tipo do campo não muda depois de criado. Crie outro campo.");
        c.setNome(r.nome().trim());
        preencher(c, r);
        return CampoDto.de(c);
    }

    /** Desativa: some das telas, mas os valores já gravados ficam (dá para reativar sem perder). */
    public void remover(Long id) {
        buscar(id).setAtivo(false);
    }

    private void preencher(CampoPersonalizado c, CampoReq r) {
        if (r.tipo() == CampoPersonalizado.Tipo.LISTA) {
            List<String> ops = Arrays.stream(Optional.ofNullable(r.opcoes()).orElse("").split("\\r?\\n"))
                    .map(String::trim).filter(s -> !s.isEmpty()).distinct().toList();
            if (ops.isEmpty()) throw invalido("Campo de lista precisa de pelo menos uma opção (uma por linha).");
            c.setOpcoes(String.join("\n", ops));
        } else {
            c.setOpcoes(null);
        }
        c.setObrigatorio(r.obrigatorio());
        if (r.ordem() != null) c.setOrdem(r.ordem());
    }

    /**
     * Valida e normaliza os valores recebidos e mistura com os atuais. valores null = não mexer.
     * Obrigatório só é cobrado quando a tela manda os valores (importações e integrações não).
     */
    public String aplicar(CampoPersonalizado.Entidade entidade, String atualJson, Map<String, Object> valores) {
        if (valores == null) return atualJson;
        Map<String, Object> resultado = new LinkedHashMap<>(ler(atualJson));
        Map<Long, CampoPersonalizado> campos = new HashMap<>();
        repo.ativos(entidade).forEach(c -> campos.put(c.getId(), c));
        for (CampoPersonalizado c : campos.values()) {
            Object v = valores.get(String.valueOf(c.getId()));
            Object normal = normalizar(c, v);
            if (normal == null) {
                if (c.isObrigatorio()) throw invalido("Preencha o campo \"" + c.getNome() + "\".");
                resultado.remove(String.valueOf(c.getId()));
            } else {
                resultado.put(String.valueOf(c.getId()), normal);
            }
        }
        try {
            String s = json.writeValueAsString(resultado);
            if (s.length() > 8000) throw invalido("Campos personalizados com conteúdo demais.");
            return resultado.isEmpty() ? null : s;
        } catch (com.fasterxml.jackson.core.JsonProcessingException e) {
            throw invalido("Valores inválidos nos campos personalizados.");
        }
    }

    public Map<String, Object> ler(String extrasJson) {
        if (extrasJson == null || extrasJson.isBlank()) return Map.of();
        try {
            return json.readValue(extrasJson, new TypeReference<LinkedHashMap<String, Object>>() { });
        } catch (Exception e) {
            return Map.of();
        }
    }

    private static Object normalizar(CampoPersonalizado c, Object v) {
        if (v == null) return null;
        String s = String.valueOf(v).trim();
        if (s.isEmpty()) return null;
        return switch (c.getTipo()) {
            case TEXTO -> s.length() > 500 ? s.substring(0, 500) : s;
            case NUMERO -> {
                // "1.200", "1.200,50" (BR) ou "1200.5": mesma regra da importação de planilha.
                if (v instanceof Number n) yield new BigDecimal(n.toString());
                try { yield tech.vantia.crm.integracao.Texto.numero(s, c.getNome()); }
                catch (NegocioException e) { throw invalido("\"" + c.getNome() + "\" precisa ser um número."); }
            }
            case DATA -> {
                try { yield LocalDate.parse(s.length() > 10 ? s.substring(0, 10) : s).toString(); }
                catch (Exception e) { throw invalido("\"" + c.getNome() + "\" precisa ser uma data."); }
            }
            case LISTA -> {
                if (!opcoesDe(c).contains(s)) throw invalido("Opção inválida em \"" + c.getNome() + "\".");
                yield s;
            }
            case SIM_NAO -> {
                if (v instanceof Boolean b) yield b;
                yield switch (s.toLowerCase()) {
                    case "true", "sim", "s", "1" -> true;
                    case "false", "nao", "não", "n", "0" -> false;
                    default -> throw invalido("\"" + c.getNome() + "\" é sim ou não.");
                };
            }
        };
    }

    static List<String> opcoesDe(CampoPersonalizado c) {
        if (c.getOpcoes() == null || c.getOpcoes().isBlank()) return List.of();
        return Arrays.stream(c.getOpcoes().split("\n")).map(String::trim).filter(s -> !s.isEmpty()).toList();
    }

    private CampoPersonalizado buscar(Long id) {
        return repo.buscar(id).orElseThrow(() -> NegocioException.naoEncontrado("Campo"));
    }

    private static NegocioException invalido(String msg) {
        return new NegocioException(HttpStatus.BAD_REQUEST, msg);
    }
}
