package tech.vantia.crm.relacionamento;

import jakarta.persistence.*;
import tech.vantia.crm.organizacao.Organizacao;
import tech.vantia.crm.tenant.EntidadeDaEmpresa;
import tech.vantia.crm.usuario.Usuario;

import java.time.LocalDateTime;

/** "Quem mudou o quê" no pós-venda do cliente: campo, antes, depois, quem e quando. Só cresce. */
@Entity
@Table(name = "organizacao_alteracoes")
public class OrganizacaoAlteracao extends EntidadeDaEmpresa {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "organizacao_id")
    private Organizacao organizacao;

    @Column(nullable = false, length = 30) private String campo;
    @Column(length = 3000) private String antes;
    @Column(length = 3000) private String depois;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "usuario_id")
    private Usuario usuario;

    @Column(name = "criado_em", nullable = false) private LocalDateTime criadoEm = LocalDateTime.now();

    protected OrganizacaoAlteracao() { }

    public OrganizacaoAlteracao(Organizacao organizacao, String campo, String antes, String depois, Usuario usuario) {
        this.organizacao = organizacao;
        this.campo = campo;
        this.antes = antes;
        this.depois = depois;
        this.usuario = usuario;
    }

    public Long getId() { return id; }
    public String getCampo() { return campo; }
    public String getAntes() { return antes; }
    public String getDepois() { return depois; }
    public Usuario getUsuario() { return usuario; }
    public LocalDateTime getCriadoEm() { return criadoEm; }
}
