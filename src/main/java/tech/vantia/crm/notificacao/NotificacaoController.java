package tech.vantia.crm.notificacao;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class NotificacaoController {

    private final NotificacaoService service;

    public NotificacaoController(NotificacaoService service) {
        this.service = service;
    }

    @GetMapping("/api/notificacoes")
    public NotificacaoService.Resumo minhas() {
        return service.minhas();
    }
}
