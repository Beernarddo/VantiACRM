package tech.vantia.crm.empresa;

import jakarta.persistence.*;

import java.time.LocalDateTime;

/** Cliente da Vantia. Não é filtrada por empresa: o acesso passa sempre pelo id do usuário logado. */
@Entity
@Table(name = "empresas")
public class Empresa {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 160)
    private String nome;

    @Column(length = 20)
    private String documento;

    @Column(nullable = false)
    private boolean ativa = true;

    @Column(name = "criado_em", nullable = false)
    private LocalDateTime criadoEm = LocalDateTime.now();

    /** Desconto máximo (%) na proposta sem aprovação, por papel. Vazio = sem limite. Admin não tem limite. */
    @Column(name = "desconto_max_vendedor", precision = 5, scale = 2)
    private java.math.BigDecimal descontoMaxVendedor;

    @Column(name = "desconto_max_gestor", precision = 5, scale = 2)
    private java.math.BigDecimal descontoMaxGestor;

    /** Modelo de partida (Segmento) e a personalização em JSON (ver Personalizacao). */
    @Column(length = 20)
    private String segmento;

    @Column(length = 4000)
    private String personalizacao;

    public String getSegmento() { return segmento; }
    public void setSegmento(String s) { this.segmento = s; }
    public String getPersonalizacao() { return personalizacao; }
    public void setPersonalizacao(String p) { this.personalizacao = p; }

    public java.math.BigDecimal getDescontoMaxVendedor() { return descontoMaxVendedor; }
    public void setDescontoMaxVendedor(java.math.BigDecimal v) { this.descontoMaxVendedor = v; }
    public java.math.BigDecimal getDescontoMaxGestor() { return descontoMaxGestor; }
    public void setDescontoMaxGestor(java.math.BigDecimal v) { this.descontoMaxGestor = v; }

    /** Plano contratado, módulos extras avulsos e limite próprio de usuários (vazio = do plano). Só a Vantia altera. */
    @Column(name = "plano_id")
    private Long planoId;

    @Column(name = "modulos_extras", length = 500)
    private String modulosExtras;

    @Column(name = "max_usuarios")
    private Integer maxUsuarios;

    public Long getPlanoId() { return planoId; }
    public void setPlanoId(Long v) { this.planoId = v; }
    public String getModulosExtras() { return modulosExtras; }
    public void setModulosExtras(String v) { this.modulosExtras = v; }
    public Integer getMaxUsuarios() { return maxUsuarios; }
    public void setMaxUsuarios(Integer v) { this.maxUsuarios = v; }

    @Column(name = "observacao_vantia", length = 1000)
    private String observacaoVantia;

    /** Motivo mostrado no login quando a Vantia suspende a conta (ativa = false). */
    @Column(name = "bloqueio_motivo", length = 200)
    private String bloqueioMotivo;

    public String getObservacaoVantia() { return observacaoVantia; }
    public void setObservacaoVantia(String v) { this.observacaoVantia = v; }
    public String getBloqueioMotivo() { return bloqueioMotivo; }
    public void setBloqueioMotivo(String v) { this.bloqueioMotivo = v; }

    protected Empresa() { }

    public Empresa(String nome) {
        this.nome = nome;
    }

    public Long getId() { return id; }
    public String getNome() { return nome; }
    public void setNome(String nome) { this.nome = nome; }
    public String getDocumento() { return documento; }
    public void setDocumento(String documento) { this.documento = documento; }
    public boolean isAtiva() { return ativa; }
    public void setAtiva(boolean ativa) { this.ativa = ativa; }
    public LocalDateTime getCriadoEm() { return criadoEm; }
}
