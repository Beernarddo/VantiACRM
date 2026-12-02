package tech.vantia.crm.mensagem;

import jakarta.persistence.*;
import tech.vantia.crm.tenant.EntidadeDaEmpresa;

import java.time.LocalDateTime;

/** Texto pronto para WhatsApp ou e-mail. */
@Entity
@Table(name = "modelos_mensagem")
public class ModeloMensagem extends EntidadeDaEmpresa {

    public enum Canal { WHATSAPP, EMAIL }

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Enumerated(EnumType.STRING) @Column(nullable = false, length = 10) private Canal canal;
    @Column(nullable = false, length = 80) private String nome;
    @Column(length = 160) private String assunto;
    @Column(nullable = false, length = 4000) private String corpo;
    @Column(nullable = false) private boolean ativo = true;
    @Column(name = "criado_em", nullable = false) private LocalDateTime criadoEm = LocalDateTime.now();

    protected ModeloMensagem() { }

    public ModeloMensagem(Canal canal) {
        this.canal = canal;
    }

    public Long getId() { return id; }
    public Canal getCanal() { return canal; }
    public String getNome() { return nome; }
    public void setNome(String nome) { this.nome = nome; }
    public String getAssunto() { return assunto; }
    public void setAssunto(String assunto) { this.assunto = assunto; }
    public String getCorpo() { return corpo; }
    public void setCorpo(String corpo) { this.corpo = corpo; }
    public boolean isAtivo() { return ativo; }
    public void setAtivo(boolean ativo) { this.ativo = ativo; }
}
