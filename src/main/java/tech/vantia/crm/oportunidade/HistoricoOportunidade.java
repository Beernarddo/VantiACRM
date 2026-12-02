package tech.vantia.crm.oportunidade;

import jakarta.persistence.*;
import tech.vantia.crm.tenant.EntidadeDaEmpresa;
import tech.vantia.crm.usuario.Usuario;

import java.time.LocalDateTime;

@Entity
@Table(name = "oportunidade_historico")
public class HistoricoOportunidade extends EntidadeDaEmpresa {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "oportunidade_id")
    private Oportunidade oportunidade;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "usuario_id")
    private Usuario usuario;

    @Column(nullable = false, length = 400) private String texto;
    @Column(name = "criado_em", nullable = false) private LocalDateTime criadoEm = LocalDateTime.now();

    protected HistoricoOportunidade() { }

    public HistoricoOportunidade(Oportunidade oportunidade, Usuario usuario, String texto) {
        this.oportunidade = oportunidade;
        this.usuario = usuario;
        this.texto = texto.length() > 400 ? texto.substring(0, 400) : texto;
    }

    public Long getId() { return id; }
    public Oportunidade getOportunidade() { return oportunidade; }
    public Usuario getUsuario() { return usuario; }
    public String getTexto() { return texto; }
    public LocalDateTime getCriadoEm() { return criadoEm; }
}
