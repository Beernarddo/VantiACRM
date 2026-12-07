package tech.vantia.crm.canal;

import jakarta.persistence.*;
import tech.vantia.crm.contato.Contato;
import tech.vantia.crm.oportunidade.Oportunidade;
import tech.vantia.crm.organizacao.Organizacao;
import tech.vantia.crm.tenant.EntidadeDaEmpresa;
import tech.vantia.crm.usuario.Usuario;

import java.time.LocalDateTime;

/** Mensagem de WhatsApp ou e-mail, enviada pelo Vantia ou recebida pelo webhook. */
@Entity
@Table(name = "mensagens")
public class Mensagem extends EntidadeDaEmpresa {

    public enum Direcao { ENVIADA, RECEBIDA }

    /** SIMULADA = canal sem configuração (desenvolvimento): gravada, mas não saiu. */
    public enum Status { ENVIADA, ENTREGUE, LIDA, RECEBIDA, FALHOU, SIMULADA }

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Enumerated(EnumType.STRING) @Column(nullable = false, length = 12) private Canal.Tipo canal;
    @Enumerated(EnumType.STRING) @Column(nullable = false, length = 10) private Direcao direcao;
    @Enumerated(EnumType.STRING) @Column(nullable = false, length = 12) private Status status;
    @Column(nullable = false, length = 160) private String numero;
    @Column(name = "nome_externo", length = 120) private String nomeExterno;
    @ManyToOne(fetch = FetchType.LAZY) @JoinColumn(name = "contato_id") private Contato contato;
    @ManyToOne(fetch = FetchType.LAZY) @JoinColumn(name = "organizacao_id") private Organizacao organizacao;
    @ManyToOne(fetch = FetchType.LAZY) @JoinColumn(name = "oportunidade_id") private Oportunidade oportunidade;
    @ManyToOne(fetch = FetchType.LAZY) @JoinColumn(name = "usuario_id") private Usuario usuario;
    @Column(length = 200) private String assunto;
    @Column(nullable = false, length = 4000) private String texto;
    @Column(length = 300) private String erro;
    @Column(name = "id_externo", length = 160) private String idExterno;
    @Column(nullable = false) private boolean lida = true;
    @Column(name = "criado_em", nullable = false) private LocalDateTime criadoEm = LocalDateTime.now();

    protected Mensagem() { }

    public Mensagem(Canal.Tipo canal, Direcao direcao, String numero, String texto) {
        this.canal = canal;
        this.direcao = direcao;
        this.numero = numero;
        this.texto = texto;
        this.status = direcao == Direcao.RECEBIDA ? Status.RECEBIDA : Status.ENVIADA;
        this.lida = direcao == Direcao.ENVIADA;
    }

    public Long getId() { return id; }
    public Canal.Tipo getCanal() { return canal; }
    public Direcao getDirecao() { return direcao; }
    public Status getStatus() { return status; }
    public void setStatus(Status s) { this.status = s; }
    public String getNumero() { return numero; }
    public String getNomeExterno() { return nomeExterno; }
    public void setNomeExterno(String v) { this.nomeExterno = v; }
    public Contato getContato() { return contato; }
    public void setContato(Contato c) { this.contato = c; }
    public Organizacao getOrganizacao() { return organizacao; }
    public void setOrganizacao(Organizacao o) { this.organizacao = o; }
    public Oportunidade getOportunidade() { return oportunidade; }
    public void setOportunidade(Oportunidade o) { this.oportunidade = o; }
    public Usuario getUsuario() { return usuario; }
    public void setUsuario(Usuario u) { this.usuario = u; }
    public String getAssunto() { return assunto; }
    public void setAssunto(String a) { this.assunto = a; }
    public String getTexto() { return texto; }
    public String getErro() { return erro; }
    public void setErro(String e) { this.erro = e; }
    public String getIdExterno() { return idExterno; }
    public void setIdExterno(String v) { this.idExterno = v; }
    public boolean isLida() { return lida; }
    public void setLida(boolean l) { this.lida = l; }
    public LocalDateTime getCriadoEm() { return criadoEm; }
}
