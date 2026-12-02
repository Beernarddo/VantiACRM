package tech.vantia.crm.integracao;

import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.multipart.MultipartFile;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.*;

/**
 * Importação de planilha CSV (salva do Excel ou exportada de outro CRM). Usa a mesma regra
 * da API de integração. As colunas são reconhecidas pelo nome (com ou sem acento, vários sinônimos).
 */
@RestController
@RequestMapping("/api/importacao")
public class ImportacaoController {

    private static final long TAMANHO_MAXIMO = 5L * 1024 * 1024;

    /** Coluna da planilha (normalizada) -> campo. */
    private static final Map<String, String> COLUNAS_LEAD = mapa(
            "codigoExterno", "codigoexterno codigo cod id idexterno idcrm",
            "razaoSocial", "razaosocial empresa cliente nome nomeempresa nomefantasia",
            "cnpj", "cnpj documento cpfcnpj",
            "contatoNome", "contatonome contato nomecontato pessoa responsavelcliente",
            "telefone", "telefone fone celular whatsapp tel",
            "email", "email",
            "interesse", "interesse produto produtodeinteresse",
            "status", "status situacao",
            "campanha", "campanha",
            "origem", "origem fonte bandeira canal",
            "observacoes", "observacoes observacao obs comentario comentarios",
            "responsavel", "responsavel vendedor assessor emailresponsavel dono");

    private static final Map<String, String> COLUNAS_OPORTUNIDADE = mapa(
            "codigoExterno", "codigoexterno codigo cod id idexterno idcrm",
            "titulo", "titulo oportunidade nomeoportunidade",
            "empresa", "empresa razaosocial cliente nomeempresa",
            "cnpj", "cnpj documento cpfcnpj",
            "contato", "contato contatonome nomecontato",
            "telefone", "telefone fone celular whatsapp",
            "email", "email",
            "produto", "produto servico plano",
            "tipo", "tipo tipooportunidade tipodenegocio",
            "etapa", "etapa fase estagio",
            "status", "status situacao resultado",
            "motivoPerda", "motivoperda motivo motivodaperda",
            "mensalidade", "mensalidade mensal valormensal",
            "instalacao", "instalacao taxadeinstalacao valorinstalacao",
            "valor", "valor valortotal total",
            "previsaoFechamento", "previsaofechamento previsao datafechamento previsaodefechamento",
            "origem", "origem fonte bandeira canal",
            "responsavel", "responsavel vendedor assessor emailresponsavel dono");

    private final RecebimentoService recebimento;

    public ImportacaoController(RecebimentoService recebimento) {
        this.recebimento = recebimento;
    }

    @PostMapping(value = "/leads", consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    public RecebimentoService.Resultado leads(@RequestParam("arquivo") MultipartFile arquivo) throws IOException {
        Planilha p = ler(arquivo, COLUNAS_LEAD);
        List<RecebimentoService.LeadEntrada> itens = p.linhas.stream().map(m -> new RecebimentoService.LeadEntrada(
                m.get("codigoExterno"), m.get("razaoSocial"), m.get("cnpj"), m.get("contatoNome"), m.get("telefone"),
                m.get("email"), m.get("interesse"), m.get("status"), m.get("campanha"), m.get("origem"),
                m.get("observacoes"), m.get("responsavel"))).toList();
        return recebimento.leads(itens, p.ignoradas, 2);
    }

    @PostMapping(value = "/oportunidades", consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    public RecebimentoService.Resultado oportunidades(@RequestParam("arquivo") MultipartFile arquivo) throws IOException {
        Planilha p = ler(arquivo, COLUNAS_OPORTUNIDADE);
        List<RecebimentoService.OportunidadeEntrada> itens = p.linhas.stream().map(m -> new RecebimentoService.OportunidadeEntrada(
                m.get("codigoExterno"), m.get("titulo"), m.get("empresa"), m.get("cnpj"), m.get("contato"), m.get("telefone"),
                m.get("email"), m.get("produto"), m.get("tipo"), m.get("etapa"), m.get("status"), m.get("motivoPerda"),
                m.get("mensalidade"), m.get("instalacao"), m.get("valor"), m.get("previsaoFechamento"), m.get("origem"),
                m.get("responsavel"))).toList();
        return recebimento.oportunidades(itens, p.ignoradas, 2);
    }

    /** Planilha modelo (abre direto no Excel: ponto e vírgula + BOM UTF-8). */
    @GetMapping("/modelo/{tipo}")
    public ResponseEntity<byte[]> modelo(@PathVariable String tipo) {
        String csv = "oportunidades".equals(tipo)
                ? "Código externo;Título;Empresa;CNPJ;Contato;Telefone;E-mail;Produto;Tipo;Etapa;Status;Motivo perda;Mensalidade;Instalação;Valor total;Previsão fechamento;Origem;Responsável\n"
                + "OP-1001;Link 200MB - Padaria Central;Padaria Central LTDA;12.345.678/0001-90;Joana Lima;(11) 99999-0000;joana@padaria.com;Link dedicado;Nova venda;Proposta;Aberta;;1.200,00;500,00;14.900,00;31/12/2026;Site;\n"
                : "Código externo;Razão social;CNPJ;Contato;Telefone;E-mail;Interesse;Status;Campanha;Origem;Observações;Responsável\n"
                + "LD-1001;Padaria Central LTDA;12.345.678/0001-90;Joana Lima;(11) 99999-0000;joana@padaria.com;Link dedicado;Novo;Black Friday;Site;Pediu contato à tarde;\n";
        byte[] corpo = ("﻿" + csv).getBytes(StandardCharsets.UTF_8);
        String nome = "oportunidades".equals(tipo) ? "modelo-oportunidades.csv" : "modelo-leads.csv";
        return ResponseEntity.ok()
                .header(HttpHeaders.CONTENT_DISPOSITION, "attachment; filename=\"" + nome + "\"")
                .contentType(new MediaType("text", "csv", StandardCharsets.UTF_8))
                .body(corpo);
    }

    private record Planilha(List<Map<String, String>> linhas, List<String> ignoradas) { }

    private static Planilha ler(MultipartFile arquivo, Map<String, String> colunas) throws IOException {
        if (arquivo == null || arquivo.isEmpty()) throw Texto.invalido("Escolha um arquivo .csv.");
        if (arquivo.getSize() > TAMANHO_MAXIMO) throw Texto.invalido("Arquivo maior que 5 MB. Divida em partes.");
        String nome = Objects.toString(arquivo.getOriginalFilename(), "").toLowerCase();
        if (nome.endsWith(".xlsx") || nome.endsWith(".xls")) {
            throw Texto.invalido("Salve a planilha como CSV no Excel (Arquivo > Salvar como > CSV) e envie de novo.");
        }
        List<List<String>> bruto = LeitorCsv.ler(arquivo.getBytes());
        if (bruto.size() < 2) throw Texto.invalido("A planilha precisa de uma linha de títulos e pelo menos uma linha de dados.");

        List<String> cabecalho = bruto.get(0);
        String[] campos = new String[cabecalho.size()];
        List<String> ignoradas = new ArrayList<>();
        for (int i = 0; i < cabecalho.size(); i++) {
            String campo = colunas.get(Texto.chave(cabecalho.get(i)));
            if (campo == null) { if (!cabecalho.get(i).isBlank()) ignoradas.add(cabecalho.get(i).trim()); }
            else campos[i] = campo;
        }
        if (Arrays.stream(campos).allMatch(Objects::isNull)) {
            throw Texto.invalido("Nenhuma coluna reconhecida. Baixe a planilha modelo e use os mesmos títulos.");
        }
        List<Map<String, String>> linhas = new ArrayList<>();
        for (List<String> linha : bruto.subList(1, bruto.size())) {
            Map<String, String> m = new HashMap<>();
            for (int i = 0; i < campos.length && i < linha.size(); i++) {
                if (campos[i] != null && !m.containsKey(campos[i])) m.put(campos[i], linha.get(i));
            }
            linhas.add(m);
        }
        return new Planilha(linhas, ignoradas);
    }

    private static Map<String, String> mapa(String... pares) {
        Map<String, String> m = new HashMap<>();
        for (int i = 0; i < pares.length; i += 2) {
            for (String sinonimo : pares[i + 1].split(" ")) m.putIfAbsent(sinonimo, pares[i]);
        }
        return m;
    }
}
