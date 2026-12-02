package tech.vantia.crm.anexo;

import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.multipart.MultipartFile;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.List;

@RestController
@RequestMapping("/api/anexos")
public class AnexoController {

    private final AnexoService service;

    public AnexoController(AnexoService service) {
        this.service = service;
    }

    @GetMapping
    public List<AnexoService.AnexoDto> listar(@RequestParam(required = false) Long organizacaoId,
                                              @RequestParam(required = false) Long oportunidadeId) {
        return service.listar(organizacaoId, oportunidadeId);
    }

    @PostMapping(consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    @ResponseStatus(HttpStatus.CREATED)
    public AnexoService.AnexoDto anexar(@RequestParam(required = false) Long organizacaoId,
                                        @RequestParam(required = false) Long oportunidadeId,
                                        @RequestParam("arquivo") MultipartFile arquivo) throws IOException {
        return service.anexar(organizacaoId, oportunidadeId, arquivo);
    }

    /** Sempre como download (nunca abre inline no domínio do CRM). */
    @GetMapping("/{id}/arquivo")
    public ResponseEntity<byte[]> baixar(@PathVariable Long id) {
        AnexoService.Arquivo a = service.baixar(id);
        return ResponseEntity.ok()
                .contentType(MediaType.APPLICATION_OCTET_STREAM)
                .header(HttpHeaders.CONTENT_DISPOSITION, ContentDisposition.attachment().filename(a.nome(), StandardCharsets.UTF_8).build().toString())
                .header("X-Content-Type-Options", "nosniff")
                .body(a.conteudo());
    }

    @DeleteMapping("/{id}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void apagar(@PathVariable Long id) {
        service.apagar(id);
    }
}
