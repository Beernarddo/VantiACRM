package tech.vantia.crm.integracao;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import tech.vantia.crm.comum.NegocioException;
import tech.vantia.crm.comum.Ref;
import tech.vantia.crm.comum.Referencias;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.security.SecureRandom;
import java.time.LocalDateTime;
import java.util.HexFormat;
import java.util.List;

@Service
@Transactional
public class ChaveApiService {

    public static final String PREFIXO = "vtk_";
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final int MAX_ATIVAS = 10;

    public record NovaChaveReq(@NotBlank(message = "Dê um nome para a chave.") @Size(max = 80, message = "Nome muito longo.") String nome) { }

    public record ChaveDto(Long id, String nome, String prefixo, Ref criadoPor, LocalDateTime criadoEm,
                           LocalDateTime ultimoUso, boolean revogada) {
        static ChaveDto de(ChaveApi c) {
            return new ChaveDto(c.getId(), c.getNome(), c.getPrefixo(), Ref.de(c.getCriadoPor()), c.getCriadoEm(),
                    c.getUltimoUso(), c.isRevogada());
        }
    }

    /** A chave inteira só existe nesta resposta. */
    public record ChaveCriada(ChaveDto chave, String segredo) { }

    private final ChaveApiRepository repo;
    private final Referencias refs;

    public ChaveApiService(ChaveApiRepository repo, Referencias refs) {
        this.repo = repo;
        this.refs = refs;
    }

    @Transactional(readOnly = true)
    public List<ChaveDto> listar() {
        return repo.todas().stream().map(ChaveDto::de).toList();
    }

    public ChaveCriada criar(String nome) {
        if (repo.todas().stream().filter(c -> !c.isRevogada()).count() >= MAX_ATIVAS) {
            throw new NegocioException(HttpStatus.CONFLICT, "Limite de " + MAX_ATIVAS + " chaves ativas. Revogue uma antes.");
        }
        byte[] bytes = new byte[24];
        RANDOM.nextBytes(bytes);
        String segredo = PREFIXO + HexFormat.of().formatHex(bytes);
        ChaveApi c = repo.save(new ChaveApi(nome.trim(), segredo.substring(0, 12), hash(segredo), refs.eu()));
        tech.vantia.crm.auditoria.AuditoriaService.anotar("CHAVE_API", "Criou a chave " + c.getNome());
        return new ChaveCriada(ChaveDto.de(c), segredo);
    }

    /** Marca o último uso (no máximo uma gravação por minuto por chave). */
    public void registrarUso(Long id) {
        repo.buscar(id).ifPresent(c -> {
            LocalDateTime agora = LocalDateTime.now();
            if (c.getUltimoUso() == null || c.getUltimoUso().isBefore(agora.minusMinutes(1))) c.setUltimoUso(agora);
        });
    }

    public void revogar(Long id) {
        var ch = repo.buscar(id).orElseThrow(() -> new NegocioException(HttpStatus.NOT_FOUND, "Chave não encontrada."));
        ch.setRevogada(true);
        tech.vantia.crm.auditoria.AuditoriaService.anotar("CHAVE_API", "Revogou a chave " + ch.getNome());
    }

    public static String hash(String segredo) {
        try {
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(segredo.getBytes(StandardCharsets.UTF_8)));
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }
}
