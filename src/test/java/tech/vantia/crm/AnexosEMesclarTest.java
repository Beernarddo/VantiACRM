package tech.vantia.crm;

import com.fasterxml.jackson.databind.JsonNode;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockMultipartFile;
import org.springframework.test.web.servlet.ResultActions;

import java.nio.charset.StandardCharsets;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.multipart;

/** Anexos na ficha e junção de cadastros duplicados. */
class AnexosEMesclarTest extends ApiTeste {

    private ResultActions anexar(String token, String param, long alvo, String nome, byte[] conteudo) throws Exception {
        return mvc.perform(multipart("/api/anexos").file(new MockMultipartFile("arquivo", nome, "application/pdf", conteudo))
                .param(param, String.valueOf(alvo)).header("Authorization", "Bearer " + token));
    }

    @Test
    void anexosDoClienteEDaOportunidade() throws Exception {
        Conta a = novaConta("A");
        Membro v1 = novoMembro(a.token(), "VENDEDOR");
        Membro v2 = novoMembro(a.token(), "VENDEDOR");
        long cli = id(post("/api/organizacoes", v1.token(), Map.of("nome", "Hotel Azul")));
        long op = id(post("/api/oportunidades", v1.token(), Map.of("titulo", "Link", "organizacaoId", cli)));

        long anexo = id(anexar(v1.token(), "organizacaoId", cli, "../../contrato.pdf", "PDF-1".getBytes(StandardCharsets.UTF_8)));
        JsonNode lista = corpo(get("/api/anexos?organizacaoId=" + cli, v2.token()));
        assertThat(lista).hasSize(1);
        assertThat(lista.get(0).get("nome").asText()).isEqualTo("contrato.pdf");
        assertThat(get("/api/anexos/" + anexo + "/arquivo", v2.token()).andReturn().getResponse().getContentAsString()).isEqualTo("PDF-1");
        assertThat(status(delete("/api/anexos/" + anexo, v2.token()))).as("só quem enviou ou a gestão").isEqualTo(403);

        long anexoOp = id(anexar(v1.token(), "oportunidadeId", op, "proposta.pdf", new byte[]{1, 2, 3}));
        assertThat(status(get("/api/anexos?oportunidadeId=" + op, v2.token()))).as("oportunidade de outro vendedor").isEqualTo(404);
        assertThat(status(get("/api/anexos/" + anexoOp + "/arquivo", v2.token()))).isEqualTo(404);
        assertThat(status(anexar(v1.token(), "oportunidadeId", op, "virus.exe", new byte[]{1}))).isEqualTo(400);

        Conta b = novaConta("B");
        assertThat(status(get("/api/anexos/" + anexo + "/arquivo", b.token()))).isEqualTo(404);
        assertThat(status(anexar(b.token(), "organizacaoId", cli, "x.pdf", new byte[]{1}))).isEqualTo(404);

        // Excluir a oportunidade leva os anexos dela.
        assertThat(status(delete("/api/oportunidades/" + op, a.token()))).isEqualTo(204);
        assertThat(status(delete("/api/anexos/" + anexo, v1.token()))).isEqualTo(204);
    }

    @Test
    void mesclarDuplicados() throws Exception {
        Conta a = novaConta("A");
        Membro v = novoMembro(a.token(), "VENDEDOR");
        long principal = id(post("/api/organizacoes", a.token(), Map.of("nome", "Padaria Sol")));
        long dup = id(post("/api/organizacoes", a.token(), Map.of("nome", "Padaria do Sol", "documento", "11222333000144",
                "telefone", "(11) 3333-4444")));
        id(post("/api/contatos", a.token(), Map.of("nome", "Ana", "organizacaoId", dup)));
        id(post("/api/oportunidades", a.token(), Map.of("titulo", "Link", "organizacaoId", dup)));
        post("/api/organizacoes/" + dup + "/relacionamentos", a.token(), Map.of("tipo", "Telefone", "descricao", "Ligou"));
        anexar(a.token(), "organizacaoId", dup, "contrato.pdf", new byte[]{9});

        assertThat(status(post("/api/organizacoes/" + principal + "/mesclar", v.token(), Map.of("duplicadoId", dup)))).isEqualTo(403);
        assertThat(status(post("/api/organizacoes/" + principal + "/mesclar", a.token(), Map.of("duplicadoId", principal)))).isEqualTo(400);
        JsonNode r = corpo(post("/api/organizacoes/" + principal + "/mesclar", a.token(), Map.of("duplicadoId", dup)));
        assertThat(r.get("contatos").asInt()).isEqualTo(1);
        assertThat(r.get("oportunidades").asInt()).isEqualTo(1);
        assertThat(r.get("anexos").asInt()).isEqualTo(1);
        assertThat(r.get("organizacao").get("documento").asText()).isEqualTo("11222333000144");
        assertThat(r.get("organizacao").get("telefone").asText()).isEqualTo("(11) 3333-4444");

        assertThat(status(get("/api/organizacoes/" + dup, a.token()))).isEqualTo(404);
        JsonNode ficha = corpo(get("/api/organizacoes/" + principal, a.token()));
        assertThat(ficha.get("contatos")).hasSize(1);
        assertThat(ficha.get("oportunidades")).hasSize(1);
        assertThat(ficha.get("relacionamentos")).hasSize(1);
        assertThat(corpo(get("/api/anexos?organizacaoId=" + principal, a.token()))).hasSize(1);

        // Outra empresa não consegue juntar cadastros da A.
        Conta b = novaConta("B");
        long daB = id(post("/api/organizacoes", b.token(), Map.of("nome", "Da B")));
        assertThat(status(post("/api/organizacoes/" + daB + "/mesclar", b.token(), Map.of("duplicadoId", principal)))).isEqualTo(404);
    }
}
