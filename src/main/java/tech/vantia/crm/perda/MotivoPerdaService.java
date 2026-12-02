package tech.vantia.crm.perda;

import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import tech.vantia.crm.auth.Acesso;
import tech.vantia.crm.comum.NegocioException;

import java.util.*;

/**
 * Lista de motivos de perda da empresa. A gestão edita a lista inteira de uma vez (como as etapas).
 * Motivo removido que já foi usado vira inativo, para o relatório continuar mostrando o nome.
 */
@Service
@Transactional
public class MotivoPerdaService {

    public static final int MAXIMO = 40;
    public static final List<String> PADRAO = List.of("Preço", "Escolheu concorrente", "Sem orçamento",
            "Sem resposta", "Não era o momento", "Produto não atende");

    public record MotivoDto(Long id, String nome, boolean ativo) {
        static MotivoDto de(MotivoPerda m) { return new MotivoDto(m.getId(), m.getNome(), m.isAtivo()); }
    }

    /** id null = novo. A ordem da lista é a ordem de exibição. */
    public record MotivoReq(Long id, String nome, Boolean ativo) { }

    private final MotivoPerdaRepository repo;

    public MotivoPerdaService(MotivoPerdaRepository repo) {
        this.repo = repo;
    }

    @Transactional(readOnly = true)
    public List<MotivoDto> listar(boolean inativos) {
        return (inativos ? repo.todos() : repo.ativos()).stream().map(MotivoDto::de).toList();
    }

    /** Nomes dos motivos ativos (para validar o "Perdeu"). */
    @Transactional(readOnly = true)
    public List<String> nomesAtivos() {
        return repo.ativos().stream().map(MotivoPerda::getNome).toList();
    }

    /** Lista padrão de uma conta nova. Roda no cadastro, como SISTEMA. */
    public void criarPadrao(Long empresaId) {
        criarPadrao(empresaId, PADRAO);
    }

    public void criarPadrao(Long empresaId, List<String> nomes) {
        int ordem = 1;
        for (String nome : nomes) {
            MotivoPerda m = new MotivoPerda(nome, ordem++);
            m.setEmpresaId(empresaId);
            repo.save(m);
        }
    }

    public List<MotivoDto> salvar(List<MotivoReq> lista) {
        Acesso.exigirGestao();
        if (lista == null) lista = List.of();
        if (lista.size() > MAXIMO) throw invalido("No máximo " + MAXIMO + " motivos.");
        Set<String> nomes = new HashSet<>();
        for (MotivoReq r : lista) {
            if (r == null || r.nome() == null || r.nome().isBlank()) throw invalido("Todo motivo precisa de nome.");
            if (r.nome().trim().length() > 80) throw invalido("Nome de motivo muito longo (máximo 80).");
            if (!nomes.add(r.nome().trim().toLowerCase())) throw invalido("O motivo \"" + r.nome().trim() + "\" está repetido.");
        }
        Map<Long, MotivoPerda> atuais = new HashMap<>();
        repo.todos().forEach(m -> atuais.put(m.getId(), m));
        Set<Long> recebidos = new HashSet<>();
        int ordem = 1;
        for (MotivoReq r : lista) {
            MotivoPerda m;
            if (r.id() != null) {
                m = atuais.get(r.id());
                if (m == null) throw invalido("Motivo não encontrado. Recarregue a tela.");
                recebidos.add(r.id());
            } else {
                m = repo.save(new MotivoPerda(r.nome().trim(), ordem));
            }
            m.setNome(r.nome().trim());
            m.setOrdem(ordem++);
            m.setAtivo(r.ativo() == null || r.ativo());
        }
        // Os que sumiram da lista são desativados (o histórico guarda o nome, não o id).
        for (MotivoPerda m : atuais.values()) if (!recebidos.contains(m.getId())) m.setAtivo(false);
        repo.flush();
        return listar(true);
    }

    private static NegocioException invalido(String msg) {
        return new NegocioException(HttpStatus.BAD_REQUEST, msg);
    }
}
