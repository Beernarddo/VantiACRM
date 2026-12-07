package tech.vantia.crm;

import com.fasterxml.jackson.databind.JsonNode;
import org.junit.jupiter.api.Test;

import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;

class VendasTest extends ApiTeste {

    @Test
    void contaNovaJaTemFunilPadrao() throws Exception {
        Conta a = novaConta("A");
        JsonNode etapas = corpo(get("/api/funil/etapas", a.token()));
        assertThat(etapas).hasSize(4);
        assertThat(etapas.get(0).get("nome").asText()).isEqualTo("Prospecção");
    }

    @Test
    void fluxoDeVendaCompleto() throws Exception {
        Conta a = novaConta("A");
        long org = id(post("/api/organizacoes", a.token(), Map.of("nome", "Padaria Central", "documento", "12.345.678/0001-90", "uf", "sp")));
        long contato = id(post("/api/contatos", a.token(), Map.of("nome", "Joana", "telefone", "11 99999-0000", "organizacaoId", org)));
        long op = id(post("/api/oportunidades", a.token(), Map.of("titulo", "Plano anual", "valor", 1500, "contatoId", contato)));

        JsonNode detalhe = corpo(get("/api/oportunidades/" + op, a.token()));
        assertThat(detalhe.get("oportunidade").get("organizacao").get("id").asLong())
                .as("sem organização escolhida, herda a do contato").isEqualTo(org);
        assertThat(detalhe.get("oportunidade").get("etapa").get("nome").asText()).isEqualTo("Prospecção");

        long etapa3 = detalhe.get("etapas").get(2).get("id").asLong();
        assertThat(status(post("/api/oportunidades/" + op + "/etapa", a.token(), Map.of("etapaId", etapa3)))).isEqualTo(200);
        post("/api/atividades", a.token(), Map.of("tipo", "LIGACAO", "resultadoLigacao", "ATENDEU", "oportunidadeId", op, "descricao", "Pediu proposta"));
        assertThat(status(post("/api/oportunidades/" + op + "/ganhar", a.token(), null))).isEqualTo(200);

        detalhe = corpo(get("/api/oportunidades/" + op, a.token()));
        assertThat(detalhe.get("oportunidade").get("status").asText()).isEqualTo("GANHA");
        assertThat(detalhe.get("historico")).hasSize(3); // criou, moveu, ganhou
        JsonNode ligacao = detalhe.get("atividades").get(0);
        assertThat(ligacao.get("concluida").asBoolean()).as("ligação registrada nasce concluída").isTrue();
        assertThat(ligacao.get("titulo").asText()).isEqualTo("Ligação (atendeu)");
        assertThat(ligacao.get("organizacao").get("id").asLong()).isEqualTo(org);

        JsonNode painel = corpo(get("/api/painel", a.token()));
        assertThat(painel.get("ganhasMes").asLong()).isEqualTo(1);
        assertThat(painel.get("valorGanhoMes").decimalValue()).isEqualByComparingTo("1500");
        assertThat(painel.get("conversaoMes").asInt()).isEqualTo(100);

        JsonNode orgDetalhe = corpo(get("/api/organizacoes/" + org, a.token()));
        assertThat(orgDetalhe.get("organizacao").get("documento").asText()).isEqualTo("12345678000190");
        assertThat(orgDetalhe.get("organizacao").get("uf").asText()).isEqualTo("SP");
        assertThat(orgDetalhe.get("contatos")).hasSize(1);
        assertThat(orgDetalhe.get("oportunidades")).hasSize(1);
    }

    @Test
    void outraEmpresaNaoVeNemUsaNadaDeVendas() throws Exception {
        Conta a = novaConta("A");
        Conta b = novaConta("B");
        long orgA = id(post("/api/organizacoes", a.token(), Map.of("nome", "Cliente secreto A")));
        long contatoA = id(post("/api/contatos", a.token(), Map.of("nome", "Pessoa A", "organizacaoId", orgA)));
        long opA = id(post("/api/oportunidades", a.token(), Map.of("titulo", "Negócio A", "valor", 999)));
        long ativA = id(post("/api/atividades", a.token(), Map.of("tipo", "TAREFA", "titulo", "Tarefa A", "oportunidadeId", opA)));
        long etapaA = corpo(get("/api/funil/etapas", a.token())).get(1).get("id").asLong();

        // Ler pelo id
        assertThat(status(get("/api/organizacoes/" + orgA, b.token()))).isEqualTo(404);
        assertThat(status(get("/api/contatos/" + contatoA, b.token()))).isEqualTo(404);
        assertThat(status(get("/api/oportunidades/" + opA, b.token()))).isEqualTo(404);

        // Alterar, mover, fechar, excluir
        assertThat(status(put("/api/organizacoes/" + orgA, b.token(), Map.of("nome", "Hack")))).isEqualTo(404);
        assertThat(status(put("/api/contatos/" + contatoA, b.token(), Map.of("nome", "Hack")))).isEqualTo(404);
        assertThat(status(put("/api/oportunidades/" + opA, b.token(), Map.of("titulo", "Hack")))).isEqualTo(404);
        assertThat(status(post("/api/oportunidades/" + opA + "/ganhar", b.token(), null))).isEqualTo(404);
        assertThat(status(post("/api/atividades/" + ativA + "/concluir", b.token(), null))).isEqualTo(404);
        assertThat(status(delete("/api/oportunidades/" + opA, b.token()))).isEqualTo(404);
        assertThat(status(delete("/api/atividades/" + ativA, b.token()))).isEqualTo(404);

        // Usar registros de A como vínculo em registros de B
        assertThat(status(post("/api/oportunidades", b.token(), Map.of("titulo", "X", "organizacaoId", orgA)))).isEqualTo(400);
        assertThat(status(post("/api/oportunidades", b.token(), Map.of("titulo", "X", "contatoId", contatoA)))).isEqualTo(400);
        assertThat(status(post("/api/oportunidades", b.token(), Map.of("titulo", "X", "etapaId", etapaA)))).isEqualTo(400);
        assertThat(status(post("/api/contatos", b.token(), Map.of("nome", "X", "organizacaoId", orgA)))).isEqualTo(400);
        assertThat(status(post("/api/atividades", b.token(), Map.of("tipo", "NOTA", "oportunidadeId", opA)))).isEqualTo(404);
        long opB = id(post("/api/oportunidades", b.token(), Map.of("titulo", "Negócio B")));
        assertThat(status(post("/api/oportunidades/" + opB + "/etapa", b.token(), Map.of("etapaId", etapaA)))).isEqualTo(400);

        // Listas e números
        assertThat(corpo(get("/api/organizacoes", b.token())).get("total").asLong()).isZero();
        assertThat(corpo(get("/api/contatos", b.token())).get("total").asLong()).isZero();
        assertThat(corpo(get("/api/oportunidades?status=TODAS", b.token())).get("total").asLong()).isEqualTo(1);
        assertThat(corpo(get("/api/atividades?filtro=sem-prazo", b.token())).get("total").asLong()).isZero();
        assertThat(corpo(get("/api/painel", b.token())).get("valorAberto").decimalValue()).isEqualByComparingTo("0");
        JsonNode quadroB = corpo(get("/api/oportunidades/quadro", b.token()));
        int cards = 0;
        for (JsonNode col : quadroB) cards += col.get("oportunidades").size();
        assertThat(cards).isEqualTo(1);

        // Nada de B alterou A
        assertThat(corpo(get("/api/organizacoes/" + orgA, a.token())).get("organizacao").get("nome").asText()).isEqualTo("Cliente secreto A");
    }

    @Test
    void vendedorSoVeAPropriaCarteira() throws Exception {
        Conta a = novaConta("A");
        Membro v1 = novoMembro(a.token(), "VENDEDOR");
        Membro v2 = novoMembro(a.token(), "VENDEDOR");
        long opV1 = id(post("/api/oportunidades", a.token(), Map.of("titulo", "Do V1", "responsavelId", v1.id())));
        long opV2 = id(post("/api/oportunidades", a.token(), Map.of("titulo", "Do V2", "responsavelId", v2.id())));
        long tarefaV2 = id(post("/api/atividades", a.token(), Map.of("tipo", "TAREFA", "titulo", "Ligar", "responsavelId", v2.id())));

        JsonNode lista = corpo(get("/api/oportunidades", v1.token()));
        assertThat(lista.get("total").asLong()).isEqualTo(1);
        assertThat(lista.get("itens").get(0).get("id").asLong()).isEqualTo(opV1);
        assertThat(status(get("/api/oportunidades/" + opV2, v1.token()))).isEqualTo(404);
        assertThat(status(post("/api/oportunidades/" + opV2 + "/ganhar", v1.token(), null))).isEqualTo(404);
        assertThat(status(post("/api/atividades/" + tarefaV2 + "/concluir", v1.token(), null))).isEqualTo(404);
        assertThat(status(post("/api/atividades", v1.token(), Map.of("tipo", "NOTA", "oportunidadeId", opV2)))).isEqualTo(404);
        // Pedir para ver a carteira de outro pelo filtro não adianta.
        assertThat(corpo(get("/api/oportunidades?responsavelId=" + v2.id(), v1.token())).get("total").asLong()).isEqualTo(1);

        // Vendedor que tenta criar no nome de outro fica como responsável.
        JsonNode criada = corpo(post("/api/oportunidades", v1.token(), Map.of("titulo", "Minha", "responsavelId", v2.id())));
        assertThat(criada.get("responsavel").get("id").asLong()).isEqualTo(v1.id());

        // Gestor e admin veem tudo; vendedor não exclui base comum nem vê relatório.
        assertThat(corpo(get("/api/oportunidades", a.token())).get("total").asLong()).isEqualTo(3);
        long org = id(post("/api/organizacoes", v1.token(), Map.of("nome", "Base comum")));
        assertThat(corpo(get("/api/organizacoes", v2.token())).get("total").asLong()).as("organizações são da empresa toda").isEqualTo(1);
        assertThat(status(delete("/api/organizacoes/" + org, v1.token()))).isEqualTo(403);
        assertThat(status(get("/api/relatorios/vendas?de=2026-01-01&ate=2026-12-31", v1.token()))).isEqualTo(403);
        assertThat(status(get("/api/usuarios/resumo", v1.token()))).isEqualTo(200);
    }

    @Test
    void configuracaoDoFunil() throws Exception {
        Conta a = novaConta("A");
        Membro gestor = novoMembro(a.token(), "GESTOR");
        JsonNode etapas = corpo(get("/api/funil/etapas", a.token()));
        long prospeccao = etapas.get(0).get("id").asLong();
        long qualificacao = etapas.get(1).get("id").asLong();
        id(post("/api/oportunidades", a.token(), Map.of("titulo", "Na prospecção", "etapaId", prospeccao)));

        // Só admin configura
        assertThat(status(put("/api/funil/etapas", gestor.token(), List.of(Map.of("nome", "X", "probabilidade", 10))))).isEqualTo(403);

        // Remover etapa com oportunidade: bloqueado
        assertThat(status(put("/api/funil/etapas", a.token(), List.of(Map.of("id", qualificacao, "nome", "Qualificação", "probabilidade", 20))))).isEqualTo(409);
        assertThat(status(put("/api/funil/etapas", a.token(), List.of()))).isEqualTo(400);

        // Reordenar, renomear, criar e remover etapa vazia
        List<Map<String, Object>> nova = new ArrayList<>();
        nova.add(Map.of("id", qualificacao, "nome", "Diagnóstico", "probabilidade", 30));
        nova.add(Map.of("id", prospeccao, "nome", "Primeiro contato", "probabilidade", 10));
        Map<String, Object> demo = new HashMap<>();
        demo.put("id", null); demo.put("nome", "Demonstração"); demo.put("probabilidade", 60);
        nova.add(demo);
        JsonNode salvo = corpo(put("/api/funil/etapas", a.token(), nova));
        assertThat(salvo).hasSize(3);
        assertThat(salvo.get(0).get("nome").asText()).isEqualTo("Diagnóstico");
        assertThat(salvo.get(1).get("id").asLong()).isEqualTo(prospeccao);
        assertThat(salvo.get(2).get("nome").asText()).isEqualTo("Demonstração");
    }

    @Test
    void regrasDeFechamento() throws Exception {
        Conta a = novaConta("A");
        long op = id(post("/api/oportunidades", a.token(), Map.of("titulo", "X", "valor", 100)));
        assertThat(status(post("/api/oportunidades/" + op + "/perder", a.token(), Map.of("motivo", " ")))).isEqualTo(400);
        assertThat(status(post("/api/oportunidades/" + op + "/perder", a.token(), Map.of("motivo", "Preço")))).isEqualTo(200);
        long etapa = corpo(get("/api/funil/etapas", a.token())).get(1).get("id").asLong();
        assertThat(status(post("/api/oportunidades/" + op + "/etapa", a.token(), Map.of("etapaId", etapa)))).isEqualTo(409);
        assertThat(status(post("/api/oportunidades/" + op + "/ganhar", a.token(), null))).isEqualTo(409);
        assertThat(status(post("/api/oportunidades/" + op + "/reabrir", a.token(), null))).isEqualTo(200);
        assertThat(corpo(get("/api/oportunidades/" + op, a.token())).get("oportunidade").get("status").asText()).isEqualTo("ABERTA");
        assertThat(status(post("/api/oportunidades", a.token(), Map.of("titulo", "Neg", "valor", -5)))).isEqualTo(400);
    }

    @Test
    void filtrosDeAtividades() throws Exception {
        Conta a = novaConta("A");
        String ontem = LocalDateTime.now().minusDays(1).withNano(0).toString();
        String hojeMaisTarde = LocalDateTime.now().plusMinutes(5).withNano(0).toString();
        boolean aindaEhHoje = LocalDateTime.now().plusMinutes(5).toLocalDate().equals(LocalDate.now());
        String semana = LocalDateTime.now().plusDays(7).withNano(0).toString();

        long atrasada = id(post("/api/atividades", a.token(), Map.of("tipo", "TAREFA", "titulo", "Atrasada", "prazo", ontem)));
        post("/api/atividades", a.token(), Map.of("tipo", "REUNIAO", "titulo", "Hoje", "prazo", hojeMaisTarde));
        post("/api/atividades", a.token(), Map.of("tipo", "EMAIL", "titulo", "Semana que vem", "prazo", semana));
        post("/api/atividades", a.token(), Map.of("tipo", "NOTA", "descricao", "Cliente gosta de café"));

        assertThat(titulos(get("/api/atividades?filtro=atrasadas", a.token()))).containsExactly("Atrasada");
        if (aindaEhHoje) assertThat(titulos(get("/api/atividades?filtro=hoje", a.token()))).containsExactly("Hoje");
        assertThat(titulos(get("/api/atividades?filtro=proximas", a.token()))).containsExactly("Semana que vem");
        assertThat(titulos(get("/api/atividades?filtro=concluidas", a.token()))).containsExactly("Nota");
        assertThat(corpo(get("/api/painel", a.token())).get("atividadesAtrasadas").asLong()).isEqualTo(1);

        post("/api/atividades/" + atrasada + "/concluir", a.token(), null);
        assertThat(titulos(get("/api/atividades?filtro=atrasadas", a.token()))).isEmpty();
        assertThat(titulos(get("/api/atividades?filtro=concluidas", a.token()))).contains("Atrasada");
    }

    @Test
    void buscasIncluemRegistrosSemVinculo() throws Exception {
        Conta a = novaConta("A");
        post("/api/contatos", a.token(), Map.of("nome", "Sem empresa"));
        post("/api/oportunidades", a.token(), Map.of("titulo", "Sem organização"));
        assertThat(corpo(get("/api/contatos?q=sem", a.token())).get("total").asLong()).isEqualTo(1);
        assertThat(corpo(get("/api/oportunidades?q=sem", a.token())).get("total").asLong()).isEqualTo(1);
        assertThat(corpo(get("/api/contatos", a.token())).get("itens")).hasSize(1);
    }

    @Test
    void naoExcluiOrganizacaoComVinculos() throws Exception {
        Conta a = novaConta("A");
        long org = id(post("/api/organizacoes", a.token(), Map.of("nome", "Com contato")));
        post("/api/contatos", a.token(), Map.of("nome", "Fulano", "organizacaoId", org));
        assertThat(status(delete("/api/organizacoes/" + org, a.token()))).isEqualTo(409);
        long vazia = id(post("/api/organizacoes", a.token(), Map.of("nome", "Vazia")));
        assertThat(status(delete("/api/organizacoes/" + vazia, a.token()))).isEqualTo(204);
    }

    @Test
    void relatorioPorVendedor() throws Exception {
        Conta a = novaConta("A");
        Membro v = novoMembro(a.token(), "VENDEDOR");
        long op1 = id(post("/api/oportunidades", v.token(), Map.of("titulo", "1", "valor", 1000)));
        long op2 = id(post("/api/oportunidades", v.token(), Map.of("titulo", "2", "valor", 3000)));
        long op3 = id(post("/api/oportunidades", v.token(), Map.of("titulo", "3", "valor", 500)));
        post("/api/oportunidades/" + op1 + "/ganhar", v.token(), null);
        post("/api/oportunidades/" + op2 + "/ganhar", v.token(), null);
        post("/api/oportunidades/" + op3 + "/perder", v.token(), Map.of("motivo", "Preço"));

        String hoje = LocalDate.now().toString();
        JsonNode r = corpo(get("/api/relatorios/vendas?de=" + hoje + "&ate=" + hoje, a.token()));
        JsonNode linha = null;
        for (JsonNode l : r.get("vendedores")) if (l.get("vendedor").get("id").asLong() == v.id()) linha = l;
        assertThat(linha).isNotNull();
        assertThat(linha.get("criadas").asLong()).isEqualTo(3);
        assertThat(linha.get("ganhas").asLong()).isEqualTo(2);
        assertThat(linha.get("valorGanho").decimalValue()).isEqualByComparingTo("4000");
        assertThat(linha.get("conversao").asInt()).isEqualTo(67);
        assertThat(linha.get("ticketMedio").decimalValue()).isEqualByComparingTo("2000");
        assertThat(r.get("motivosPerda").get(0).get("motivo").asText()).isEqualTo("Preço");
        // Quebras e evolução: um dia só = um ponto, com tudo do período
        assertThat(r.get("agrupamento").asText()).isEqualTo("DIA");
        assertThat(r.get("evolucao")).hasSize(1);
        assertThat(r.get("evolucao").get(0).get("criadas").asLong()).isEqualTo(r.get("total").get("criadas").asLong());
        assertThat(r.get("evolucao").get(0).get("ganhas").asLong()).isEqualTo(2);
        assertThat(r.get("evolucao").get(0).get("valorGanho").decimalValue()).isEqualByComparingTo("4000");
        for (String quebra : List.of("porOrigem", "porProduto", "porTipo")) {
            long ganhas = 0;
            for (JsonNode l : r.get(quebra)) ganhas += l.get("ganhas").asLong();
            assertThat(ganhas).as(quebra).isEqualTo(2);
        }
        JsonNode ano = corpo(get("/api/relatorios/vendas?de=" + LocalDate.now().minusMonths(11).withDayOfMonth(1) + "&ate=" + hoje, a.token()));
        assertThat(ano.get("agrupamento").asText()).isEqualTo("MES");
        assertThat(ano.get("evolucao")).hasSize(12);
        assertThat(status(get("/api/relatorios/vendas?de=" + hoje + "&ate=2020-01-01", a.token()))).isEqualTo(400);
    }

    @Test
    void visaoGeralRespeitaEmpresaECarteira() throws Exception {
        Conta a = novaConta("A");
        Conta b = novaConta("B");
        Membro v = novoMembro(a.token(), "VENDEDOR");
        long op1 = id(post("/api/oportunidades", v.token(), Map.of("titulo", "V1", "valor", 1000)));
        id(post("/api/oportunidades", v.token(), Map.of("titulo", "V2", "valor", 500)));
        id(post("/api/oportunidades", a.token(), Map.of("titulo", "Do admin", "valor", 9000)));
        post("/api/oportunidades/" + op1 + "/ganhar", v.token(), null);
        post("/api/atividades", v.token(), Map.of("tipo", "LIGACAO", "resultadoLigacao", "ATENDEU"));
        post("/api/atividades", v.token(), Map.of("tipo", "LIGACAO", "resultadoLigacao", "NAO_ATENDEU"));
        post("/api/atividades", a.token(), Map.of("tipo", "TAREFA", "titulo", "Atrasada", "prazo", LocalDateTime.now().minusDays(2).withNano(0).toString()));
        id(post("/api/oportunidades", b.token(), Map.of("titulo", "Outra empresa", "valor", 77777)));

        JsonNode tudoAdmin = corpo(get("/api/visao-geral", a.token()));
        assertThat(tudoAdmin.get("oportunidades").get("abertas").asLong()).isEqualTo(2);
        assertThat(tudoAdmin.get("oportunidades").get("valorAberto").decimalValue()).isEqualByComparingTo("9500");
        assertThat(tudoAdmin.get("oportunidades").get("ganhas").asLong()).isEqualTo(1);
        assertThat(tudoAdmin.get("atividades").get("ligacoes").asLong()).isEqualTo(2);
        assertThat(tudoAdmin.get("atividades").get("ligacoesAtendidas").asLong()).isEqualTo(1);
        assertThat(tudoAdmin.get("atividades").get("atrasadas").asLong()).isEqualTo(1);
        assertThat(tudoAdmin.get("oportunidades").get("abertasPorResponsavel")).hasSize(2);

        JsonNode doVendedor = corpo(get("/api/visao-geral?responsavelId=0", v.token()));
        assertThat(doVendedor.get("oportunidades").get("valorAberto").decimalValue()).isEqualByComparingTo("500");
        assertThat(doVendedor.get("atividades").get("atrasadas").asLong()).isZero();
        assertThat(doVendedor.get("oportunidades").get("abertasPorResponsavel")).hasSize(1);

        JsonNode filtradoAdmin = corpo(get("/api/visao-geral?responsavelId=" + v.id(), a.token()));
        assertThat(filtradoAdmin.get("oportunidades").get("abertas").asLong()).isEqualTo(1);

        String ontem = LocalDate.now().minusDays(1).toString();
        JsonNode ontemAdmin = corpo(get("/api/visao-geral?de=" + ontem + "&ate=" + ontem, a.token()));
        assertThat(ontemAdmin.get("oportunidades").get("ganhas").asLong()).isZero();
        assertThat(ontemAdmin.get("atividades").get("concluidas").asLong()).isZero();
        assertThat(status(get("/api/visao-geral?de=2026-02-01&ate=2026-01-01", a.token()))).isEqualTo(400);
    }

    @Test
    void calendarioDaAgenda() throws Exception {
        Conta a = novaConta("A");
        Conta b = novaConta("B");
        Membro v = novoMembro(a.token(), "VENDEDOR");
        String dia10 = LocalDate.now().withDayOfMonth(10).atTime(14, 0).toString() + ":00";
        post("/api/atividades", a.token(), Map.of("tipo", "REUNIAO", "titulo", "Reunião do admin", "prazo", dia10));
        post("/api/atividades", v.token(), Map.of("tipo", "TAREFA", "titulo", "Tarefa do vendedor", "prazo", dia10));
        post("/api/atividades", a.token(), Map.of("tipo", "NOTA", "descricao", "Nota de hoje"));
        post("/api/atividades", b.token(), Map.of("tipo", "TAREFA", "titulo", "De outra empresa", "prazo", dia10));
        LocalDate ini = LocalDate.now().withDayOfMonth(1);
        String url = "/api/atividades/calendario?de=" + ini + "&ate=" + ini.plusMonths(1).minusDays(1);

        assertThat(titulos(get(url, a.token(), true))).containsExactlyInAnyOrder("Reunião do admin", "Tarefa do vendedor", "Nota");
        assertThat(titulos(get(url, v.token(), true))).containsExactly("Tarefa do vendedor");
        assertThat(status(get("/api/atividades/calendario?de=2026-01-01&ate=2026-06-01", a.token()))).isEqualTo(400);
    }

    private ResultadoLista get(String url, String token, boolean lista) throws Exception {
        return new ResultadoLista(corpo(get(url, token)));
    }

    private record ResultadoLista(JsonNode itens) { }

    private List<String> titulos(ResultadoLista r) {
        List<String> out = new ArrayList<>();
        for (JsonNode n : r.itens()) out.add(n.get("titulo").asText());
        return out;
    }

    private List<String> titulos(org.springframework.test.web.servlet.ResultActions r) throws Exception {
        List<String> out = new ArrayList<>();
        for (JsonNode n : corpo(r).get("itens")) out.add(n.get("titulo").asText());
        return out;
    }
}
