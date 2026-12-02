package tech.vantia.crm.atividade;

import jakarta.persistence.*;
import tech.vantia.crm.contato.Contato;
import tech.vantia.crm.oportunidade.Oportunidade;
import tech.vantia.crm.organizacao.Organizacao;
import tech.vantia.crm.tenant.EntidadeDaEmpresa;
import tech.vantia.crm.usuario.Usuario;

import java.time.LocalDateTime;

/**
 * Tarefa, reunião, ligação, e-mail, WhatsApp ou nota. Com prazo e não concluída = pendente.
 * Nota e ligação registrada já nascem concluídas (são registro do que aconteceu).
 */
@Entity
@Table(name = "atividades")
public class Atividade extends EntidadeDaEmpresa {

    public enum Tipo { TAREFA, REUNIAO, LIGACAO, EMAIL, WHATSAPP, NOTA }

    public enum ResultadoLigacao { ATENDEU, NAO_ATENDEU, CAIXA_POSTAL, NUMERO_ERRADO, RETORNAR }

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 12)
    private Tipo tipo;

    @Column(nullable = false, length = 160) private String titulo;
    @Column(length = 4000) private String descricao;
    private LocalDateTime prazo;
    @Column(nullable = false) private boolean concluida;
    @Column(name = "concluida_em") private LocalDateTime concluidaEm;

    @Enumerated(EnumType.STRING)
    @Column(name = "resultado_ligacao", length = 20)
    private ResultadoLigacao resultadoLigacao;

    @Column(name = "duracao_min") private Integer duracaoMin;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "responsavel_id")
    private Usuario responsavel;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "criado_por_id")
    private Usuario criadoPor;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "oportunidade_id")
    private Oportunidade oportunidade;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "contato_id")
    private Contato contato;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "organizacao_id")
    private Organizacao organizacao;

    @Column(name = "criado_em", nullable = false) private LocalDateTime criadoEm = LocalDateTime.now();

    protected Atividade() { }

    public Atividade(Tipo tipo, String titulo, Usuario responsavel, Usuario criadoPor) {
        this.tipo = tipo;
        this.titulo = titulo;
        this.responsavel = responsavel;
        this.criadoPor = criadoPor;
    }

    public void concluir(boolean sim) {
        this.concluida = sim;
        this.concluidaEm = sim ? LocalDateTime.now() : null;
    }

    public Long getId() { return id; }
    public Tipo getTipo() { return tipo; }
    public void setTipo(Tipo tipo) { this.tipo = tipo; }
    public String getTitulo() { return titulo; }
    public void setTitulo(String titulo) { this.titulo = titulo; }
    public String getDescricao() { return descricao; }
    public void setDescricao(String descricao) { this.descricao = descricao; }
    public LocalDateTime getPrazo() { return prazo; }
    public void setPrazo(LocalDateTime prazo) { this.prazo = prazo; }
    public boolean isConcluida() { return concluida; }
    public LocalDateTime getConcluidaEm() { return concluidaEm; }
    public ResultadoLigacao getResultadoLigacao() { return resultadoLigacao; }
    public void setResultadoLigacao(ResultadoLigacao resultadoLigacao) { this.resultadoLigacao = resultadoLigacao; }
    public Integer getDuracaoMin() { return duracaoMin; }
    public void setDuracaoMin(Integer duracaoMin) { this.duracaoMin = duracaoMin; }
    public Usuario getResponsavel() { return responsavel; }
    public void setResponsavel(Usuario responsavel) { this.responsavel = responsavel; }
    public Usuario getCriadoPor() { return criadoPor; }
    public Oportunidade getOportunidade() { return oportunidade; }
    public void setOportunidade(Oportunidade oportunidade) { this.oportunidade = oportunidade; }
    public Contato getContato() { return contato; }
    public void setContato(Contato contato) { this.contato = contato; }
    public Organizacao getOrganizacao() { return organizacao; }
    public void setOrganizacao(Organizacao organizacao) { this.organizacao = organizacao; }
    public LocalDateTime getCriadoEm() { return criadoEm; }
}
