package tech.vantia.crm.integracao;

import org.springframework.web.bind.annotation.*;
import tech.vantia.crm.auth.UsuarioLogado;
import tech.vantia.crm.empresa.EmpresaService;

import java.util.List;
import java.util.Map;

/**
 * API de integração (outro CRM, automações). Autenticação: cabeçalho
 * "Authorization: Bearer vtk_..." ou "X-Api-Key: vtk_...". Cria ou atualiza pelo codigoExterno.
 */
@RestController
@RequestMapping("/api/integracao/v1")
public class IntegracaoController {

    public static final int MAXIMO_POR_CHAMADA = 500;

    private final RecebimentoService recebimento;
    private final EmpresaService empresas;

    public IntegracaoController(RecebimentoService recebimento, EmpresaService empresas) {
        this.recebimento = recebimento;
        this.empresas = empresas;
    }

    /** Para testar a conexão: devolve a empresa dona da chave. */
    @GetMapping("/ping")
    public Map<String, Object> ping() {
        return Map.of("ok", true, "empresa", empresas.minha().nome(), "chave", UsuarioLogado.atual().nome());
    }

    @PostMapping("/leads")
    public RecebimentoService.Resultado leads(@RequestBody List<RecebimentoService.LeadEntrada> itens) {
        exigirLimite(itens);
        return recebimento.leads(itens, List.of(), 1);
    }

    @PostMapping("/oportunidades")
    public RecebimentoService.Resultado oportunidades(@RequestBody List<RecebimentoService.OportunidadeEntrada> itens) {
        exigirLimite(itens);
        return recebimento.oportunidades(itens, List.of(), 1);
    }

    private static void exigirLimite(List<?> itens) {
        if (itens != null && itens.size() > MAXIMO_POR_CHAMADA) {
            throw Texto.invalido("Máximo de " + MAXIMO_POR_CHAMADA + " registros por chamada. Divida em lotes.");
        }
    }
}
