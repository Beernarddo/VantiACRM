package tech.vantia.crm.console;

import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;
import tech.vantia.crm.auth.AuthService;
import tech.vantia.crm.empresa.Segmento;
import tech.vantia.crm.plano.Modulo;
import tech.vantia.crm.plano.PlanoService;

import java.util.Arrays;
import java.util.List;
import java.util.Map;

/** Console Vantia (equipe da Vantia). Tudo aqui exige ROLE_CONSOLE, menos /publico. */
@RestController
@RequestMapping("/api/console")
public class ConsoleController {

    public record EntrarReq(String email, String senha) { }
    public record CodigoReq(String desafio, String codigo) { }
    public record SenhaReq(String atual, String nova) { }
    public record OperadorReq(String nome, String email) { }
    public record AtivoReq(boolean ativo) { }
    public record ModuloDto(String chave, String nome, String descricao, java.math.BigDecimal precoMensal) { }
    public record PrecoReq(java.math.BigDecimal precoMensal) { }

    private final OperadorService operadores;
    private final ContaService contas;
    private final PlanoService planos;

    public ConsoleController(OperadorService operadores, ContaService contas, PlanoService planos) {
        this.operadores = operadores;
        this.contas = contas;
        this.planos = planos;
    }

    // ---------- login (público) ----------

    @PostMapping("/publico/entrar")
    public OperadorService.Entrada entrar(@RequestBody EntrarReq r) {
        return operadores.entrar(r.email(), r.senha());
    }

    @PostMapping("/publico/codigo")
    public OperadorService.Entrada codigo(@RequestBody CodigoReq r) {
        return operadores.confirmarCodigo(r.desafio(), r.codigo(), false);
    }

    /** Primeiro acesso: confirma o app autenticador e já entra. */
    @PostMapping("/publico/configurar-2fa")
    public OperadorService.Entrada configurar(@RequestBody CodigoReq r) {
        return operadores.confirmarCodigo(r.desafio(), r.codigo(), true);
    }

    // ---------- eu ----------

    @GetMapping("/eu")
    public OperadorService.OperadorDto eu() {
        return operadores.eu();
    }

    @PutMapping("/eu/senha")
    public void senha(@RequestBody SenhaReq r) {
        operadores.trocarSenha(r.atual(), r.nova());
    }

    // ---------- contas ----------

    @GetMapping("/painel")
    public ContaService.Painel painel() {
        return contas.painel();
    }

    @GetMapping("/contas")
    public ContaService.Resumo contas(@RequestParam(required = false) String q, @RequestParam(required = false) String situacao) {
        return contas.resumo(q, situacao);
    }

    @GetMapping("/contas/{id}/historico")
    public List<ContaService.Evento> historico(@PathVariable Long id) {
        return contas.historico(id);
    }

    @PutMapping("/contas/{id}/teste")
    public void teste(@PathVariable Long id, @RequestBody ContaService.Teste r) {
        contas.estenderTeste(id, r);
    }

    @PostMapping("/contas/{id}/converter")
    public void converter(@PathVariable Long id, @RequestBody(required = false) ContaService.Converter r) {
        contas.converter(id, r);
    }

    @GetMapping("/contas/{id}")
    public ContaService.Conta conta(@PathVariable Long id) {
        return contas.conta(id);
    }

    @PostMapping("/contas")
    @ResponseStatus(HttpStatus.CREATED)
    public AuthService.ContaCriada criar(@RequestBody ContaService.NovaConta r) {
        return contas.criar(r);
    }

    @PutMapping("/contas/{id}")
    public void editar(@PathVariable Long id, @RequestBody ContaService.EditarConta r) {
        contas.editar(id, r);
    }

    @PutMapping("/contas/{id}/suspensao")
    public void suspender(@PathVariable Long id, @RequestBody ContaService.Suspender r) {
        contas.suspender(id, r);
    }

    @PostMapping("/contas/{id}/suporte")
    public ContaService.Suporte suporte(@PathVariable Long id) {
        return contas.entrarComo(id);
    }

    // ---------- planos e módulos ----------

    @GetMapping("/modulos")
    public List<ModuloDto> modulos() {
        Map<String, java.math.BigDecimal> precos = planos.precosModulos();
        return Arrays.stream(Modulo.values()).map(m -> new ModuloDto(m.chave(), m.nome(), m.descricao(), precos.get(m.chave()))).toList();
    }

    /** Preço do módulo vendido como extra (vazio = sem preço). */
    @PutMapping("/modulos/{chave}/preco")
    public void precoModulo(@PathVariable String chave, @RequestBody PrecoReq r) {
        planos.definirPrecoModulo(chave, r.precoMensal());
    }

    @GetMapping("/segmentos")
    public List<Segmento.Info> segmentos() {
        return Arrays.stream(Segmento.values()).map(Segmento::info).toList();
    }

    @GetMapping("/planos")
    public List<PlanoService.Plano> planos() {
        return planos.planos();
    }

    @PostMapping("/planos")
    @ResponseStatus(HttpStatus.CREATED)
    public Map<String, Long> criarPlano(@RequestBody PlanoService.PlanoReq r) {
        return Map.of("id", planos.criar(r));
    }

    @PutMapping("/planos/{id}")
    public void editarPlano(@PathVariable Long id, @RequestBody PlanoService.PlanoReq r) {
        planos.atualizar(id, r);
    }

    // ---------- equipe Vantia ----------

    @GetMapping("/operadores")
    public List<OperadorService.OperadorDto> equipe() {
        return operadores.listar();
    }

    @PostMapping("/operadores")
    @ResponseStatus(HttpStatus.CREATED)
    public OperadorService.Criado novo(@RequestBody OperadorReq r) {
        return operadores.criar(r.nome(), r.email());
    }

    @PutMapping("/operadores/{id}/ativo")
    public void ativo(@PathVariable Long id, @RequestBody AtivoReq r) {
        operadores.ativar(id, r.ativo());
    }

    @PostMapping("/operadores/{id}/zerar-2fa")
    public void zerar(@PathVariable Long id) {
        operadores.zerar2fa(id);
    }
}
