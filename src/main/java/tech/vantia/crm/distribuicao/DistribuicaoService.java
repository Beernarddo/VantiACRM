package tech.vantia.crm.distribuicao;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import tech.vantia.crm.auth.Acesso;
import tech.vantia.crm.comum.NegocioException;
import tech.vantia.crm.usuario.Usuario;
import tech.vantia.crm.usuario.UsuarioRepository;

import java.util.*;

/**
 * Rodízio de leads. Vale para lead criado sem responsável escolhido por administrador/gestor,
 * importação e integração (o vendedor que cadastra continua dono do próprio lead). A primeira
 * regra ativa que bate escolhe a fila; dentro dela, vai para o próximo depois do último que
 * recebeu, pulando quem estiver desativado.
 */
@Service
@Transactional
public class DistribuicaoService {

    public static final int MAXIMO = 30;

    public record RegraDto(Long id, RegraDistribuicao.Campo campo, String valor, List<Long> usuarios, Long ultimoUsuarioId, boolean ativo) { }

    public record RegraReq(Long id, RegraDistribuicao.Campo campo, String valor, List<Long> usuarios, Boolean ativo) { }

    private static final ObjectMapper JSON = new ObjectMapper();

    private final RegraDistribuicaoRepository repo;
    private final UsuarioRepository usuarios;

    public DistribuicaoService(RegraDistribuicaoRepository repo, UsuarioRepository usuarios) {
        this.repo = repo;
        this.usuarios = usuarios;
    }

    @Transactional(readOnly = true)
    public List<RegraDto> listar() {
        return repo.todas().stream().map(r -> new RegraDto(r.getId(), r.getCampo(), r.getValor(), ids(r.getUsuarios()),
                r.getUltimoUsuarioId(), r.isAtivo())).toList();
    }

    @Transactional(readOnly = true)
    public boolean ativo() {
        return repo.todas().stream().anyMatch(RegraDistribuicao::isAtivo);
    }

    /** Substitui as regras pela lista recebida (a ordem da lista é a ordem de avaliação). */
    public List<RegraDto> salvar(List<RegraReq> lista) {
        Acesso.exigirGestao();
        if (lista == null) lista = List.of();
        if (lista.size() > MAXIMO) throw invalido("No máximo " + MAXIMO + " regras.");
        Map<Long, RegraDistribuicao> atuais = new HashMap<>();
        repo.todas().forEach(r -> atuais.put(r.getId(), r));
        Set<Long> mantidas = new HashSet<>();
        int ordem = 1;
        for (RegraReq q : lista) {
            if (q == null) throw invalido("Regra vazia.");
            List<Long> fila = q.usuarios() == null ? List.of() : new ArrayList<>(new LinkedHashSet<>(q.usuarios()));
            if (fila.isEmpty()) throw invalido("Toda regra precisa de pelo menos uma pessoa na fila.");
            for (Long id : fila) {
                Usuario u = usuarios.buscar(id).orElseThrow(() -> invalido("Usuário da fila não encontrado."));
                if (!u.isAtivo()) throw invalido(u.getNome() + " está desativado.");
                if (!Acesso.Escopo.visivel().inclui(u.getId())) throw invalido("Use só pessoas da sua equipe.");
            }
            String valor = q.valor() == null || q.valor().isBlank() ? null : q.valor().trim();
            if (q.campo() != null && valor == null) throw invalido("Informe o valor da condição (ou deixe a regra para qualquer lead).");
            if (valor != null && valor.length() > 80) throw invalido("Valor da condição muito longo.");
            RegraDistribuicao r;
            if (q.id() != null) {
                r = atuais.get(q.id());
                if (r == null) throw invalido("Regra não encontrada. Recarregue a tela.");
                mantidas.add(q.id());
            } else {
                r = new RegraDistribuicao(ordem);
            }
            r.setOrdem(ordem++);
            r.setCampo(q.campo());
            r.setValor(q.campo() == null ? null : valor);
            r.setUsuarios(json(fila));
            r.setAtivo(q.ativo() == null || q.ativo());
            if (r.getUltimoUsuarioId() != null && !fila.contains(r.getUltimoUsuarioId())) r.setUltimoUsuarioId(null);
            repo.save(r);
        }
        atuais.values().stream().filter(r -> !mantidas.contains(r.getId())).forEach(repo::delete);
        repo.flush();
        return listar();
    }

    /** Escolhe o responsável de um lead novo pelo rodízio. null = nenhuma regra serve. */
    public Usuario escolher(String origem, String campanha, String interesse) {
        for (RegraDistribuicao r : repo.todas()) {
            if (!r.isAtivo() || !bate(r, origem, campanha, interesse)) continue;
            List<Long> fila = ids(r.getUsuarios());
            if (fila.isEmpty()) continue;
            int inicio = r.getUltimoUsuarioId() == null ? -1 : fila.indexOf(r.getUltimoUsuarioId());
            for (int i = 1; i <= fila.size(); i++) {
                Long id = fila.get(Math.floorMod(inicio + i, fila.size()));
                Optional<Usuario> u = usuarios.buscar(id).filter(Usuario::isAtivo);
                if (u.isPresent()) {
                    r.setUltimoUsuarioId(id);
                    return u.get();
                }
            }
        }
        return null;
    }

    private static boolean bate(RegraDistribuicao r, String origem, String campanha, String interesse) {
        if (r.getCampo() == null) return true;
        String v = switch (r.getCampo()) {
            case ORIGEM -> origem;
            case CAMPANHA -> campanha;
            case INTERESSE -> interesse;
        };
        return v != null && v.trim().toLowerCase().contains(r.getValor().toLowerCase());
    }

    private static List<Long> ids(String json) {
        try {
            return json == null ? List.of() : List.of(JSON.readValue(json, Long[].class));
        } catch (Exception e) {
            return List.of();
        }
    }

    private static String json(List<Long> ids) {
        try {
            return JSON.writeValueAsString(ids);
        } catch (Exception e) {
            throw invalido("Fila inválida.");
        }
    }

    private static NegocioException invalido(String msg) {
        return new NegocioException(HttpStatus.BAD_REQUEST, msg);
    }
}
