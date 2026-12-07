package tech.vantia.crm.push;

import org.springframework.web.bind.annotation.*;

import java.util.Map;

/** Avisos no aparelho (Meu perfil). */
@RestController
@RequestMapping("/api/push")
public class PushController {

    private final PushService service;

    public PushController(PushService service) {
        this.service = service;
    }

    /** Chave pública VAPID (o navegador precisa dela para inscrever o aparelho) e quantos aparelhos a pessoa tem. */
    @GetMapping
    public Map<String, Object> estado() {
        return Map.of("chave", service.chavePublica(), "aparelhos", service.aparelhos());
    }

    @PostMapping("/inscricoes")
    public void inscrever(@RequestBody PushService.Inscricao r) {
        service.inscrever(r);
    }

    public record EndpointReq(String endpoint) { }

    @PostMapping("/inscricoes/remover")
    public void remover(@RequestBody EndpointReq r) {
        service.remover(r.endpoint());
    }

    @PostMapping("/teste")
    public Map<String, Integer> teste() {
        return Map.of("aparelhos", service.teste());
    }
}
