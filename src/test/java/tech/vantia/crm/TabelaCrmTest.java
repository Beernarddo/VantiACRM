package tech.vantia.crm;

import com.fasterxml.jackson.databind.JsonNode;
import org.junit.jupiter.api.Test;

import java.time.LocalDate;
import java.util.HashMap;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;

/** Tabela padrão do CRM (leads e oportunidades, mesmas colunas que o Nexo puxa). */
class TabelaCrmTest extends ApiTeste {

    private Map<String, Object> lead(String razao, String codigo, String cnpj, String interesse) {
        Map<String, Object> m = new HashMap<>();
        m.put("razaoSocial", razao);
        m.put("codigoExterno", codigo);
        m.put("cnpj", cnpj);
        m.put("interesse", interesse);
        m.put("contatoNome", "Fulano de " + razao);
        m.put("telefone", "11 99999-0000");
        m.put("campanha", "Black Friday");
        m.put("origem", "Site");
        return m;
    }

    @Test
    void leadViraOportunidadeComEmpresaEContato() throws Exception {
        Conta a = novaConta("A");
        long orgExistente = id(post("/api/organizacoes", a.token(), Map.of("nome", "Mercado Bom Preço", "documento", "11.222.333/0001-44")));
        long lead = id(post("/api/leads", a.token(), lead("Mercado Bom Preço LTDA", "EXT-1", "11222333000144", "Link dedicado")));

        JsonNode op = corpo(post("/api/leads/" + lead + "/converter", a.token(), Map.of("valor", 2400, "mensalidade", 200, "tipo", "Nova venda")));
        assertThat(op.get("produto").asText()).isEqualTo("Link dedicado");
        assertThat(op.get("titulo").asText()).isEqualTo("Link dedicado - Mercado Bom Preço LTDA");
        assertThat(op.get("organizacao").get("id").asLong()).as("achou a empresa pelo CNPJ").isEqualTo(orgExistente);
        assertThat(op.get("contato").get("nome").asText()).isEqualTo("Fulano de Mercado Bom Preço LTDA");
        assertThat(op.get("mensalidade").decimalValue()).isEqualByComparingTo("200");
        assertThat(op.get("leadId").asLong()).isEqualTo(lead);

        JsonNode l = corpo(get("/api/leads/" + lead, a.token()));
        assertThat(l.get("status").asText()).isEqualTo("CONVERTIDO");
        assertThat(l.get("oportunidadeId").asLong()).isEqualTo(op.get("id").asLong());

        assertThat(status(post("/api/leads/" + lead + "/converter", a.token(), null))).isEqualTo(409);
        assertThat(status(delete("/api/leads/" + lead, a.token()))).isEqualTo(409);

        // Excluir a oportunidade solta o lead (volta a qualificado) em vez de quebrar.
        assertThat(status(delete("/api/oportunidades/" + op.get("id").asLong(), a.token()))).isEqualTo(204);
        assertThat(corpo(get("/api/leads/" + lead, a.token())).get("status").asText()).isEqualTo("QUALIFICADO");
    }

    @Test
    void leadSemEmpresaCadastradaCriaAEmpresa() throws Exception {
        Conta a = novaConta("A");
        long lead = id(post("/api/leads", a.token(), lead("Padaria Nova", null, "99888777000166", null)));
        JsonNode op = corpo(post("/api/leads/" + lead + "/converter", a.token(), null));
        assertThat(op.get("titulo").asText()).isEqualTo("Padaria Nova");
        assertThat(op.get("cnpj").asText()).isEqualTo("99888777000166");
        assertThat(corpo(get("/api/organizacoes?q=padaria", a.token())).get("total").asLong()).isEqualTo(1);
    }

    @Test
    void codigoExternoEhUnicoPorEmpresa() throws Exception {
        Conta a = novaConta("A");
        Conta b = novaConta("B");
        assertThat(status(post("/api/leads", a.token(), lead("X", "CRM-7", null, null)))).isEqualTo(201);
        assertThat(status(post("/api/leads", a.token(), lead("Y", "CRM-7", null, null)))).isEqualTo(409);
        assertThat(status(post("/api/leads", b.token(), lead("Z", "CRM-7", null, null)))).as("outra empresa pode usar o mesmo código").isEqualTo(201);

        assertThat(status(post("/api/oportunidades", a.token(), Map.of("titulo", "1", "codigoExterno", "OP-9")))).isEqualTo(201);
        assertThat(status(post("/api/oportunidades", a.token(), Map.of("titulo", "2", "codigoExterno", "OP-9")))).isEqualTo(409);
        assertThat(status(post("/api/oportunidades", b.token(), Map.of("titulo", "3", "codigoExterno", "OP-9")))).isEqualTo(201);
    }

    @Test
    void outraEmpresaNaoVeNemConverteLead() throws Exception {
        Conta a = novaConta("A");
        Conta b = novaConta("B");
        long lead = id(post("/api/leads", a.token(), lead("Segredo", "S-1", null, "Plano")));
        assertThat(status(get("/api/leads/" + lead, b.token()))).isEqualTo(404);
        assertThat(status(put("/api/leads/" + lead, b.token(), lead("Hack", null, null, null)))).isEqualTo(404);
        assertThat(status(post("/api/leads/" + lead + "/converter", b.token(), null))).isEqualTo(404);
        assertThat(status(delete("/api/leads/" + lead, b.token()))).isEqualTo(404);
        assertThat(corpo(get("/api/leads", b.token())).get("total").asLong()).isZero();
        assertThat(corpo(get("/api/leads/resumo", b.token())).get("total").asLong()).isZero();
        assertThat(corpo(get("/api/leads/opcoes", b.token())).get("interesses")).isEmpty();
        assertThat(corpo(get("/api/leads/" + lead, a.token())).get("razaoSocial").asText()).isEqualTo("Segredo");
    }

    @Test
    void vendedorSoVeOsProprioLeads() throws Exception {
        Conta a = novaConta("A");
        Membro v1 = novoMembro(a.token(), "VENDEDOR");
        Membro v2 = novoMembro(a.token(), "VENDEDOR");
        Map<String, Object> doV2 = lead("Do V2", null, null, null);
        doV2.put("responsavelId", v2.id());
        long leadV2 = id(post("/api/leads", a.token(), doV2));
        id(post("/api/leads", v1.token(), lead("Do V1", null, null, null)));

        assertThat(corpo(get("/api/leads", v1.token())).get("total").asLong()).isEqualTo(1);
        assertThat(corpo(get("/api/leads?responsavelId=" + v2.id(), v1.token())).get("total").asLong()).isEqualTo(1);
        assertThat(status(get("/api/leads/" + leadV2, v1.token()))).isEqualTo(404);
        assertThat(status(post("/api/leads/" + leadV2 + "/converter", v1.token(), null))).isEqualTo(404);
        assertThat(corpo(get("/api/leads", a.token())).get("total").asLong()).isEqualTo(2);
    }

    @Test
    void filtrosEResumoDaTabela() throws Exception {
        Conta a = novaConta("A");
        Map<String, Object> l1 = lead("Alfa", "A1", "12345678000100", "Fibra");
        l1.put("status", "QUALIFICADO");
        post("/api/leads", a.token(), l1);
        post("/api/leads", a.token(), lead("Beta", "B1", null, "Telefonia"));
        Map<String, Object> l3 = lead("Gama", "G1", null, "Fibra");
        l3.put("status", "DESCARTADO");
        post("/api/leads", a.token(), l3);

        assertThat(corpo(get("/api/leads?interesse=fibra", a.token())).get("total").asLong()).isEqualTo(2);
        assertThat(corpo(get("/api/leads?status=QUALIFICADO", a.token())).get("total").asLong()).isEqualTo(1);
        assertThat(corpo(get("/api/leads?q=12.345.678", a.token())).get("total").asLong()).as("busca CNPJ com pontuação").isEqualTo(1);
        assertThat(corpo(get("/api/leads?q=b1", a.token())).get("total").asLong()).as("busca pelo código externo").isEqualTo(1);
        JsonNode r = corpo(get("/api/leads/resumo", a.token()));
        assertThat(r.get("total").asLong()).isEqualTo(3);
        assertThat(r.get("qualificados").asLong()).isEqualTo(1);
        assertThat(r.get("descartados").asLong()).isEqualTo(1);
        assertThat(corpo(get("/api/leads/opcoes", a.token())).get("interesses")).hasSize(2);
        assertThat(status(get("/api/leads?status=INVENTADO", a.token()))).isEqualTo(400);

        long etapa2 = corpo(get("/api/funil/etapas", a.token())).get(1).get("id").asLong();
        long op1 = id(post("/api/oportunidades", a.token(), Map.of("titulo", "Op fibra", "produto", "Fibra", "valor", 1000, "codigoExterno", "OPX-1")));
        post("/api/oportunidades", a.token(), Map.of("titulo", "Op voz", "produto", "Telefonia", "valor", 300, "etapaId", etapa2));
        post("/api/oportunidades/" + op1 + "/ganhar", a.token(), null);

        assertThat(corpo(get("/api/oportunidades?produto=fibra", a.token())).get("total").asLong()).isEqualTo(1);
        assertThat(corpo(get("/api/oportunidades?etapaId=" + etapa2, a.token())).get("total").asLong()).isEqualTo(1);
        assertThat(corpo(get("/api/oportunidades?q=opx", a.token())).get("total").asLong()).isEqualTo(1);
        String hoje = LocalDate.now().toString();
        assertThat(corpo(get("/api/oportunidades?de=" + hoje + "&ate=" + hoje, a.token())).get("total").asLong()).isEqualTo(2);
        assertThat(corpo(get("/api/oportunidades?ate=2020-01-01", a.token())).get("total").asLong()).isZero();
        JsonNode ro = corpo(get("/api/oportunidades/resumo", a.token()));
        assertThat(ro.get("total").asLong()).isEqualTo(2);
        assertThat(ro.get("ganhas").asLong()).isEqualTo(1);
        assertThat(ro.get("valorTotal").decimalValue()).isEqualByComparingTo("1300");
        assertThat(corpo(get("/api/oportunidades/produtos", a.token()))).hasSize(2);
    }
}
