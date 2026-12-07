package tech.vantia.crm.canal;

import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.transaction.support.TransactionTemplate;
import org.springframework.web.bind.annotation.*;
import tech.vantia.crm.auth.UsuarioLogado;
import tech.vantia.crm.comum.EmailService;
import tech.vantia.crm.comum.NegocioException;
import tech.vantia.crm.tenant.TenantContext;

import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;

/** Canais (admin), mensagens (todos) e o webhook público do WhatsApp. */
@RestController
public class CanalController {

    private final CanalService canais;
    private final MensagemService mensagens;
    private final WhatsappCliente whatsapp;
    private final EmailService email;
    private final CanalRepository repo;
    private final TransactionTemplate tx;
    @org.springframework.beans.factory.annotation.Autowired
    private tech.vantia.crm.plano.PlanoService planos;

    public CanalController(CanalService canais, MensagemService mensagens, WhatsappCliente whatsapp, EmailService email,
                           CanalRepository repo, TransactionTemplate tx) {
        this.canais = canais;
        this.mensagens = mensagens;
        this.whatsapp = whatsapp;
        this.email = email;
        this.repo = repo;
        this.tx = tx;
    }

    // ---------- configuração (admin) ----------

    @GetMapping("/api/canais")
    @PreAuthorize("hasRole('ADMIN')")
    public Map<String, CanalService.CanalDto> listar() {
        return canais.listar();
    }

    @PutMapping("/api/canais/whatsapp")
    @PreAuthorize("hasRole('ADMIN')")
    public CanalService.CanalDto salvarWhatsapp(@RequestBody CanalService.Whatsapp r) {
        return canais.salvarWhatsapp(r);
    }

    @PutMapping("/api/canais/email")
    @PreAuthorize("hasRole('ADMIN')")
    public CanalService.CanalDto salvarEmail(@RequestBody CanalService.Email r) {
        return canais.salvarEmail(r);
    }

    @DeleteMapping("/api/canais/{tipo}")
    @PreAuthorize("hasRole('ADMIN')")
    public void desligar(@PathVariable Canal.Tipo tipo) {
        canais.desligar(tipo);
    }

    /** WhatsApp: confere o token na Meta. E-mail: manda um e-mail de teste para quem clicou. */
    @PostMapping("/api/canais/{tipo}/testar")
    @PreAuthorize("hasRole('ADMIN')")
    public Map<String, String> testar(@PathVariable Canal.Tipo tipo) {
        if (tipo == Canal.Tipo.WHATSAPP) {
            CanalService.Whatsapp cfg = canais.whatsappAtivo();
            if (cfg == null) throw new NegocioException(HttpStatus.CONFLICT, "Salve a configuração do WhatsApp antes.");
            try {
                return Map.of("resultado", "Conectado ao número " + whatsapp.conferir(cfg) + ".");
            } catch (IllegalStateException e) {
                throw new NegocioException(HttpStatus.BAD_GATEWAY, e.getMessage());
            }
        }
        CanalService.Email cfg = canais.emailAtivo();
        if (cfg == null) throw new NegocioException(HttpStatus.CONFLICT, "Salve a configuração do e-mail antes.");
        EmailService.Smtp smtp = "PROPRIO".equals(cfg.modo())
                ? new EmailService.Smtp(cfg.host(), cfg.porta() == null ? 587 : cfg.porta(), cfg.usuario(), cfg.senha(), cfg.remetente(), cfg.tls() == null || cfg.tls())
                : null;
        UsuarioLogado eu = UsuarioLogado.atual();
        EmailService.Resultado r = email.enviar(new EmailService.Email(eu.email(), "Teste do Vantia CRM",
                "Se você recebeu este e-mail, o envio pelo Vantia CRM está funcionando.", null,
                cfg.nomeRemetente() != null ? cfg.nomeRemetente() : "Vantia CRM"), smtp);
        return Map.of("resultado", r == EmailService.Resultado.SIMULADO
                ? "O servidor de e-mail da Vantia ainda não foi configurado neste ambiente: o teste ficou só no registro."
                : "E-mail de teste enviado para " + eu.email() + ".");
    }

    // ---------- mensagens (todos) ----------

    @GetMapping("/api/mensagens/estado")
    public MensagemService.Estado estado() {
        // Sem o módulo no plano, os canais aparecem desligados (a tela volta para wa.me/mailto).
        if (!planos.liberado(tech.vantia.crm.auth.UsuarioLogado.atual().empresaId()).tem(tech.vantia.crm.plano.Modulo.WHATSAPP)) {
            return new MensagemService.Estado(false, false);
        }
        return mensagens.estado();
    }

    @PostMapping("/api/mensagens")
    public MensagemService.MensagemDto enviar(@RequestBody MensagemService.EnviarReq r) {
        return mensagens.enviar(r);
    }

    @GetMapping("/api/mensagens/conversas")
    public List<MensagemService.Conversa> conversas() {
        return mensagens.conversas();
    }

    @GetMapping("/api/mensagens/conversa")
    public MensagemService.Thread conversa(@RequestParam Canal.Tipo canal, @RequestParam String numero) {
        return mensagens.conversa(canal, numero);
    }

    public record VincularReq(Canal.Tipo canal, String numero, Long contatoId) { }

    @PostMapping("/api/mensagens/vincular")
    public void vincular(@RequestBody VincularReq r) {
        mensagens.vincular(r.canal(), r.numero(), r.contatoId());
    }

    // ---------- webhook público do WhatsApp (Meta) ----------

    /** Verificação do webhook: a Meta manda o verify token e espera o challenge de volta. */
    @GetMapping(value = "/api/publico/whatsapp/{chave}", produces = MediaType.TEXT_PLAIN_VALUE)
    public ResponseEntity<String> verificar(@PathVariable String chave,
                                            @RequestParam(name = "hub.mode", required = false) String modo,
                                            @RequestParam(name = "hub.verify_token", required = false) String token,
                                            @RequestParam(name = "hub.challenge", required = false) String desafio) {
        Canal c = TenantContext.comoSistema(() -> tx.execute(s -> repo.porChave(chave).orElse(null)));
        if (c == null) return ResponseEntity.notFound().build();
        CanalService.Whatsapp cfg = canais.whatsapp(c);
        if ("subscribe".equals(modo) && cfg != null && cfg.verifyToken() != null && cfg.verifyToken().equals(token)) {
            return ResponseEntity.ok(desafio == null ? "" : desafio);
        }
        return ResponseEntity.status(403).body("verify token não confere");
    }

    @PostMapping("/api/publico/whatsapp/{chave}")
    public ResponseEntity<Void> receber(@PathVariable String chave, HttpServletRequest req) throws java.io.IOException {
        String corpo = new String(req.getInputStream().readAllBytes(), StandardCharsets.UTF_8);
        Canal c = TenantContext.comoSistema(() -> tx.execute(s -> repo.porChave(chave).orElse(null)));
        if (c == null || c.getTipo() != Canal.Tipo.WHATSAPP) return ResponseEntity.notFound().build();
        CanalService.Whatsapp cfg = canais.whatsapp(c);
        if (cfg == null || !WhatsappCliente.assinaturaValida(cfg.appSecret(), corpo, req.getHeader("X-Hub-Signature-256"))) {
            return ResponseEntity.status(401).build();
        }
        WhatsappCliente.Evento ev = WhatsappCliente.ler(corpo);
        Long empresa = c.getEmpresaId();
        TenantContext.comoEmpresa(empresa, () -> tx.execute(s -> { mensagens.receber(ev, empresa); return null; }));
        return ResponseEntity.ok().build();
    }
}
