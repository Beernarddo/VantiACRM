package tech.vantia.crm;

import com.fasterxml.jackson.databind.JsonNode;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;

/** CRM que se adapta ao cliente: modelo por segmento no cadastro e ajuste fino depois. */
class PersonalizacaoTest extends ApiTeste {

    private String contaDoSegmento(String segmento) throws Exception {
        return corpo(post("/api/publico/cadastro", null, Map.of("empresa", "Loja", "nome", "Dona Loja",
                "email", "loja-" + UUID.randomUUID() + "@teste.com", "senha", SENHA, "segmento", segmento))).get("token").asText();
    }

    private List<String> nomes(JsonNode lista) {
        List<String> l = new ArrayList<>();
        lista.forEach(x -> l.add(x.get("nome").asText()));
        return l;
    }

    @Test
    void cadastroComModeloDeEcommerce() throws Exception {
        assertThat(corpo(get("/api/publico/segmentos", null)).size()).isEqualTo(4);
        assertThat(status(post("/api/publico/cadastro", null, Map.of("empresa", "X", "nome", "Y Z",
                "email", "x-" + UUID.randomUUID() + "@teste.com", "senha", SENHA, "segmento", "PADARIA")))).isEqualTo(400);

        String t = contaDoSegmento("ECOMMERCE");
        JsonNode eu = corpo(get("/api/eu", t));
        assertThat(eu.get("empresa").get("segmento").asText()).isEqualTo("ECOMMERCE");
        JsonNode p = eu.get("empresa").get("personalizacao");
        assertThat(p.get("modulosDesligados").toString()).contains("relacionamento");
        assertThat(p.get("campos").get("mensalidade").get("visivel").asBoolean()).isFalse();
        assertThat(p.get("campos").get("tipo").get("rotulo").asText()).isEqualTo("Canal");
        assertThat(p.get("tipos").toString()).contains("WhatsApp");
        assertThat(nomes(corpo(get("/api/funil/etapas", t)))).containsExactly("Novo contato", "Orçamento enviado", "Negociação", "Aguardando pagamento");
        assertThat(nomes(corpo(get("/api/motivos-perda", t)))).contains("Frete caro");

        // Conta sem segmento continua como antes (Assinatura).
        Conta antiga = novaConta("Antiga");
        JsonNode pa = corpo(get("/api/eu", antiga.token())).get("empresa").get("personalizacao");
        assertThat(pa.get("modulosDesligados").size()).isZero();
        assertThat(pa.get("campos").get("mensalidade").get("visivel").asBoolean()).isTrue();
    }

    @Test
    void ajusteFinoEAplicarModelo() throws Exception {
        Conta a = novaConta("A");
        Membro g = novoMembro(a.token(), "GESTOR");
        Map<String, Object> ajuste = Map.of(
                "modulosDesligados", List.of("agenda", "inexistente"),
                "campos", Map.of("instalacao", Map.of("visivel", true, "rotulo", "Frete"),
                        "valor", Map.of("visivel", false, "rotulo", ""),
                        "produto", Map.of("visivel", false, "rotulo", "Produto")),
                "tipos", List.of("Site", " site ", "Balcão", ""));
        assertThat(status(put("/api/empresa/personalizacao", g.token(), ajuste))).isEqualTo(403);
        JsonNode p = corpo(put("/api/empresa/personalizacao", a.token(), ajuste)).get("personalizacao");
        assertThat(p.get("modulosDesligados").toString()).isEqualTo("[\"agenda\"]");
        assertThat(p.get("campos").get("instalacao").get("rotulo").asText()).isEqualTo("Frete");
        // Valor nunca some e volta ao nome original quando vazio.
        assertThat(p.get("campos").get("valor").get("visivel").asBoolean()).isTrue();
        assertThat(p.get("campos").get("valor").get("rotulo").asText()).isEqualTo("Valor total");
        assertThat(p.get("campos").get("produto").get("visivel").asBoolean()).isFalse();
        assertThat(p.get("tipos").toString()).isEqualTo("[\"Site\",\"Balcão\"]");
        // O vendedor lê a mesma personalização.
        assertThat(corpo(get("/api/empresa/personalizacao", g.token())).get("modulosDesligados").toString()).contains("agenda");

        // Aplicar modelo sem oportunidades: troca funil e motivos.
        corpo(post("/api/empresa/segmento", a.token(), Map.of("segmento", "SERVICOS", "trocarFunil", true)));
        assertThat(nomes(corpo(get("/api/funil/etapas", a.token())))).containsExactly("Diagnóstico", "Proposta", "Negociação", "Contrato");
        assertThat(nomes(corpo(get("/api/motivos-perda", a.token())))).contains("Projeto adiado");
        JsonNode eu = corpo(get("/api/eu", a.token())).get("empresa");
        assertThat(eu.get("segmento").asText()).isEqualTo("SERVICOS");
        assertThat(eu.get("personalizacao").get("campos").get("instalacao").get("rotulo").asText()).isEqualTo("Implantação");

        // Com oportunidade, o funil não é trocado (409), mas sem trocar funil o modelo aplica.
        post("/api/oportunidades", a.token(), Map.of("titulo", "Projeto X", "valor", 100));
        assertThat(status(post("/api/empresa/segmento", a.token(), Map.of("segmento", "GENERICO", "trocarFunil", true)))).isEqualTo(409);
        assertThat(nomes(corpo(get("/api/funil/etapas", a.token())))).containsExactly("Diagnóstico", "Proposta", "Negociação", "Contrato");
        corpo(post("/api/empresa/segmento", a.token(), Map.of("segmento", "GENERICO", "trocarFunil", false)));
        assertThat(corpo(get("/api/eu", a.token())).get("empresa").get("personalizacao").get("campos").get("tipo").get("visivel").asBoolean()).isFalse();
        assertThat(status(post("/api/empresa/segmento", a.token(), Map.of("segmento", "???")))).isEqualTo(400);
        assertThat(status(post("/api/empresa/segmento", g.token(), Map.of("segmento", "GENERICO")))).isEqualTo(403);
    }
}
