package tech.vantia.crm.previsao;

import jakarta.persistence.*;
import tech.vantia.crm.tenant.EntidadeDaEmpresa;

import java.math.BigDecimal;
import java.time.LocalDateTime;

/** O número que o gestor acredita para um vendedor num mês (substitui o calculado). */
@Entity
@Table(name = "previsao_ajustes")
public class AjustePrevisao extends EntidadeDaEmpresa {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 7) private String mes;
    @Column(name = "usuario_id", nullable = false) private Long usuarioId;
    @Column(nullable = false, precision = 15, scale = 2) private BigDecimal valor;
    @Column(length = 300) private String observacao;
    @Column(name = "ajustado_por_id", nullable = false) private Long ajustadoPorId;
    @Column(name = "atualizado_em", nullable = false) private LocalDateTime atualizadoEm = LocalDateTime.now();

    protected AjustePrevisao() { }

    public AjustePrevisao(String mes, Long usuarioId) {
        this.mes = mes;
        this.usuarioId = usuarioId;
    }

    public Long getId() { return id; }
    public String getMes() { return mes; }
    public Long getUsuarioId() { return usuarioId; }
    public BigDecimal getValor() { return valor; }
    public String getObservacao() { return observacao; }
    public Long getAjustadoPorId() { return ajustadoPorId; }
    public LocalDateTime getAtualizadoEm() { return atualizadoEm; }

    public void ajustar(BigDecimal valor, String observacao, Long por) {
        this.valor = valor;
        this.observacao = observacao;
        this.ajustadoPorId = por;
        this.atualizadoEm = LocalDateTime.now();
    }
}
