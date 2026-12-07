package tech.vantia.crm.canal;

import jakarta.persistence.*;
import tech.vantia.crm.tenant.EntidadeDaEmpresa;

import java.time.LocalDateTime;

/** Canal de mensagens da empresa (WhatsApp da Meta ou e-mail). config é JSON cifrado pelo Cofre. */
@Entity
@Table(name = "canais")
public class Canal extends EntidadeDaEmpresa {

    public enum Tipo { WHATSAPP, EMAIL }

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Enumerated(EnumType.STRING) @Column(nullable = false, length = 12) private Tipo tipo;
    @Column(nullable = false) private boolean ativo = true;
    @Column(nullable = false, length = 60) private String chave;
    @Column(length = 4000) private String config;
    @Column(name = "atualizado_em", nullable = false) private LocalDateTime atualizadoEm = LocalDateTime.now();

    protected Canal() { }

    public Canal(Tipo tipo, String chave) {
        this.tipo = tipo;
        this.chave = chave;
    }

    public Long getId() { return id; }
    public Tipo getTipo() { return tipo; }
    public boolean isAtivo() { return ativo; }
    public void setAtivo(boolean ativo) { this.ativo = ativo; }
    public String getChave() { return chave; }
    public String getConfig() { return config; }
    public void setConfig(String config) { this.config = config; this.atualizadoEm = LocalDateTime.now(); }
    public LocalDateTime getAtualizadoEm() { return atualizadoEm; }
}
