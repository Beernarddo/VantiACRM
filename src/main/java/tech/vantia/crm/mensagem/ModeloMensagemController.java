package tech.vantia.crm.mensagem;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import org.springframework.http.HttpStatus;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import tech.vantia.crm.auth.Acesso;
import tech.vantia.crm.comum.NegocioException;
import tech.vantia.crm.comum.Referencias;

import java.util.List;

/**
 * Modelos de mensagem. Todos usam; administrador e gestor cadastram. Variáveis aceitas no texto:
 * {nome}, {primeiro_nome}, {empresa}, {vendedor}, {minha_empresa}.
 */
@RestController
@RequestMapping("/api/modelos")
@Transactional
public class ModeloMensagemController {

    public record ModeloReq(@NotNull(message = "Escolha o canal.") ModeloMensagem.Canal canal,
                            @NotBlank(message = "Dê um nome ao modelo.") @Size(max = 80, message = "Nome muito longo.") String nome,
                            @Size(max = 160, message = "Assunto muito longo.") String assunto,
                            @NotBlank(message = "Escreva a mensagem.") @Size(max = 4000, message = "Mensagem muito longa.") String corpo) { }

    public record ModeloDto(Long id, ModeloMensagem.Canal canal, String nome, String assunto, String corpo) {
        static ModeloDto de(ModeloMensagem m) { return new ModeloDto(m.getId(), m.getCanal(), m.getNome(), m.getAssunto(), m.getCorpo()); }
    }

    private final ModeloMensagemRepository repo;

    public ModeloMensagemController(ModeloMensagemRepository repo) {
        this.repo = repo;
    }

    @GetMapping
    @Transactional(readOnly = true)
    public List<ModeloDto> listar() {
        return repo.ativos().stream().map(ModeloDto::de).toList();
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public ModeloDto criar(@Valid @RequestBody ModeloReq r) {
        Acesso.exigirGestao();
        ModeloMensagem m = new ModeloMensagem(r.canal());
        preencher(m, r);
        return ModeloDto.de(repo.save(m));
    }

    @PutMapping("/{id}")
    public ModeloDto atualizar(@PathVariable Long id, @Valid @RequestBody ModeloReq r) {
        Acesso.exigirGestao();
        ModeloMensagem m = buscar(id);
        preencher(m, r);
        return ModeloDto.de(m);
    }

    @DeleteMapping("/{id}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void remover(@PathVariable Long id) {
        Acesso.exigirGestao();
        buscar(id).setAtivo(false);
    }

    private ModeloMensagem buscar(Long id) {
        ModeloMensagem m = repo.buscar(id).orElseThrow(() -> NegocioException.naoEncontrado("Modelo"));
        if (!m.isAtivo()) throw NegocioException.naoEncontrado("Modelo");
        return m;
    }

    private static void preencher(ModeloMensagem m, ModeloReq r) {
        m.setNome(r.nome().trim());
        m.setAssunto(r.canal() == ModeloMensagem.Canal.EMAIL ? Referencias.texto(r.assunto()) : null);
        m.setCorpo(r.corpo().trim());
    }
}
