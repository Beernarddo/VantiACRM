package tech.vantia.crm.produto;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import tech.vantia.crm.auth.Acesso;
import tech.vantia.crm.comum.NegocioException;
import tech.vantia.crm.comum.Referencias;
import tech.vantia.crm.comum.Ref;

import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

/**
 * Tabelas de preço livres. Todos consultam (e usam na proposta); administrador e gestor montam.
 * Cada tabela tem até 20 colunas (Texto, R$, Número ou %) e até 2.000 linhas.
 */
@Service
@Transactional
public class TabelaPrecoService {

    public static final int MAX_COLUNAS = 20;
    public static final int MAX_LINHAS = 2000;
    public static final int MAX_CELULA = 300;

    public enum TipoColuna { TEXTO, MOEDA, NUMERO, PERCENTUAL }

    public record Coluna(@NotBlank(message = "Toda coluna precisa de nome.") @Size(max = 60, message = "Nome de coluna muito longo.") String nome,
                         @NotNull(message = "Escolha o tipo da coluna.") TipoColuna tipo) { }

    public record TabelaReq(@NotBlank(message = "Dê um nome para a tabela.") @Size(max = 120, message = "Nome muito longo.") String nome,
                            @Size(max = 1000, message = "Descrição muito longa.") String descricao,
                            @NotNull List<Coluna> colunas,
                            @NotNull List<List<String>> linhas) { }

    public record Resumo(Long id, String nome, String descricao, List<String> colunas, int linhas, Ref atualizadoPor, LocalDateTime atualizadoEm) { }

    public record Tabela(Long id, String nome, String descricao, List<Coluna> colunas, List<List<String>> linhas,
                         Ref atualizadoPor, LocalDateTime atualizadoEm, boolean podeEditar) { }

    private final TabelaPrecoRepository repo;
    private final Referencias refs;
    private final ObjectMapper json;

    public TabelaPrecoService(TabelaPrecoRepository repo, Referencias refs, ObjectMapper json) {
        this.repo = repo;
        this.refs = refs;
        this.json = json;
    }

    @Transactional(readOnly = true)
    public List<Resumo> listar() {
        return repo.ativas().stream().map(t -> {
            Tabela d = de(t);
            return new Resumo(t.getId(), t.getNome(), t.getDescricao(), d.colunas().stream().map(Coluna::nome).toList(),
                    d.linhas().size(), Ref.de(t.getAtualizadoPor()), t.getAtualizadoEm());
        }).toList();
    }

    @Transactional(readOnly = true)
    public Tabela detalhe(Long id) {
        return de(buscar(id));
    }

    public Tabela criar(TabelaReq r) {
        Acesso.exigirGestao();
        TabelaPreco t = new TabelaPreco(r.nome().trim());
        preencher(t, r);
        return de(repo.save(t));
    }

    public Tabela atualizar(Long id, TabelaReq r) {
        Acesso.exigirGestao();
        TabelaPreco t = buscar(id);
        t.setNome(r.nome().trim());
        preencher(t, r);
        repo.flush();
        return de(t);
    }

    public Tabela duplicar(Long id) {
        Acesso.exigirGestao();
        TabelaPreco o = buscar(id);
        String nome = "Cópia de " + o.getNome();
        TabelaPreco t = new TabelaPreco(nome.length() > 120 ? nome.substring(0, 120) : nome);
        t.setDescricao(o.getDescricao());
        t.setColunas(o.getColunas());
        t.setLinhas(o.getLinhas());
        t.setAtualizadoPor(refs.eu());
        return de(repo.save(t));
    }

    public void excluir(Long id) {
        Acesso.exigirGestao();
        buscar(id).setAtivo(false);
    }

    private TabelaPreco buscar(Long id) {
        return repo.buscar(id).orElseThrow(() -> NegocioException.naoEncontrado("Tabela de preço"));
    }

    private void preencher(TabelaPreco t, TabelaReq r) {
        if (r.colunas().isEmpty()) throw invalido("A tabela precisa de pelo menos uma coluna.");
        if (r.colunas().size() > MAX_COLUNAS) throw invalido("No máximo " + MAX_COLUNAS + " colunas.");
        if (r.linhas().size() > MAX_LINHAS) throw invalido("No máximo " + MAX_LINHAS + " linhas por tabela.");
        Set<String> nomes = new HashSet<>();
        List<Coluna> colunas = new ArrayList<>();
        for (Coluna c : r.colunas()) {
            if (c == null || c.nome() == null || c.nome().isBlank() || c.tipo() == null) throw invalido("Toda coluna precisa de nome e tipo.");
            String nome = c.nome().trim();
            if (nome.length() > 60) throw invalido("Nome de coluna muito longo: " + nome.substring(0, 20) + "…");
            if (!nomes.add(nome.toLowerCase())) throw invalido("Coluna repetida: " + nome);
            colunas.add(new Coluna(nome, c.tipo()));
        }
        List<List<String>> linhas = new ArrayList<>();
        int n = 0;
        for (List<String> l : r.linhas()) {
            n++;
            if (l == null) continue;
            List<String> celulas = new ArrayList<>();
            boolean vazia = true;
            for (int i = 0; i < colunas.size(); i++) {
                String v = i < l.size() && l.get(i) != null ? l.get(i).trim() : "";
                if (v.length() > MAX_CELULA) throw invalido("Linha " + n + ": texto muito longo na coluna " + colunas.get(i).nome() + ".");
                if (!v.isEmpty()) {
                    vazia = false;
                    if (colunas.get(i).tipo() != TipoColuna.TEXTO && numero(v) == null) {
                        throw invalido("Linha " + n + ", coluna " + colunas.get(i).nome() + ": \"" + v + "\" não é um número.");
                    }
                }
                celulas.add(v);
            }
            if (!vazia) linhas.add(celulas);
        }
        t.setDescricao(Referencias.texto(r.descricao()));
        t.setColunas(escrever(colunas));
        t.setLinhas(escrever(linhas));
        if (t.getLinhas().length() > 1_000_000) throw invalido("Tabela grande demais. Divida em duas.");
        t.setAtualizadoPor(refs.eu());
    }

    /** Aceita "1.234,56", "1234.56", "R$ 99,90", "15%". */
    static java.math.BigDecimal numero(String v) {
        String s = v.replace("R$", "").replace("%", "").replace(" ", "").trim();
        if (s.isEmpty()) return null;
        if (s.contains(",")) s = s.replace(".", "").replace(",", ".");
        try { return new java.math.BigDecimal(s); } catch (NumberFormatException e) { return null; }
    }

    private Tabela de(TabelaPreco t) {
        try {
            List<Coluna> colunas = List.of(json.readValue(t.getColunas(), Coluna[].class));
            List<List<String>> linhas = json.readValue(t.getLinhas(), json.getTypeFactory().constructCollectionType(List.class,
                    json.getTypeFactory().constructCollectionType(List.class, String.class)));
            return new Tabela(t.getId(), t.getNome(), t.getDescricao(), colunas, linhas, Ref.de(t.getAtualizadoPor()), t.getAtualizadoEm(),
                    Acesso.eu().papel() != tech.vantia.crm.usuario.Papel.VENDEDOR);
        } catch (JsonProcessingException e) {
            throw new IllegalStateException("Tabela de preço " + t.getId() + " com JSON inválido", e);
        }
    }

    private String escrever(Object o) {
        try { return json.writeValueAsString(o); } catch (JsonProcessingException e) { throw new IllegalStateException(e); }
    }

    private static NegocioException invalido(String msg) { return new NegocioException(HttpStatus.BAD_REQUEST, msg); }
}
