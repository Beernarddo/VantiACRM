package tech.vantia.crm.automacao;

import jakarta.persistence.*;
import tech.vantia.crm.tenant.EntidadeDaEmpresa;

import java.time.LocalDateTime;

/** Regra que age sozinha: cria tarefa, troca responsável, muda etapa ou deixa uma mensagem pronta. */
@Entity
@Table(name = "automacoes")
public class Automacao extends EntidadeDaEmpresa {

    public enum Tipo {
        /** Lead novo/em contato sem atualização há {dias} dias. */
        LEAD_PARADO,
        /** Oportunidade aberta sem atualização há {dias} dias. */
        OPORTUNIDADE_PARADA,
        /** Cliente ativo que passou da periodicidade de contato. */
        FORA_PERIODICIDADE,
        /** Venda ganha: tarefa de implantação/boas-vindas. */
        VENDA_GANHA,
        /** Oportunidade entrou na etapa {etapaId}: follow-up. */
        ENTROU_ETAPA,
        /** Campo {campo} da oportunidade foi preenchido. */
        CAMPO_PREENCHIDO
    }

    /** O que a automação faz quando dispara. */
    public enum Acao {
        /** Cria uma tarefa para o responsável. */
        TAREFA,
        /** Passa a oportunidade para {usuarioId} (ex.: pré-venda → vendas). */
        RESPONSAVEL,
        /** Move a oportunidade para {etapaDestinoId}. */
        ETAPA,
        /** Cria uma atividade de e-mail/WhatsApp com o texto do modelo {modeloId} já preenchido. */
        MENSAGEM
    }

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Enumerated(EnumType.STRING) @Column(nullable = false, length = 30) private Tipo tipo;
    @Enumerated(EnumType.STRING) @Column(nullable = false, length = 20) private Acao acao = Acao.TAREFA;
    @Column(nullable = false) private boolean ativo = true;
    private Integer dias;
    @Column(name = "prazo_dias", nullable = false) private int prazoDias;
    @Column(name = "etapa_id") private Long etapaId;
    @Column(length = 40) private String campo;
    @Column(name = "usuario_id") private Long usuarioId;
    @Column(name = "etapa_destino_id") private Long etapaDestinoId;
    @Column(name = "modelo_id") private Long modeloId;
    @Column(nullable = false, length = 160) private String titulo;
    @Column(name = "criado_em", nullable = false) private LocalDateTime criadoEm = LocalDateTime.now();

    protected Automacao() { }

    public Automacao(Tipo tipo) {
        this.tipo = tipo;
    }

    public Long getId() { return id; }
    public Tipo getTipo() { return tipo; }
    public Acao getAcao() { return acao; }
    public void setAcao(Acao acao) { this.acao = acao; }
    public boolean isAtivo() { return ativo; }
    public void setAtivo(boolean ativo) { this.ativo = ativo; }
    public Integer getDias() { return dias; }
    public void setDias(Integer dias) { this.dias = dias; }
    public int getPrazoDias() { return prazoDias; }
    public void setPrazoDias(int prazoDias) { this.prazoDias = prazoDias; }
    public Long getEtapaId() { return etapaId; }
    public void setEtapaId(Long etapaId) { this.etapaId = etapaId; }
    public String getCampo() { return campo; }
    public void setCampo(String campo) { this.campo = campo; }
    public Long getUsuarioId() { return usuarioId; }
    public void setUsuarioId(Long usuarioId) { this.usuarioId = usuarioId; }
    public Long getEtapaDestinoId() { return etapaDestinoId; }
    public void setEtapaDestinoId(Long etapaDestinoId) { this.etapaDestinoId = etapaDestinoId; }
    public Long getModeloId() { return modeloId; }
    public void setModeloId(Long modeloId) { this.modeloId = modeloId; }
    public String getTitulo() { return titulo; }
    public void setTitulo(String titulo) { this.titulo = titulo; }
}
