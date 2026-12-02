package tech.vantia.crm;

import com.fasterxml.jackson.databind.JsonNode;
import org.junit.jupiter.api.Test;

import java.time.LocalDate;
import java.util.HashMap;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;

/** O CRM próprio: cadastro do cliente, pós-venda, relacionamento e busca (como no Nexo). */
class ClientesTest extends ApiTeste {

    private Map<String, Object> rel(String tipo, String descricao, LocalDate data) {
        Map<String, Object> m = new HashMap<>();
        m.put("tipo", tipo);
        m.put("descricao", descricao);
        m.put("data", data == null ? null : data.toString());
        return m;
    }

    @Test
    void cadastroEVendaGanhaViraCliente() throws Exception {
        Conta a = novaConta("A");
        long cli = id(post("/api/organizacoes", a.token(), Map.of("nome", "Mercado Sol LTDA", "nomeFantasia", "Mercado Sol",
                "documento", "11.222.333/0001-44", "segmento", "Varejo")));
        assertThat(status(post("/api/organizacoes", a.token(), Map.of("nome", "Outro", "documento", "11222333000144")))).isEqualTo(409);

        JsonNode o = corpo(get("/api/organizacoes/" + cli, a.token())).get("organizacao");
        assertThat(o.get("situacao").asText()).isEqualTo("PROSPECT");

        long op = id(post("/api/oportunidades", a.token(), Map.of("titulo", "Link", "organizacaoId", cli, "valor", 100)));
        post("/api/oportunidades/" + op + "/ganhar", a.token(), null);
        JsonNode depois = corpo(get("/api/organizacoes/" + cli, a.token()));
        assertThat(depois.get("organizacao").get("situacao").asText()).isEqualTo("CLIENTE");
        assertThat(depois.get("organizacao").get("clienteDesde").asText()).isEqualTo(LocalDate.now().toString());
        assertThat(depois.get("alteracoes").get(0).get("campo").asText()).isEqualTo("situacao");
    }

    @Test
    void posVendaGuardaQuemMudouOQue() throws Exception {
        Conta a = novaConta("A");
        Membro dono = novoMembro(a.token(), "VENDEDOR");
        Membro outro = novoMembro(a.token(), "VENDEDOR");
        long cli = id(post("/api/organizacoes", a.token(), Map.of("nome", "Cliente X", "responsavelId", dono.id())));

        Map<String, Object> pv = new HashMap<>(Map.of("farol", "Amarelo", "periodicidade", "Mensal",
                "statusPosVenda", "6-Relacionamento/Rotina", "potencial", 5000, "share", 40, "quantidadePa", 12, "comentario", "Gosta de ligação"));
        assertThat(status(put("/api/organizacoes/" + cli + "/pos-venda", outro.token(), pv))).as("vendedor que não é o responsável").isEqualTo(403);
        assertThat(status(put("/api/organizacoes/" + cli + "/pos-venda", dono.token(), pv))).isEqualTo(200);
        pv.put("farol", "Vermelho");
        put("/api/organizacoes/" + cli + "/pos-venda", a.token(), pv);
        pv.put("farol", "Azul");
        assertThat(status(put("/api/organizacoes/" + cli + "/pos-venda", a.token(), pv))).isEqualTo(400);

        JsonNode f = corpo(get("/api/organizacoes/" + cli, a.token()));
        assertThat(f.get("organizacao").get("farol").asText()).isEqualTo("Vermelho");
        assertThat(f.get("organizacao").get("share").decimalValue()).isEqualByComparingTo("40");
        JsonNode ultima = f.get("alteracoes").get(0);
        assertThat(ultima.get("campo").asText()).isEqualTo("farol");
        assertThat(ultima.get("antes").asText()).isEqualTo("Amarelo");
        assertThat(ultima.get("depois").asText()).isEqualTo("Vermelho");
        assertThat(f.get("alteracoes")).hasSize(8); // 7 campos na 1ª edição + farol na 2ª
        assertThat(corpo(get("/api/organizacoes/" + cli, outro.token())).get("podeEditarPosVenda").asBoolean()).isFalse();
    }

    @Test
    void relacionamentoAtualizaUltimoContato() throws Exception {
        Conta a = novaConta("A");
        Membro v1 = novoMembro(a.token(), "VENDEDOR");
        Membro v2 = novoMembro(a.token(), "VENDEDOR");
        long cli = id(post("/api/organizacoes", a.token(), Map.of("nome", "Cliente R")));
        long outroCli = id(post("/api/organizacoes", a.token(), Map.of("nome", "Outro cliente")));
        long contatoOutro = id(post("/api/contatos", a.token(), Map.of("nome", "Pessoa do outro", "organizacaoId", outroCli)));
        long contato = id(post("/api/contatos", a.token(), Map.of("nome", "Joana", "organizacaoId", cli, "celular", "(11) 98888-7777",
                "papelLegal", true, "papelCobranca", true)));

        LocalDate ha10 = LocalDate.now().minusDays(10);
        Map<String, Object> r1 = rel("Telefone", "Ligou pedindo upgrade", ha10);
        r1.put("motivo", "1-Oferta de Ampliação (Up-selling)");
        r1.put("contatoId", contato);
        assertThat(status(post("/api/organizacoes/" + cli + "/relacionamentos", v1.token(), r1))).isEqualTo(201);
        long r2 = corpo(post("/api/organizacoes/" + cli + "/relacionamentos", v1.token(), rel("WhatsApp", "Mandou a proposta", null))).get("id").asLong();

        JsonNode f = corpo(get("/api/organizacoes/" + cli, a.token()));
        assertThat(f.get("organizacao").get("ultimoContato").asText()).isEqualTo(LocalDate.now().toString());
        assertThat(f.get("relacionamentos")).hasSize(2);
        assertThat(f.get("contatos").get(0).get("papeis").toString()).contains("Legal", "Cobrança");

        // Regras
        assertThat(status(post("/api/organizacoes/" + cli + "/relacionamentos", v1.token(), rel("Fax", "x", null)))).isEqualTo(400);
        assertThat(status(post("/api/organizacoes/" + cli + "/relacionamentos", v1.token(), rel("Telefone", "x", LocalDate.now().plusDays(1))))).isEqualTo(400);
        Map<String, Object> errado = rel("Telefone", "x", null);
        errado.put("contatoId", contatoOutro);
        assertThat(status(post("/api/organizacoes/" + cli + "/relacionamentos", v1.token(), errado))).as("contato de outro cliente").isEqualTo(400);
        assertThat(status(delete("/api/relacionamentos/" + r2, v2.token()))).as("só quem registrou").isEqualTo(403);

        // Apagar o de hoje faz o último contato voltar para 10 dias atrás.
        assertThat(status(delete("/api/relacionamentos/" + r2, v1.token()))).isEqualTo(204);
        assertThat(corpo(get("/api/organizacoes/" + cli, a.token())).get("organizacao").get("ultimoContato").asText()).isEqualTo(ha10.toString());
    }

    @Test
    void filtrosDaCarteiraComoNoPosVenda() throws Exception {
        Conta a = novaConta("A");
        long semanal = id(post("/api/organizacoes", a.token(), Map.of("nome", "Semanal atrasado")));
        long mensal = id(post("/api/organizacoes", a.token(), Map.of("nome", "Mensal em dia")));
        id(post("/api/organizacoes", a.token(), Map.of("nome", "Sem farol nunca contatado")));
        put("/api/organizacoes/" + semanal + "/pos-venda", a.token(), Map.of("farol", "Vermelho", "periodicidade", "Semanal"));
        put("/api/organizacoes/" + mensal + "/pos-venda", a.token(), Map.of("farol", "Verde", "periodicidade", "Mensal"));
        LocalDate ha10 = LocalDate.now().minusDays(10);
        post("/api/organizacoes/" + semanal + "/relacionamentos", a.token(), rel("Telefone", "a", ha10));
        post("/api/organizacoes/" + mensal + "/relacionamentos", a.token(), rel("Telefone", "b", ha10));

        assertThat(nomes(get("/api/organizacoes?farol=Vermelho", a.token()))).containsExactly("Semanal atrasado");
        assertThat(nomes(get("/api/organizacoes?farol=SEM", a.token()))).containsExactly("Sem farol nunca contatado");
        assertThat(nomes(get("/api/organizacoes?foraDaPeriodicidade=true", a.token()))).containsExactly("Semanal atrasado");
        assertThat(nomes(get("/api/organizacoes?semContato30=true", a.token()))).containsExactly("Sem farol nunca contatado");

        JsonNode r = corpo(get("/api/organizacoes/resumo", a.token()));
        assertThat(r.get("total").asLong()).isEqualTo(3);
        assertThat(r.get("porFarol").get("Verde").asLong()).isEqualTo(1);
        assertThat(r.get("porFarol").get("SEM").asLong()).isEqualTo(1);
        assertThat(r.get("foraDaPeriodicidade").asLong()).isEqualTo(1);
        assertThat(r.get("porSituacao").get("PROSPECT").asLong()).isEqualTo(3);
    }

    @Test
    void buscarAchaPorTelefoneCnpjEMostraDonoDoLead() throws Exception {
        Conta a = novaConta("A");
        Membro v1 = novoMembro(a.token(), "VENDEDOR");
        Membro v2 = novoMembro(a.token(), "VENDEDOR");
        long cli = id(post("/api/organizacoes", a.token(), Map.of("nome", "Padaria Central", "documento", "12.345.678/0001-90", "telefone", "(19) 3333-4444")));
        post("/api/contatos", a.token(), Map.of("nome", "Carla", "organizacaoId", cli, "celular", "(11) 98765-4321"));
        post("/api/leads", v2.token(), Map.of("razaoSocial", "Oficina do Zé", "telefone", "(21) 2222-1111", "cnpj", "99.888.777/0001-66"));

        JsonNode porCelular = corpo(get("/api/crm/busca?q=98765-4321", v1.token()));
        assertThat(porCelular.get("contatos").get(0).get("nome").asText()).isEqualTo("Carla");
        JsonNode porFixo = corpo(get("/api/crm/busca?q=1933334444", v1.token()));
        assertThat(porFixo.get("clientes").get(0).get("nome").asText()).isEqualTo("Padaria Central");
        JsonNode porCnpj = corpo(get("/api/crm/busca?q=12345678", v1.token()));
        assertThat(porCnpj.get("clientes")).hasSize(1);

        JsonNode lead = corpo(get("/api/crm/busca?q=2222-1111", v1.token())).get("leads").get(0);
        assertThat(lead.get("razaoSocial").asText()).isEqualTo("Oficina do Zé");
        assertThat(lead.get("responsavel").get("id").asLong()).isEqualTo(v2.id());
        assertThat(lead.get("podeAbrir").asBoolean()).as("lead de outro vendedor: aparece, mas não abre").isFalse();
        assertThat(corpo(get("/api/crm/busca?q=99888777", v2.token())).get("leads").get(0).get("podeAbrir").asBoolean()).isTrue();
    }

    @Test
    void outraEmpresaNaoMexeNoClienteNemAcha() throws Exception {
        Conta a = novaConta("A");
        Conta b = novaConta("B");
        long cli = id(post("/api/organizacoes", a.token(), Map.of("nome", "Cliente secreto", "telefone", "(11) 5555-6666")));
        assertThat(status(put("/api/organizacoes/" + cli + "/pos-venda", b.token(), Map.of("farol", "Roxo")))).isEqualTo(404);
        assertThat(status(post("/api/organizacoes/" + cli + "/relacionamentos", b.token(), rel("Telefone", "x", null)))).isEqualTo(400);
        long r = corpo(post("/api/organizacoes/" + cli + "/relacionamentos", a.token(), rel("Telefone", "contato", null))).get("id").asLong();
        assertThat(status(delete("/api/relacionamentos/" + r, b.token()))).isEqualTo(404);
        JsonNode busca = corpo(get("/api/crm/busca?q=55556666", b.token()));
        assertThat(busca.get("clientes")).isEmpty();
        assertThat(corpo(get("/api/organizacoes/resumo", b.token())).get("total").asLong()).isZero();
    }

    private java.util.List<String> nomes(org.springframework.test.web.servlet.ResultActions r) throws Exception {
        java.util.List<String> out = new java.util.ArrayList<>();
        for (JsonNode n : corpo(r).get("itens")) out.add(n.get("nome").asText());
        return out;
    }
}
