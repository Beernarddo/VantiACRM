package tech.vantia.crm.funil;

import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import tech.vantia.crm.comum.NegocioException;
import tech.vantia.crm.oportunidade.OportunidadeRepository;

import java.util.*;

@Service
@Transactional
public class FunilService {

    public static final int MAX_ETAPAS = 12;

    public record EtapaDto(Long id, String nome, int ordem, int probabilidade, String playbook,
                           List<String> camposObrigatorios, Integer diasEsfriar) {
        public static EtapaDto de(Etapa e) {
            return new EtapaDto(e.getId(), e.getNome(), e.getOrdem(), e.getProbabilidade(), e.getPlaybook(),
                    chaves(e.getCamposObrigatorios()), e.getDiasEsfriar());
        }
    }

    /** Regras da etapa: playbook, campos exigidos para entrar e dias para esfriar (null = não avisa). */
    public record RegrasReq(String playbook, List<String> camposObrigatorios, Integer diasEsfriar) { }

    private static final com.fasterxml.jackson.databind.ObjectMapper JSON = new com.fasterxml.jackson.databind.ObjectMapper();

    /** Lê a lista JSON de chaves gravada na etapa. */
    public static List<String> chaves(String json) {
        if (json == null || json.isBlank()) return List.of();
        try {
            return List.of(JSON.readValue(json, String[].class));
        } catch (Exception e) {
            return List.of();
        }
    }

    /** id null = etapa nova. A ordem da lista é a ordem do funil. */
    public record EtapaReq(Long id, String nome, int probabilidade) { }

    private static final List<EtapaReq> PADRAO = List.of(
            new EtapaReq(null, "Prospecção", 10),
            new EtapaReq(null, "Qualificação", 25),
            new EtapaReq(null, "Proposta", 50),
            new EtapaReq(null, "Negociação", 75));

    private final EtapaRepository repo;
    private final OportunidadeRepository oportunidades;

    private final tech.vantia.crm.oportunidade.CamposDaOportunidade campos;

    public FunilService(EtapaRepository repo, OportunidadeRepository oportunidades,
                        tech.vantia.crm.oportunidade.CamposDaOportunidade campos) {
        this.repo = repo;
        this.oportunidades = oportunidades;
        this.campos = campos;
    }

    @Transactional(readOnly = true)
    public List<EtapaDto> etapas() {
        return repo.emOrdem().stream().map(EtapaDto::de).toList();
    }

    @Transactional(readOnly = true)
    public List<tech.vantia.crm.oportunidade.CamposDaOportunidade.Campo> camposDisponiveis() {
        return campos.disponiveis();
    }

    /** Playbook, campos obrigatórios e "esfriar" de uma etapa. Admin e gestor. */
    public EtapaDto salvarRegras(Long id, RegrasReq r) {
        tech.vantia.crm.auth.Acesso.exigirGestao();
        Etapa e = repo.buscar(id).orElseThrow(() -> NegocioException.naoEncontrado("Etapa"));
        String playbook = r.playbook() == null || r.playbook().isBlank() ? null : r.playbook().trim();
        if (playbook != null && playbook.length() > 2000) throw invalido("Playbook muito longo (máximo 2000 caracteres).");
        if (r.diasEsfriar() != null && (r.diasEsfriar() < 1 || r.diasEsfriar() > 365)) throw invalido("Dias para esfriar: de 1 a 365.");
        List<String> chaves = new ArrayList<>(new LinkedHashSet<>(r.camposObrigatorios() == null ? List.of() : r.camposObrigatorios()));
        for (String k : chaves) if (!campos.existe(k)) throw invalido("Campo desconhecido: " + k);
        e.setPlaybook(playbook);
        e.setDiasEsfriar(r.diasEsfriar());
        try {
            e.setCamposObrigatorios(chaves.isEmpty() ? null : JSON.writeValueAsString(chaves));
        } catch (Exception ex) {
            throw invalido("Campos inválidos.");
        }
        return EtapaDto.de(e);
    }

    /** Funil inicial de uma conta nova. Roda no cadastro, como SISTEMA. */
    public void criarPadrao(Long empresaId) {
        criarPadrao(empresaId, PADRAO);
    }

    /** Funil inicial com as etapas do modelo escolhido no cadastro. */
    public void criarPadrao(Long empresaId, List<EtapaReq> etapas) {
        int ordem = 1;
        for (EtapaReq r : etapas) {
            Etapa e = new Etapa(r.nome(), ordem++, r.probabilidade());
            e.setEmpresaId(empresaId);
            repo.save(e);
        }
    }

    /** Substitui o funil pela lista recebida: renomeia, reordena, cria e remove etapas. */
    public List<EtapaDto> salvar(List<EtapaReq> novas) {
        if (novas == null || novas.isEmpty()) throw invalido("O funil precisa de pelo menos uma etapa.");
        if (novas.size() > MAX_ETAPAS) throw invalido("O funil pode ter no máximo " + MAX_ETAPAS + " etapas.");
        Set<String> nomes = new HashSet<>();
        for (EtapaReq r : novas) {
            // Validação aqui (e não por anotação) porque o corpo é uma lista.
            if (r == null || r.nome() == null || r.nome().isBlank()) throw invalido("Toda etapa precisa de nome.");
            if (r.nome().trim().length() > 60) throw invalido("Nome de etapa muito longo.");
            if (r.probabilidade() < 0 || r.probabilidade() > 100) throw invalido("Probabilidade vai de 0 a 100.");
            if (!nomes.add(r.nome().trim().toLowerCase())) throw invalido("Há duas etapas chamadas \"" + r.nome().trim() + "\".");
        }

        Map<Long, Etapa> atuais = new HashMap<>();
        repo.emOrdem().forEach(e -> atuais.put(e.getId(), e));

        Set<Long> mantidas = new HashSet<>();
        for (EtapaReq r : novas) {
            if (r.id() != null) {
                if (!atuais.containsKey(r.id())) throw invalido("Etapa não encontrada. Recarregue a tela.");
                mantidas.add(r.id());
            }
        }
        for (Etapa e : atuais.values()) {
            if (mantidas.contains(e.getId())) continue;
            long n = oportunidades.contarNaEtapa(e.getId());
            if (n > 0) {
                throw new NegocioException(HttpStatus.CONFLICT, "A etapa \"" + e.getNome() + "\" tem " + n
                        + " oportunidade(s), inclusive fechadas. Mova-as para outra etapa antes de remover.");
            }
            repo.delete(e);
        }

        int ordem = 1;
        for (EtapaReq r : novas) {
            Etapa e = r.id() != null ? atuais.get(r.id()) : new Etapa(r.nome().trim(), ordem, r.probabilidade());
            e.setNome(r.nome().trim());
            e.setOrdem(ordem++);
            e.setProbabilidade(r.probabilidade());
            if (r.id() == null) repo.save(e);
        }
        repo.flush();
        return etapas();
    }

    private static NegocioException invalido(String msg) {
        return new NegocioException(HttpStatus.BAD_REQUEST, msg);
    }
}
