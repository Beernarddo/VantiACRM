package tech.vantia.crm.anexo;

import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.multipart.MultipartFile;
import tech.vantia.crm.auth.Acesso;
import tech.vantia.crm.comum.NegocioException;
import tech.vantia.crm.comum.Referencias;
import tech.vantia.crm.oportunidade.Oportunidade;
import tech.vantia.crm.oportunidade.OportunidadeService;
import tech.vantia.crm.organizacao.Organizacao;
import tech.vantia.crm.organizacao.OrganizacaoRepository;

import java.io.IOException;
import java.time.LocalDateTime;
import java.util.List;
import java.util.Set;

/**
 * Anexos da ficha. Cliente: quem vê o cliente vê os anexos. Oportunidade: segue a carteira
 * (vendedor só as dele). Apagar: quem enviou ou a gestão. Até 5 MB por arquivo e 500 MB por empresa.
 */
@Service
@Transactional
public class AnexoService {

    public static final long MAX_ARQUIVO = 5L * 1024 * 1024;
    public static final long MAX_EMPRESA = 500L * 1024 * 1024;
    private static final Set<String> BLOQUEADOS = Set.of("exe", "bat", "cmd", "com", "msi", "js", "vbs", "ps1", "scr", "jar", "sh", "html", "htm", "svg");

    public record AnexoDto(Long id, String nome, String tipo, long tamanho, Long usuarioId, String usuarioNome, LocalDateTime criadoEm) { }

    public record Arquivo(String nome, String tipo, byte[] conteudo) { }

    private final AnexoRepository repo;
    private final OrganizacaoRepository organizacoes;
    private final OportunidadeService oportunidades;
    private final Referencias refs;

    public AnexoService(AnexoRepository repo, OrganizacaoRepository organizacoes, OportunidadeService oportunidades, Referencias refs) {
        this.repo = repo;
        this.organizacoes = organizacoes;
        this.oportunidades = oportunidades;
        this.refs = refs;
    }

    @Transactional(readOnly = true)
    public List<AnexoDto> listar(Long organizacaoId, Long oportunidadeId) {
        if (oportunidadeId != null) {
            oportunidades.buscar(oportunidadeId);
            return repo.listaDaOportunidade(oportunidadeId);
        }
        if (organizacaoId != null) {
            organizacao(organizacaoId);
            return repo.listaDaOrganizacao(organizacaoId);
        }
        throw new NegocioException(HttpStatus.BAD_REQUEST, "Informe o cliente ou a oportunidade.");
    }

    public AnexoDto anexar(Long organizacaoId, Long oportunidadeId, MultipartFile arquivo) throws IOException {
        if ((organizacaoId == null) == (oportunidadeId == null)) {
            throw new NegocioException(HttpStatus.BAD_REQUEST, "Anexe ao cliente ou à oportunidade.");
        }
        if (arquivo == null || arquivo.isEmpty()) throw new NegocioException(HttpStatus.BAD_REQUEST, "Escolha um arquivo.");
        if (arquivo.getSize() > MAX_ARQUIVO) throw new NegocioException(HttpStatus.PAYLOAD_TOO_LARGE, "Arquivo maior que 5 MB.");
        String nome = nomeSeguro(arquivo.getOriginalFilename());
        String ext = nome.contains(".") ? nome.substring(nome.lastIndexOf('.') + 1).toLowerCase() : "";
        if (BLOQUEADOS.contains(ext)) throw new NegocioException(HttpStatus.BAD_REQUEST, "Tipo de arquivo não permitido.");
        if (repo.espacoUsado() + arquivo.getSize() > MAX_EMPRESA) {
            throw new NegocioException(HttpStatus.CONFLICT, "Espaço de anexos da empresa esgotado (500 MB). Apague arquivos antigos.");
        }
        Organizacao org = organizacaoId == null ? null : organizacao(organizacaoId);
        Oportunidade op = oportunidadeId == null ? null : oportunidades.buscar(oportunidadeId);
        String tipo = Referencias.texto(arquivo.getContentType());
        Anexo a = repo.save(new Anexo(org, op, nome, tipo == null ? "application/octet-stream" : truncar(tipo, 120),
                arquivo.getBytes(), refs.eu()));
        if (op != null) oportunidades.registrar(op, "Anexou o arquivo \"" + nome + "\".");
        return new AnexoDto(a.getId(), a.getNome(), a.getTipo(), a.getTamanho(), a.getUsuario().getId(), a.getUsuario().getNome(), a.getCriadoEm());
    }

    @Transactional(readOnly = true)
    public Arquivo baixar(Long id) {
        Anexo a = acessivel(id);
        return new Arquivo(a.getNome(), a.getTipo(), a.getConteudo());
    }

    public void apagar(Long id) {
        Anexo a = acessivel(id);
        if (Acesso.eu().papel() == tech.vantia.crm.usuario.Papel.VENDEDOR && !a.getUsuario().getId().equals(Acesso.eu().id())) {
            throw new NegocioException(HttpStatus.FORBIDDEN, "Só quem enviou ou a gestão pode apagar o anexo.");
        }
        if (a.getOportunidade() != null) oportunidades.registrar(a.getOportunidade(), "Apagou o anexo \"" + a.getNome() + "\".");
        repo.delete(a);
    }

    private Anexo acessivel(Long id) {
        Anexo a = repo.buscar(id).orElseThrow(() -> NegocioException.naoEncontrado("Anexo"));
        if (a.getOportunidade() != null) oportunidades.buscar(a.getOportunidade().getId());
        return a;
    }

    private Organizacao organizacao(Long id) {
        return organizacoes.buscar(id).orElseThrow(() -> new NegocioException(HttpStatus.NOT_FOUND, "Cliente não encontrado."));
    }

    static String nomeSeguro(String original) {
        String n = original == null ? "" : original.replace('\\', '/');
        n = n.substring(n.lastIndexOf('/') + 1).replaceAll("[\\p{Cntrl}\"<>|:*?]", "_").trim();
        if (n.isEmpty() || n.equals(".") || n.equals("..")) n = "arquivo";
        return truncar(n, 200);
    }

    private static String truncar(String s, int max) { return s.length() > max ? s.substring(s.length() - max) : s; }
}
