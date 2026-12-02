package tech.vantia.crm;

import com.fasterxml.jackson.databind.JsonNode;
import org.junit.jupiter.api.Test;

import java.util.List;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;

/** Tabelas de preço livres: colunas e linhas da empresa, isoladas entre empresas. */
class TabelasPrecoTest extends ApiTeste {

    private static Map<String, Object> tabela(String nome, List<List<String>> linhas) {
        return Map.of("nome", nome, "descricao", "Vigente em dezembro",
                "colunas", List.of(Map.of("nome", "Produto", "tipo", "TEXTO"), Map.of("nome", "Mensal 12m", "tipo", "MOEDA"),
                        Map.of("nome", "Mensal 24m", "tipo", "MOEDA"), Map.of("nome", "Desconto", "tipo", "PERCENTUAL")),
                "linhas", linhas);
    }

    @Test
    void tabelaLivreComValidacao() throws Exception {
        Conta a = novaConta("A");
        Membro v = novoMembro(a.token(), "VENDEDOR");
        var linhas = List.of(List.of("Link 500 MB", "1.500,00", "1.350,00", "10%"), List.of("Link 1 GB", "2500", "2.250,00", ""),
                List.of("", "", "", ""));
        assertThat(status(post("/api/tabelas-preco", v.token(), tabela("Links", linhas)))).isEqualTo(403);
        long id = id(post("/api/tabelas-preco", a.token(), tabela("Links", linhas)));

        JsonNode t = corpo(get("/api/tabelas-preco/" + id, v.token()));
        assertThat(t.get("colunas")).hasSize(4);
        assertThat(t.get("linhas")).as("linha vazia sai").hasSize(2);
        assertThat(t.get("linhas").get(0).get(1).asText()).isEqualTo("1.500,00");
        assertThat(t.get("podeEditar").asBoolean()).isFalse();
        assertThat(corpo(get("/api/tabelas-preco", v.token())).get(0).get("linhas").asInt()).isEqualTo(2);

        assertThat(status(post("/api/tabelas-preco", a.token(), tabela("Erro", List.of(List.of("X", "abc", "", "")))))).isEqualTo(400);
        assertThat(status(post("/api/tabelas-preco", a.token(), Map.of("nome", "Sem colunas", "colunas", List.of(), "linhas", List.of())))).isEqualTo(400);
        assertThat(status(post("/api/tabelas-preco", a.token(), Map.of("nome", "Repetida", "linhas", List.of(),
                "colunas", List.of(Map.of("nome", "A", "tipo", "TEXTO"), Map.of("nome", "a", "tipo", "TEXTO")))))).isEqualTo(400);

        long copia = id(post("/api/tabelas-preco/" + id + "/duplicar", a.token(), null));
        assertThat(corpo(get("/api/tabelas-preco/" + copia, a.token())).get("nome").asText()).isEqualTo("Cópia de Links");
        put("/api/tabelas-preco/" + copia, a.token(), tabela("Links promo", List.of(List.of("Link 300 MB", "99,90", "", "5"))));
        assertThat(corpo(get("/api/tabelas-preco/" + copia, a.token())).get("linhas")).hasSize(1);

        Conta b = novaConta("B");
        assertThat(corpo(get("/api/tabelas-preco", b.token()))).isEmpty();
        assertThat(status(get("/api/tabelas-preco/" + id, b.token()))).isEqualTo(404);
        assertThat(status(delete("/api/tabelas-preco/" + id, a.token()))).isEqualTo(204);
        assertThat(status(get("/api/tabelas-preco/" + id, a.token()))).isEqualTo(404);
    }
}
