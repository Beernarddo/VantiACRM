package tech.vantia.crm.chat;

import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;

import java.util.Map;

/** Chat interno da equipe. */
@RestController
@RequestMapping("/api/chat")
public class ChatController {

    public record TextoReq(String texto) { }

    private final ChatService service;

    public ChatController(ChatService service) {
        this.service = service;
    }

    @GetMapping
    public ChatService.Lista lista() {
        return service.lista();
    }

    @GetMapping("/pessoa/{id}")
    public ChatService.ConversaPessoa pessoa(@PathVariable Long id) {
        return service.pessoa(id);
    }

    @PostMapping("/pessoa/{id}")
    @ResponseStatus(HttpStatus.CREATED)
    public ChatService.Msg enviarPessoa(@PathVariable Long id, @RequestBody TextoReq r) {
        return service.enviarPessoa(id, r.texto());
    }

    @GetMapping("/grupo/{id}")
    public ChatService.ConversaGrupo grupo(@PathVariable Long id) {
        return service.grupo(id);
    }

    @PostMapping("/grupo/{id}")
    @ResponseStatus(HttpStatus.CREATED)
    public ChatService.Msg enviarGrupo(@PathVariable Long id, @RequestBody TextoReq r) {
        return service.enviarGrupo(id, r.texto());
    }

    @PostMapping("/grupos")
    @ResponseStatus(HttpStatus.CREATED)
    public Map<String, Long> criarGrupo(@RequestBody ChatService.GrupoReq r) {
        return Map.of("id", service.criarGrupo(r));
    }

    @PutMapping("/grupos/{id}")
    public void editarGrupo(@PathVariable Long id, @RequestBody ChatService.GrupoReq r) {
        service.editarGrupo(id, r);
    }

    @PostMapping("/grupos/{id}/sair")
    public void sair(@PathVariable Long id) {
        service.sairGrupo(id);
    }

    @DeleteMapping("/mensagens/{id}")
    public void apagar(@PathVariable Long id) {
        service.apagar(id);
    }
}
