package tech.vantia.crm.integracao;

import jakarta.persistence.*;
import tech.vantia.crm.tenant.EntidadeDaEmpresa;
import tech.vantia.crm.usuario.Usuario;

import java.time.LocalDateTime;

@Entity
@Table(name = "chaves_api")
public class ChaveApi extends EntidadeDaEmpresa {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 80) private String nome;
    /** Começo da chave (ex.: vtk_a1b2c3d4), para a pessoa reconhecer qual é. */
    @Column(nullable = false, length = 16) private String prefixo;
    /** SHA-256 da chave inteira. A chave em si não fica guardada. */
    @Column(nullable = false, length = 64) private String hash;

    /** A integração age em nome de quem criou a chave (precisa ser admin ativo). */
    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "criado_por_id")
    private Usuario criadoPor;

    @Column(name = "criado_em", nullable = false) private LocalDateTime criadoEm = LocalDateTime.now();
    @Column(name = "ultimo_uso") private LocalDateTime ultimoUso;
    @Column(nullable = false) private boolean revogada;

    protected ChaveApi() { }

    public ChaveApi(String nome, String prefixo, String hash, Usuario criadoPor) {
        this.nome = nome;
        this.prefixo = prefixo;
        this.hash = hash;
        this.criadoPor = criadoPor;
    }

    public Long getId() { return id; }
    public String getNome() { return nome; }
    public String getPrefixo() { return prefixo; }
    public String getHash() { return hash; }
    public Usuario getCriadoPor() { return criadoPor; }
    public LocalDateTime getCriadoEm() { return criadoEm; }
    public LocalDateTime getUltimoUso() { return ultimoUso; }
    public void setUltimoUso(LocalDateTime ultimoUso) { this.ultimoUso = ultimoUso; }
    public boolean isRevogada() { return revogada; }
    public void setRevogada(boolean revogada) { this.revogada = revogada; }
}
