package tech.vantia.crm.relacionamento;

import jakarta.persistence.*;
import tech.vantia.crm.contato.Contato;
import tech.vantia.crm.organizacao.Organizacao;
import tech.vantia.crm.tenant.EntidadeDaEmpresa;
import tech.vantia.crm.usuario.Usuario;

import java.time.LocalDate;
import java.time.LocalDateTime;

/** Um contato feito com o cliente (o "Registrar contato" do Nexo): quando, como, por quê e o quê. */
@Entity
@Table(name = "relacionamentos")
public class Relacionamento extends EntidadeDaEmpresa {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "organizacao_id")
    private Organizacao organizacao;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "contato_id")
    private Contato contato;

    @Column(nullable = false) private LocalDate data;
    @Column(nullable = false, length = 20) private String tipo;
    @Column(length = 80) private String motivo;
    @Column(length = 2000) private String descricao;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "usuario_id")
    private Usuario usuario;

    @Column(name = "criado_em", nullable = false) private LocalDateTime criadoEm = LocalDateTime.now();
    @Column(name = "editado_em") private LocalDateTime editadoEm;

    protected Relacionamento() { }

    public Relacionamento(Organizacao organizacao, Usuario usuario) {
        this.organizacao = organizacao;
        this.usuario = usuario;
    }

    public Long getId() { return id; }
    public Organizacao getOrganizacao() { return organizacao; }
    public Contato getContato() { return contato; }
    public void setContato(Contato contato) { this.contato = contato; }
    public LocalDate getData() { return data; }
    public void setData(LocalDate data) { this.data = data; }
    public String getTipo() { return tipo; }
    public void setTipo(String tipo) { this.tipo = tipo; }
    public String getMotivo() { return motivo; }
    public void setMotivo(String motivo) { this.motivo = motivo; }
    public String getDescricao() { return descricao; }
    public void setDescricao(String descricao) { this.descricao = descricao; }
    public Usuario getUsuario() { return usuario; }
    public LocalDateTime getCriadoEm() { return criadoEm; }
    public LocalDateTime getEditadoEm() { return editadoEm; }
    public void setEditadoEm(LocalDateTime editadoEm) { this.editadoEm = editadoEm; }
}
