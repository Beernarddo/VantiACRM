package tech.vantia.crm.anexo;

import jakarta.persistence.*;
import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.type.SqlTypes;
import tech.vantia.crm.oportunidade.Oportunidade;
import tech.vantia.crm.organizacao.Organizacao;
import tech.vantia.crm.tenant.EntidadeDaEmpresa;
import tech.vantia.crm.usuario.Usuario;

import java.time.LocalDateTime;

/** Arquivo guardado no banco (bytea), ligado a um cliente ou a uma oportunidade. */
@Entity
@Table(name = "anexos")
public class Anexo extends EntidadeDaEmpresa {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY) @JoinColumn(name = "organizacao_id") private Organizacao organizacao;
    @ManyToOne(fetch = FetchType.LAZY) @JoinColumn(name = "oportunidade_id") private Oportunidade oportunidade;
    @Column(nullable = false, length = 200) private String nome;
    @Column(nullable = false, length = 120) private String tipo;
    @Column(nullable = false) private long tamanho;

    @Basic(fetch = FetchType.LAZY)
    @JdbcTypeCode(SqlTypes.VARBINARY)
    @Column(nullable = false, columnDefinition = "bytea")
    private byte[] conteudo;

    @ManyToOne(fetch = FetchType.LAZY, optional = false) @JoinColumn(name = "usuario_id") private Usuario usuario;
    @Column(name = "criado_em", nullable = false) private LocalDateTime criadoEm = LocalDateTime.now();

    protected Anexo() { }

    public Anexo(Organizacao organizacao, Oportunidade oportunidade, String nome, String tipo, byte[] conteudo, Usuario usuario) {
        this.organizacao = organizacao;
        this.oportunidade = oportunidade;
        this.nome = nome;
        this.tipo = tipo;
        this.conteudo = conteudo;
        this.tamanho = conteudo.length;
        this.usuario = usuario;
    }

    public Long getId() { return id; }
    public Organizacao getOrganizacao() { return organizacao; }
    public void setOrganizacao(Organizacao organizacao) { this.organizacao = organizacao; }
    public Oportunidade getOportunidade() { return oportunidade; }
    public String getNome() { return nome; }
    public String getTipo() { return tipo; }
    public long getTamanho() { return tamanho; }
    public byte[] getConteudo() { return conteudo; }
    public Usuario getUsuario() { return usuario; }
    public LocalDateTime getCriadoEm() { return criadoEm; }
}
