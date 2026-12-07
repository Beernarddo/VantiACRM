package tech.vantia.crm;

import com.fasterxml.jackson.databind.JsonNode;
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.mock.web.MockMultipartFile;
import org.springframework.test.web.servlet.ResultActions;

import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.multipart;

/** Porta de entrada para outros CRMs: chave de API, API de integração e importação de planilha. */
class IntegracaoTest extends ApiTeste {

    private String novaChave(String tokenAdmin) throws Exception {
        JsonNode r = corpo(post("/api/chaves", suporte(tokenAdmin), Map.of("nome", "Meu outro CRM")));
        return r.get("segredo").asText();
    }

    private ResultActions comChave(String metodo, String url, String chave, Object corpo) throws Exception {
        var b = "GET".equals(metodo)
                ? org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get(url)
                : org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post(url)
                    .contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsString(corpo));
        return mvc.perform(b.header("X-Api-Key", chave));
    }

    private ResultActions importar(String url, String token, byte[] arquivo, String nome) throws Exception {
        return mvc.perform(multipart(url).file(new MockMultipartFile("arquivo", nome, "text/csv", arquivo))
                .header("Authorization", "Bearer " + token));
    }

    @Test
    void chaveSoAbreAIntegracaoESoOAdminCria() throws Exception {
        Conta a = novaConta("Empresa A");
        Membro gestor = novoMembro(a.token(), "GESTOR");
        assertThat(status(post("/api/chaves", gestor.token(), Map.of("nome", "x")))).isEqualTo(403);

        String chave = novaChave(a.token());
        assertThat(chave).startsWith("vtk_");
        assertThat(corpo(get("/api/chaves", sup(a))).toString()).doesNotContain(chave);

        assertThat(corpo(comChave("GET", "/api/integracao/v1/ping", chave, null)).get("empresa").asText()).isEqualTo("Empresa A");
        assertThat(status(comChave("GET", "/api/leads", chave, null))).as("chave não abre a API das telas").isEqualTo(401);
        assertThat(status(get("/api/integracao/v1/ping", a.token()))).as("login não abre a integração").isEqualTo(401);
        assertThat(status(comChave("GET", "/api/integracao/v1/ping", "vtk_inventada", null))).isEqualTo(401);
        assertThat(status(get("/api/integracao/v1/ping", null))).isEqualTo(401);

        long id = corpo(get("/api/chaves", sup(a))).get(0).get("id").asLong();
        delete("/api/chaves/" + id, sup(a));
        assertThat(status(comChave("GET", "/api/integracao/v1/ping", chave, null))).as("revogada").isEqualTo(401);
    }

    @Test
    void chaveParaDeFuncionarSeODonoDeixaDeSerAdmin() throws Exception {
        Conta a = novaConta("A");
        Membro outroAdmin = novoMembro(a.token(), "ADMIN");
        // A chave é criada pela Vantia (suporte), em nome do administrador mais antigo da conta.
        String chave = novaChave(a.token());
        assertThat(status(comChave("GET", "/api/integracao/v1/ping", chave, null))).isEqualTo(200);
        long dono = corpo(get("/api/eu", a.token())).get("usuario").get("id").asLong();
        put("/api/usuarios/" + dono, outroAdmin.token(), Map.of("papel", "VENDEDOR"));
        assertThat(status(comChave("GET", "/api/integracao/v1/ping", chave, null))).isEqualTo(401);
    }

    @Test
    void apiCriaEAtualizaLeadsPeloCodigoSemDuplicar() throws Exception {
        Conta a = novaConta("A");
        Membro vendedor = novoMembro(a.token(), "VENDEDOR");
        String emailVendedor = corpo(get("/api/eu", vendedor.token())).get("usuario").get("email").asText();
        String chave = novaChave(a.token());

        JsonNode r = corpo(comChave("POST", "/api/integracao/v1/leads", chave, List.of(
                Map.of("codigoExterno", "X-1", "razaoSocial", "Alfa", "interesse", "Fibra", "status", "Em contato", "responsavel", emailVendedor),
                Map.of("codigoExterno", "X-2", "razaoSocial", "Beta"),
                Map.of("codigoExterno", "X-3", "interesse", "sem razão social"))));
        assertThat(r.get("criados").asInt()).isEqualTo(2);
        assertThat(r.get("erros").asInt()).isEqualTo(1);
        assertThat(r.get("itens").get(2).get("erro").asText()).isEqualTo("Informe a razão social.");

        JsonNode r2 = corpo(comChave("POST", "/api/integracao/v1/leads", chave, List.of(
                Map.of("codigoExterno", "X-1", "status", "qualificado"))));
        assertThat(r2.get("atualizados").asInt()).isEqualTo(1);

        JsonNode lista = corpo(get("/api/leads?q=alfa", a.token()));
        assertThat(lista.get("total").asLong()).isEqualTo(1);
        JsonNode alfa = lista.get("itens").get(0);
        assertThat(alfa.get("status").asText()).isEqualTo("QUALIFICADO");
        assertThat(alfa.get("interesse").asText()).as("campo que não veio fica como estava").isEqualTo("Fibra");
        assertThat(alfa.get("responsavel").get("id").asLong()).isEqualTo(vendedor.id());
        assertThat(corpo(get("/api/leads", vendedor.token())).get("total").asLong()).as("vendedor vê o lead que veio para ele").isEqualTo(1);
    }

    @Test
    void chaveDeUmaEmpresaSoGravaNela() throws Exception {
        Conta a = novaConta("A");
        Conta b = novaConta("B");
        String chaveA = novaChave(a.token());
        comChave("POST", "/api/integracao/v1/leads", chaveA, List.of(Map.of("codigoExterno", "C-1", "razaoSocial", "Só da A")));
        assertThat(corpo(get("/api/leads", b.token())).get("total").asLong()).isZero();
        assertThat(corpo(get("/api/leads", a.token())).get("total").asLong()).isEqualTo(1);

        // Mesmo código vindo da chave de B cria outro registro, na B.
        String chaveB = novaChave(b.token());
        JsonNode r = corpo(comChave("POST", "/api/integracao/v1/leads", chaveB, List.of(Map.of("codigoExterno", "C-1", "razaoSocial", "Da B"))));
        assertThat(r.get("criados").asInt()).isEqualTo(1);
        assertThat(corpo(get("/api/leads", a.token())).get("itens").get(0).get("razaoSocial").asText()).isEqualTo("Só da A");
    }

    @Test
    void apiDeOportunidadesAchaEmpresaEtapaEStatus() throws Exception {
        Conta a = novaConta("A");
        String chave = novaChave(a.token());
        JsonNode r = corpo(comChave("POST", "/api/integracao/v1/oportunidades", chave, List.of(
                Map.of("codigoExterno", "OP-1", "empresa", "Mercado Sol", "cnpj", "11.222.333/0001-44", "produto", "Link", "etapa", "proposta",
                        "mensalidade", "1.200,00", "valor", "14400", "previsaoFechamento", "31/12/2026"),
                Map.of("codigoExterno", "OP-2", "cnpj", "11222333000144", "produto", "Voz", "status", "Ganha", "valor", 300),
                Map.of("codigoExterno", "OP-3", "empresa", "X", "etapa", "Etapa que não existe"))));
        assertThat(r.get("criados").asInt()).isEqualTo(2);
        assertThat(r.get("itens").get(2).get("erro").asText()).contains("não existe no funil");
        // Só "Mercado Sol": a OP-2 achou a mesma pelo CNPJ, e a empresa "X" da linha com erro foi desfeita junto.
        assertThat(corpo(get("/api/organizacoes", a.token())).get("total").asLong()).as("empresa pelo CNPJ, sem duplicar").isEqualTo(1);

        long op1 = r.get("itens").get(0).get("id").asLong();
        JsonNode o1 = corpo(get("/api/oportunidades/" + op1, a.token())).get("oportunidade");
        assertThat(o1.get("titulo").asText()).isEqualTo("Link - Mercado Sol");
        assertThat(o1.get("etapa").get("nome").asText()).isEqualTo("Proposta");
        assertThat(o1.get("mensalidade").decimalValue()).isEqualByComparingTo("1200");
        assertThat(o1.get("previsaoFechamento").asText()).isEqualTo("2026-12-31");
        long op2 = r.get("itens").get(1).get("id").asLong();
        assertThat(corpo(get("/api/oportunidades/" + op2, a.token())).get("oportunidade").get("status").asText()).isEqualTo("GANHA");

        JsonNode r2 = corpo(comChave("POST", "/api/integracao/v1/oportunidades", chave, List.of(
                Map.of("codigoExterno", "OP-1", "valor", "20.000,00", "status", "perdida", "motivoPerda", "Preço"))));
        assertThat(r2.get("atualizados").asInt()).isEqualTo(1);
        JsonNode o1b = corpo(get("/api/oportunidades/" + op1, a.token())).get("oportunidade");
        assertThat(o1b.get("valor").decimalValue()).isEqualByComparingTo("20000");
        assertThat(o1b.get("status").asText()).isEqualTo("PERDIDA");
        assertThat(o1b.get("motivoPerda").asText()).isEqualTo("Preço");
        assertThat(o1b.get("produto").asText()).isEqualTo("Link");
    }

    @Test
    void importaPlanilhaDoExcelBrasileiro() throws Exception {
        Conta a = novaConta("A");
        String csv = "Razão Social;CNPJ;Interesse;Situação;Telefone;Coluna estranha\r\n"
                + "Açougue São João;12.345.678/0001-90;Fibra;Novo;(11) 3333-4444;x\r\n"
                + ";;;;;sem razão\r\n"
                + "\"Padaria \"\"Pão Quente\"\"\";;Voz;Em contato;;\r\n";
        // Excel salva "CSV" em Windows-1252: acentos precisam chegar certos.
        JsonNode r = corpo(importar("/api/importacao/leads", a.token(), csv.getBytes(Charset.forName("windows-1252")), "leads.csv"));
        assertThat(r.get("criados").asInt()).isEqualTo(2);
        assertThat(r.get("erros").asInt()).isEqualTo(1);
        assertThat(r.get("itens").get(1).get("linha").asInt()).as("número da linha na planilha").isEqualTo(3);
        assertThat(r.get("colunasIgnoradas").get(0).asText()).isEqualTo("Coluna estranha");
        JsonNode lista = corpo(get("/api/leads?q=joão", a.token()));
        assertThat(lista.get("itens").get(0).get("razaoSocial").asText()).isEqualTo("Açougue São João");
        assertThat(corpo(get("/api/leads?q=quente", a.token())).get("itens").get(0).get("razaoSocial").asText()).isEqualTo("Padaria \"Pão Quente\"");

        String ops = "﻿Código externo,Empresa,Produto,Etapa,Valor total\n"
                + "P-1,Loja Azul,Plano Pro,Negociação,\"1.500,00\"\n";
        JsonNode ro = corpo(importar("/api/importacao/oportunidades", a.token(), ops.getBytes(StandardCharsets.UTF_8), "ops.csv"));
        assertThat(ro.get("criados").asInt()).isEqualTo(1);
        JsonNode op = corpo(get("/api/oportunidades?q=P-1", a.token())).get("itens").get(0);
        assertThat(op.get("valor").decimalValue()).isEqualByComparingTo("1500");
        assertThat(op.get("etapa").get("nome").asText()).isEqualTo("Negociação");

        assertThat(status(importar("/api/importacao/leads", a.token(), new byte[]{1, 2}, "planilha.xlsx"))).isEqualTo(400);
        assertThat(status(get("/api/importacao/modelo/leads", a.token()))).isEqualTo(200);
    }

    @Test
    void vendedorImportaSoParaSiENaoSobrescreveOutros() throws Exception {
        Conta a = novaConta("A");
        Membro v1 = novoMembro(a.token(), "VENDEDOR");
        Membro v2 = novoMembro(a.token(), "VENDEDOR");
        String csv = "Código;Razão social\nV2-1;Do vendedor 2\n";
        importar("/api/importacao/leads", v2.token(), csv.getBytes(StandardCharsets.UTF_8), "a.csv");
        String csv1 = "Código;Razão social\nV2-1;Tentando sobrescrever\nV1-1;Do vendedor 1\n";
        JsonNode r = corpo(importar("/api/importacao/leads", v1.token(), csv1.getBytes(StandardCharsets.UTF_8), "b.csv"));
        assertThat(r.get("erros").asInt()).isEqualTo(1);
        assertThat(r.get("criados").asInt()).isEqualTo(1);
        assertThat(corpo(get("/api/leads", v2.token())).get("itens").get(0).get("razaoSocial").asText()).isEqualTo("Do vendedor 2");
    }
}
