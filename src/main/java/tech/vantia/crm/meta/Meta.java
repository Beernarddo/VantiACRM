package tech.vantia.crm.meta;

import jakarta.persistence.*;
import tech.vantia.crm.tenant.EntidadeDaEmpresa;

import java.math.BigDecimal;

/** Meta de uma pessoa num mês ("2026-12"). */
@Entity
@Table(name = "metas")
public class Meta extends EntidadeDaEmpresa {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "usuario_id", nullable = false) private Long usuarioId;
    @Column(nullable = false, length = 7) private String mes;
    @Column(name = "meta_valor", precision = 15, scale = 2) private BigDecimal metaValor;
    @Column(name = "meta_quantidade") private Integer metaQuantidade;

    protected Meta() { }

    public Meta(Long usuarioId, String mes) {
        this.usuarioId = usuarioId;
        this.mes = mes;
    }

    public Long getId() { return id; }
    public Long getUsuarioId() { return usuarioId; }
    public String getMes() { return mes; }
    public BigDecimal getMetaValor() { return metaValor; }
    public void setMetaValor(BigDecimal metaValor) { this.metaValor = metaValor; }
    public Integer getMetaQuantidade() { return metaQuantidade; }
    public void setMetaQuantidade(Integer metaQuantidade) { this.metaQuantidade = metaQuantidade; }
}
