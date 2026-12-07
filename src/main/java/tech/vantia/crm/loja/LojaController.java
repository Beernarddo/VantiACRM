package tech.vantia.crm.loja;

import com.fasterxml.jackson.databind.JsonNode;
import jakarta.servlet.http.HttpServletRequest;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.transaction.support.TransactionTemplate;
import org.springframework.web.bind.annotation.*;
import tech.vantia.crm.auth.UsuarioLogado;
import tech.vantia.crm.tenant.TenantContext;
import tech.vantia.crm.usuario.Papel;
import tech.vantia.crm.usuario.Usuario;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.List;
import java.util.Map;

/** Lojas virtuais: cadastro (admin) e webhook público que recebe os pedidos. */
@RestController
public class LojaController {

    private static final Logger LOG = LoggerFactory.getLogger(LojaController.class);

    private final LojaService service;
    private final LojaRepository repo;
    private final TransactionTemplate tx;
    private final String nuvemshopApi;
    private final HttpClient http = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(10)).build();

    public LojaController(LojaService service, LojaRepository repo, TransactionTemplate tx,
                          @Value("${vantia.nuvemshop.api-url}") String nuvemshopApi) {
        this.service = service;
        this.repo = repo;
        this.tx = tx;
        this.nuvemshopApi = nuvemshopApi.replaceAll("/+$", "");
    }

    @GetMapping("/api/lojas")
    @PreAuthorize("hasRole('SUPORTE')")
    public List<LojaService.LojaDto> listar() {
        return service.listar();
    }

    @PostMapping("/api/lojas")
    @PreAuthorize("hasRole('SUPORTE')")
    @ResponseStatus(HttpStatus.CREATED)
    public LojaService.LojaDto criar(@RequestBody LojaService.LojaReq r) {
        return service.criar(r);
    }

    @PutMapping("/api/lojas/{id}")
    @PreAuthorize("hasRole('SUPORTE')")
    public LojaService.LojaDto atualizar(@PathVariable Long id, @RequestBody LojaService.LojaReq r) {
        return service.atualizar(id, r);
    }

    @DeleteMapping("/api/lojas/{id}")
    @PreAuthorize("hasRole('SUPORTE')")
    public void excluir(@PathVariable Long id) {
        service.excluir(id);
    }

    /**
     * Webhook das lojas. Shopify: X-Shopify-Hmac-Sha256 + X-Shopify-Topic. WooCommerce: X-WC-Webhook-Signature
     * + X-WC-Webhook-Topic. Nuvemshop: x-linkedstore-hmac-sha256 e o corpo só traz o id (o pedido é buscado na API).
     */
    @PostMapping("/api/publico/lojas/{chave}")
    public ResponseEntity<Map<String, String>> receber(@PathVariable String chave, HttpServletRequest req) throws java.io.IOException {
        String corpo = new String(req.getInputStream().readAllBytes(), StandardCharsets.UTF_8);
        Loja l = TenantContext.comoSistema(() -> tx.execute(s -> repo.porChave(chave).map(x -> {
            x.getCriadoPor().getNome(); // carrega quem criou (vai virar o "usuário" do processamento)
            return x;
        }).orElse(null)));
        if (l == null || !l.isAtivo()) return ResponseEntity.notFound().build();
        // WooCommerce manda um "ping" (webhook_id=...) ao criar o webhook.
        if (l.getPlataforma() == Loja.Plataforma.WOOCOMMERCE && corpo.startsWith("webhook_id=")) return ResponseEntity.ok(Map.of("ok", "ping"));

        LojaService.Config cfg = service.config(l);
        String cabecalho = switch (l.getPlataforma()) {
            case SHOPIFY -> req.getHeader("X-Shopify-Hmac-Sha256");
            case WOOCOMMERCE -> req.getHeader("X-WC-Webhook-Signature");
            case NUVEMSHOP -> req.getHeader("x-linkedstore-hmac-sha256");
        };
        if (cfg == null || !Pedidos.assinaturaValida(l.getPlataforma(), cfg.segredo(), corpo, cabecalho)) {
            return ResponseEntity.status(401).body(Map.of("erro", "assinatura inválida"));
        }
        Long empresa = l.getEmpresaId();
        String evento = switch (l.getPlataforma()) {
            case SHOPIFY -> req.getHeader("X-Shopify-Topic");
            case WOOCOMMERCE -> req.getHeader("X-WC-Webhook-Topic");
            case NUVEMSHOP -> null;
        };
        Pedidos.Pedido pedido;
        try {
            JsonNode j = Pedidos.json(corpo);
            pedido = switch (l.getPlataforma()) {
                case SHOPIFY -> Pedidos.shopify(j, evento);
                case WOOCOMMERCE -> Pedidos.woocommerce(j);
                case NUVEMSHOP -> {
                    evento = j.path("event").asText(null);
                    if (evento == null || !evento.startsWith("order/")) yield null;
                    yield Pedidos.nuvemshop(buscarNuvemshop(cfg, j.path("id").asText()));
                }
            };
        } catch (Exception e) {
            String ev = evento;
            comoLoja(l, () -> service.registrarErro(l.getId(), null, ev, e.getMessage()));
            return ResponseEntity.ok(Map.of("ok", "erro registrado"));
        }
        if (pedido == null) return ResponseEntity.ok(Map.of("ok", "ignorado"));
        final Pedidos.Pedido p = pedido;
        Usuario criador = l.getCriadoPor();
        if (!criador.isAtivo()) {
            comoLoja(l, () -> service.registrarErro(l.getId(), p.numero(), null,
                    "Quem ligou a loja (" + criador.getNome() + ") foi desativado. Cadastre a loja de novo."));
            return ResponseEntity.ok(Map.of("ok", "erro registrado"));
        }
        String ev = evento;
        try {
            comoLoja(l, () -> service.processar(l.getId(), p, ev));
        } catch (Exception e) {
            LOG.warn("Pedido {} da loja {} não processado: {}", p.numero(), l.getId(), e.getMessage());
            comoLoja(l, () -> service.registrarErro(l.getId(), p.numero(), ev, e.getMessage()));
        }
        return ResponseEntity.ok(Map.of("ok", "recebido"));
    }

    /** Roda na empresa da loja, como quem a cadastrou (as regras e o histórico são os de sempre). */
    private void comoLoja(Loja l, Runnable acao) {
        Usuario u = l.getCriadoPor();
        UsuarioLogado quem = new UsuarioLogado(u.getId(), l.getEmpresaId(), Papel.ADMIN, "Loja " + l.getNome(), u.getEmail());
        SecurityContextHolder.getContext().setAuthentication(new UsernamePasswordAuthenticationToken(quem, null,
                List.of(new SimpleGrantedAuthority("ROLE_ADMIN"))));
        try {
            TenantContext.comoEmpresa(l.getEmpresaId(), () -> tx.execute(s -> { acao.run(); return null; }));
        } finally {
            SecurityContextHolder.clearContext();
        }
    }

    private JsonNode buscarNuvemshop(LojaService.Config cfg, String pedidoId) throws Exception {
        HttpRequest r = HttpRequest.newBuilder(URI.create(nuvemshopApi + "/" + cfg.lojaId() + "/orders/" + pedidoId))
                .header("Authentication", "bearer " + cfg.token())
                .header("User-Agent", "Vantia CRM (vantia.tech)")
                .timeout(Duration.ofSeconds(15)).GET().build();
        HttpResponse<String> resp = http.send(r, HttpResponse.BodyHandlers.ofString());
        if (resp.statusCode() >= 300) throw new IllegalStateException("Nuvemshop respondeu " + resp.statusCode() + " ao buscar o pedido " + pedidoId + ".");
        return Pedidos.json(resp.body());
    }
}
