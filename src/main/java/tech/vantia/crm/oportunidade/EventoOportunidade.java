package tech.vantia.crm.oportunidade;

import jakarta.persistence.*;
import tech.vantia.crm.tenant.EntidadeDaEmpresa;

import java.math.BigDecimal;
import java.time.LocalDateTime;

/** Mudança relevante numa oportunidade, para a inspeção do pipeline ("o que mudou na semana"). */
@Entity
@Table(name = "oportunidade_eventos")
public class EventoOportunidade extends EntidadeDaEmpresa {

    public enum Tipo { CRIADA, AVANCOU, VOLTOU, VALOR_SUBIU, VALOR_CAIU, ESCORREGOU, ANTECIPOU, GANHA, PERDIDA, REABERTA }

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "oportunidade_id", nullable = false) private Long oportunidadeId;
    @Column(name = "responsavel_id") private Long responsavelId;
    @Column(name = "usuario_id") private Long usuarioId;
    @Enumerated(EnumType.STRING) @Column(nullable = false, length = 12) private Tipo tipo;
    @Column(length = 120) private String antes;
    @Column(length = 120) private String depois;
    @Column(name = "valor_antes", precision = 15, scale = 2) private BigDecimal valorAntes;
    @Column(name = "valor_depois", precision = 15, scale = 2) private BigDecimal valorDepois;
    @Column(name = "criado_em", nullable = false) private LocalDateTime criadoEm = LocalDateTime.now();

    protected EventoOportunidade() { }

    public EventoOportunidade(Long oportunidadeId, Long responsavelId, Long usuarioId, Tipo tipo, String antes, String depois,
                              BigDecimal valorAntes, BigDecimal valorDepois) {
        this.oportunidadeId = oportunidadeId;
        this.responsavelId = responsavelId;
        this.usuarioId = usuarioId;
        this.tipo = tipo;
        this.antes = corta(antes);
        this.depois = corta(depois);
        this.valorAntes = valorAntes;
        this.valorDepois = valorDepois;
    }

    private static String corta(String s) { return s == null || s.length() <= 120 ? s : s.substring(0, 120); }

    public Long getId() { return id; }
    public Long getOportunidadeId() { return oportunidadeId; }
    public Long getResponsavelId() { return responsavelId; }
    public Long getUsuarioId() { return usuarioId; }
    public Tipo getTipo() { return tipo; }
    public String getAntes() { return antes; }
    public String getDepois() { return depois; }
    public BigDecimal getValorAntes() { return valorAntes; }
    public BigDecimal getValorDepois() { return valorDepois; }
    public LocalDateTime getCriadoEm() { return criadoEm; }
}
