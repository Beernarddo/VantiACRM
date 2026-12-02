package tech.vantia.crm.produto;

import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import tech.vantia.crm.comum.NegocioException;
import tech.vantia.crm.comum.Referencias;
import tech.vantia.crm.empresa.EmpresaService;
import tech.vantia.crm.oportunidade.Oportunidade;
import tech.vantia.crm.oportunidade.OportunidadeService;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.text.NumberFormat;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

/**
 * Itens da proposta de uma oportunidade e os dados da proposta para imprimir/salvar em PDF.
 * Salvar os itens recalcula mensalidade, instalação e valor total (mensalidade x prazo + instalação).
 */
@Service
@Transactional
public class PropostaService {

    public static final int PRAZO_PADRAO = 12;

    public record ItemReq(Long produtoId,
                          @Size(max = 160, message = "Descrição muito longa.") String descricao,
                          @NotNull(message = "Informe a quantidade.") @DecimalMin(value = "0.01", message = "Quantidade inválida.") BigDecimal quantidade,
                          @DecimalMin(value = "0", message = "Preço inválido.") BigDecimal precoMensal,
                          @DecimalMin(value = "0", message = "Preço inválido.") BigDecimal precoInstalacao,
                          @DecimalMin(value = "0", message = "Desconto de 0 a 100%.") @DecimalMax(value = "100", message = "Desconto de 0 a 100%.") BigDecimal descontoPct) { }

    public record ItensReq(@Min(value = 1, message = "Prazo de 1 a 120 meses.") @Max(value = 120, message = "Prazo de 1 a 120 meses.") Integer prazoMeses,
                           @NotNull @Size(max = 50, message = "No máximo 50 itens.") List<@Valid ItemReq> itens) { }

    public record ItemDto(Long id, Long produtoId, String descricao, BigDecimal quantidade, BigDecimal precoMensal,
                          BigDecimal precoInstalacao, BigDecimal descontoPct, BigDecimal totalMensal, BigDecimal totalInstalacao) { }

    public record Itens(Integer prazoMeses, List<ItemDto> itens, BigDecimal mensalidade, BigDecimal instalacao, BigDecimal valorTotal) { }

    public record Parte(String nome, String documento, String endereco, String telefone, String email) { }

    public record Proposta(Long numero, LocalDate emissao, LocalDate validade, String titulo, Parte fornecedor, Parte cliente,
                           String contato, String vendedor, String vendedorEmail, Itens itens, String observacao) { }

    private final ItemOportunidadeRepository repo;
    private final ProdutoRepository produtos;
    private final OportunidadeService oportunidades;
    private final EmpresaService empresas;

    public PropostaService(ItemOportunidadeRepository repo, ProdutoRepository produtos,
                           OportunidadeService oportunidades, EmpresaService empresas) {
        this.repo = repo;
        this.produtos = produtos;
        this.oportunidades = oportunidades;
        this.empresas = empresas;
    }

    @Transactional(readOnly = true)
    public Itens itens(Long oportunidadeId) {
        Oportunidade o = oportunidades.buscar(oportunidadeId);
        return montar(o, repo.daOportunidade(oportunidadeId));
    }

    public Itens salvar(Long oportunidadeId, ItensReq r) {
        Oportunidade o = oportunidades.buscar(oportunidadeId);
        if (o.getStatus() != Oportunidade.Status.ABERTA) {
            throw new NegocioException(HttpStatus.CONFLICT, "Oportunidade fechada: reabra para mudar a proposta.");
        }
        var preenchidosAntes = oportunidades.preenchidos(o);
        repo.deleteAll(repo.daOportunidade(oportunidadeId));
        repo.flush();
        List<ItemOportunidade> novos = new ArrayList<>();
        int ordem = 0;
        for (ItemReq i : r.itens()) {
            Produto p = i.produtoId() == null ? null
                    : produtos.buscar(i.produtoId()).orElseThrow(() -> new NegocioException(HttpStatus.BAD_REQUEST, "Produto não encontrado."));
            String desc = Referencias.texto(i.descricao());
            if (desc == null && p != null) desc = p.getNome();
            if (desc == null) throw new NegocioException(HttpStatus.BAD_REQUEST, "Todo item precisa de produto ou descrição.");
            novos.add(repo.save(new ItemOportunidade(o, p, desc, i.quantidade(),
                    zero(i.precoMensal() != null ? i.precoMensal() : p == null ? null : p.getPrecoMensal()),
                    zero(i.precoInstalacao() != null ? i.precoInstalacao() : p == null ? null : p.getPrecoInstalacao()),
                    zero(i.descontoPct()), ordem++)));
        }
        o.setPrazoMeses(r.prazoMeses() == null ? PRAZO_PADRAO : r.prazoMeses());
        Itens itens = montar(o, novos);
        if (!novos.isEmpty()) {
            o.setMensalidade(itens.mensalidade());
            o.setInstalacao(itens.instalacao());
            inspecao.valor(o, o.getValor(), itens.valorTotal());
            o.setValor(itens.valorTotal());
            if (Referencias.texto(o.getProduto()) == null) o.setProduto(truncar(novos.get(0).getDescricao(), 120));
        }
        oportunidades.registrar(o, "Atualizou a proposta: " + novos.size() + " item(ns), " + reais(itens.mensalidade())
                + "/mês por " + o.getPrazoMeses() + " meses, total " + reais(itens.valorTotal()) + ".");
        BigDecimal maior = r.itens().stream().map(i -> zero(i.descontoPct())).max(BigDecimal::compareTo).orElse(BigDecimal.ZERO);
        conferirDesconto(o, maior);
        repo.flush();
        oportunidades.aposEditar(o, preenchidosAntes);
        return itens;
    }

    @org.springframework.beans.factory.annotation.Autowired
    private tech.vantia.crm.oportunidade.InspecaoService inspecao;

    /**
     * Desconto acima do limite do papel de quem montou a proposta vira pedido de aprovação.
     * Uma aprovação já dada vale enquanto o desconto não passar do aprovado.
     */
    private void conferirDesconto(Oportunidade o, BigDecimal maior) {
        BigDecimal limite = empresas.limiteDesconto(tech.vantia.crm.auth.Acesso.eu().papel());
        boolean precisa = limite != null && maior.compareTo(limite) > 0;
        if (!precisa) {
            if (o.getAprovacao() == Oportunidade.Aprovacao.PENDENTE || o.getAprovacao() == Oportunidade.Aprovacao.RECUSADA) {
                o.setAprovacao(null);
                o.setAprovacaoDesconto(null);
            }
            return;
        }
        if (o.getAprovacao() == Oportunidade.Aprovacao.APROVADA && o.getAprovacaoDesconto() != null
                && maior.compareTo(o.getAprovacaoDesconto()) <= 0) return;
        if (o.getAprovacao() == Oportunidade.Aprovacao.PENDENTE && o.getAprovacaoDesconto() != null
                && maior.compareTo(o.getAprovacaoDesconto()) == 0) return;
        o.setAprovacao(Oportunidade.Aprovacao.PENDENTE);
        o.setAprovacaoDesconto(maior);
        o.setAprovacaoPorId(null);
        o.setAprovacaoEm(null);
        o.setAprovacaoObs(null);
        oportunidades.registrar(o, "Pediu aprovação de desconto de " + pct(maior) + " (limite " + pct(limite) + ").");
    }

    /** Gestão aprova ou recusa. Gestor só aprova até o próprio limite; acima disso, o administrador. */
    public tech.vantia.crm.oportunidade.OportunidadeDto decidir(Long oportunidadeId, boolean aprovar, String observacao) {
        tech.vantia.crm.auth.Acesso.exigirGestao();
        Oportunidade o = oportunidades.buscar(oportunidadeId);
        if (o.getAprovacao() != Oportunidade.Aprovacao.PENDENTE) {
            throw new NegocioException(HttpStatus.CONFLICT, "Não há desconto aguardando aprovação nesta oportunidade.");
        }
        String obs = Referencias.texto(observacao);
        if (obs != null && obs.length() > 300) obs = obs.substring(0, 300);
        if (!aprovar && obs == null) throw new NegocioException(HttpStatus.BAD_REQUEST, "Diga o motivo da recusa.");
        BigDecimal meu = empresas.limiteDesconto(tech.vantia.crm.auth.Acesso.eu().papel());
        if (aprovar && meu != null && o.getAprovacaoDesconto().compareTo(meu) > 0) {
            throw new NegocioException(HttpStatus.FORBIDDEN, "Desconto de " + pct(o.getAprovacaoDesconto())
                    + " passa do seu limite (" + pct(meu) + "). Só o administrador aprova.");
        }
        o.setAprovacao(aprovar ? Oportunidade.Aprovacao.APROVADA : Oportunidade.Aprovacao.RECUSADA);
        o.setAprovacaoPorId(tech.vantia.crm.auth.Acesso.eu().id());
        o.setAprovacaoEm(java.time.LocalDateTime.now());
        o.setAprovacaoObs(obs);
        oportunidades.registrar(o, (aprovar ? "Aprovou" : "Recusou") + " o desconto de " + pct(o.getAprovacaoDesconto())
                + (obs == null ? "." : ": " + obs));
        return tech.vantia.crm.oportunidade.OportunidadeDto.de(o);
    }

    @org.springframework.beans.factory.annotation.Autowired
    private tech.vantia.crm.oportunidade.OportunidadeRepository oportunidadeRepo;

    @Transactional(readOnly = true)
    public List<tech.vantia.crm.oportunidade.OportunidadeDto> pendentes() {
        tech.vantia.crm.auth.Acesso.exigirGestao();
        var resp = tech.vantia.crm.auth.Acesso.Escopo.visivel();
        return oportunidadeRepo.aprovacoesPendentes(resp.todos(), resp.ids()).stream()
                .map(tech.vantia.crm.oportunidade.OportunidadeDto::de).toList();
    }

    private static String pct(BigDecimal v) {
        return v.stripTrailingZeros().toPlainString().replace('.', ',') + "%";
    }

    @Transactional(readOnly = true)
    public Proposta proposta(Long oportunidadeId) {
        Oportunidade o = oportunidades.buscar(oportunidadeId);
        if (o.getAprovacao() == Oportunidade.Aprovacao.PENDENTE) {
            throw new NegocioException(HttpStatus.CONFLICT, "Desconto de " + pct(o.getAprovacaoDesconto())
                    + " aguardando aprovação do gestor. A proposta sai depois de aprovada.");
        }
        if (o.getAprovacao() == Oportunidade.Aprovacao.RECUSADA) {
            throw new NegocioException(HttpStatus.CONFLICT, "Desconto recusado" + (o.getAprovacaoObs() == null ? "" : ": " + o.getAprovacaoObs())
                    + ". Ajuste os itens da proposta.");
        }
        var emp = empresas.minha();
        var org = o.getOrganizacao();
        Parte cliente = org == null ? null : new Parte(org.getNome(), org.getDocumento(),
                juntar(org.getEndereco(), juntar(org.getCidade(), org.getUf(), " - "), ", "), org.getTelefone(), org.getEmail());
        String contato = o.getContato() == null ? null : o.getContato().getNome();
        LocalDate hoje = LocalDate.now();
        return new Proposta(o.getId(), hoje, hoje.plusDays(15), o.getTitulo(),
                new Parte(emp.nome(), emp.documento(), null, null, null), cliente, contato,
                o.getResponsavel().getNome(), o.getResponsavel().getEmail(), montar(o, repo.daOportunidade(oportunidadeId)),
                "Proposta válida por 15 dias. Valores em reais.");
    }

    private Itens montar(Oportunidade o, List<ItemOportunidade> lista) {
        BigDecimal mensal = BigDecimal.ZERO, inst = BigDecimal.ZERO;
        List<ItemDto> dtos = new ArrayList<>();
        for (ItemOportunidade i : lista) {
            BigDecimal fator = BigDecimal.ONE.subtract(i.getDescontoPct().divide(BigDecimal.valueOf(100), 6, RoundingMode.HALF_UP));
            BigDecimal tm = i.getQuantidade().multiply(i.getPrecoMensal()).multiply(fator).setScale(2, RoundingMode.HALF_UP);
            BigDecimal ti = i.getQuantidade().multiply(i.getPrecoInstalacao()).setScale(2, RoundingMode.HALF_UP);
            mensal = mensal.add(tm);
            inst = inst.add(ti);
            dtos.add(new ItemDto(i.getId(), i.getProduto() == null ? null : i.getProduto().getId(), i.getDescricao(),
                    i.getQuantidade(), i.getPrecoMensal(), i.getPrecoInstalacao(), i.getDescontoPct(), tm, ti));
        }
        int prazo = o.getPrazoMeses() == null ? PRAZO_PADRAO : o.getPrazoMeses();
        BigDecimal total = mensal.multiply(BigDecimal.valueOf(prazo)).add(inst);
        return new Itens(prazo, dtos, mensal, inst, total);
    }

    private static BigDecimal zero(BigDecimal v) { return v == null ? BigDecimal.ZERO : v; }

    private static String truncar(String s, int max) { return s.length() > max ? s.substring(0, max) : s; }

    private static String juntar(String a, String b, String sep) {
        if (a == null || a.isBlank()) return b;
        if (b == null || b.isBlank()) return a;
        return a + sep + b;
    }

    private static String reais(BigDecimal v) {
        return NumberFormat.getCurrencyInstance(Locale.of("pt", "BR")).format(v);
    }
}
