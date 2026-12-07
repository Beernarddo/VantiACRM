package tech.vantia.crm.loja;

import jakarta.persistence.*;
import tech.vantia.crm.funil.Etapa;
import tech.vantia.crm.tenant.EntidadeDaEmpresa;
import tech.vantia.crm.usuario.Usuario;

import java.time.LocalDateTime;

/** Loja virtual ligada ao Vantia. Os pedidos chegam pelo webhook /api/publico/lojas/{chave}. */
@Entity
@Table(name = "lojas")
public class Loja extends EntidadeDaEmpresa {

    public enum Plataforma { SHOPIFY, WOOCOMMERCE, NUVEMSHOP }

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Enumerated(EnumType.STRING) @Column(nullable = false, length = 20) private Plataforma plataforma;
    @Column(nullable = false, length = 80) private String nome;
    @Column(nullable = false, length = 60) private String chave;
    @Column(length = 4000) private String config;
    @ManyToOne(fetch = FetchType.LAZY) @JoinColumn(name = "etapa_id") private Etapa etapa;
    @ManyToOne(fetch = FetchType.LAZY) @JoinColumn(name = "responsavel_id") private Usuario responsavel;
    @ManyToOne(fetch = FetchType.LAZY, optional = false) @JoinColumn(name = "criado_por_id") private Usuario criadoPor;
    @Column(name = "ganhar_quando_pago", nullable = false) private boolean ganharQuandoPago = true;
    @Column(nullable = false) private boolean ativo = true;
    @Column(nullable = false) private int pedidos;
    @Column(name = "ultimo_pedido_em") private LocalDateTime ultimoPedidoEm;
    @Column(name = "criado_em", nullable = false) private LocalDateTime criadoEm = LocalDateTime.now();

    protected Loja() { }

    public Loja(Plataforma plataforma, String chave, Usuario criadoPor) {
        this.plataforma = plataforma;
        this.chave = chave;
        this.criadoPor = criadoPor;
    }

    public Long getId() { return id; }
    public Plataforma getPlataforma() { return plataforma; }
    public String getNome() { return nome; }
    public void setNome(String n) { this.nome = n; }
    public String getChave() { return chave; }
    public String getConfig() { return config; }
    public void setConfig(String c) { this.config = c; }
    public Etapa getEtapa() { return etapa; }
    public void setEtapa(Etapa e) { this.etapa = e; }
    public Usuario getResponsavel() { return responsavel; }
    public void setResponsavel(Usuario u) { this.responsavel = u; }
    public Usuario getCriadoPor() { return criadoPor; }
    public void setCriadoPor(Usuario u) { this.criadoPor = u; }
    public boolean isGanharQuandoPago() { return ganharQuandoPago; }
    public void setGanharQuandoPago(boolean v) { this.ganharQuandoPago = v; }
    public boolean isAtivo() { return ativo; }
    public void setAtivo(boolean v) { this.ativo = v; }
    public int getPedidos() { return pedidos; }
    public void contarPedido() { this.pedidos++; this.ultimoPedidoEm = LocalDateTime.now(); }
    public LocalDateTime getUltimoPedidoEm() { return ultimoPedidoEm; }
    public LocalDateTime getCriadoEm() { return criadoEm; }
}
