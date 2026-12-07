package tech.vantia.crm.usuario;

import jakarta.persistence.*;
import tech.vantia.crm.tenant.EntidadeDaEmpresa;

import java.time.LocalDateTime;

@Entity
@Table(name = "usuarios")
public class Usuario extends EntidadeDaEmpresa {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 120)
    private String nome;

    @Column(nullable = false, length = 160)
    private String email;

    @Column(name = "senha_hash", nullable = false, length = 100)
    private String senhaHash;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 20)
    private Papel papel;

    @Column(nullable = false)
    private boolean ativo = true;

    /** Senha provisória (criada pelo admin): só libera o sistema depois de trocar. */
    @Column(name = "trocar_senha", nullable = false)
    private boolean trocarSenha;

    @Column(name = "criado_em", nullable = false)
    private LocalDateTime criadoEm = LocalDateTime.now();

    @Column(name = "ultimo_acesso")
    private LocalDateTime ultimoAcesso;

    /** Gestor da equipe desta pessoa (time). Nulo = sem time. */
    @Column(name = "gestor_id")
    private Long gestorId;

    public Long getGestorId() { return gestorId; }
    public void setGestorId(Long gestorId) { this.gestorId = gestorId; }

    /** Equipe da Vantia (área Vantia Tech). Definido na subida pela lista vantia.plataforma.admins. */
    @Column(nullable = false)
    private boolean plataforma;

    /** Verificação em duas etapas: segredo TOTP e códigos de recuperação, cifrados pelo Cofre. */
    @Column(name = "totp_segredo", length = 300)
    private String totpSegredo;

    @Column(name = "totp_ativo", nullable = false)
    private boolean totpAtivo;

    @Column(name = "totp_recuperacao", length = 1000)
    private String totpRecuperacao;

    public boolean isPlataforma() { return plataforma; }
    public String getTotpSegredo() { return totpSegredo; }
    public void setTotpSegredo(String v) { this.totpSegredo = v; }
    public boolean isTotpAtivo() { return totpAtivo; }
    public void setTotpAtivo(boolean v) { this.totpAtivo = v; }
    public String getTotpRecuperacao() { return totpRecuperacao; }
    public void setTotpRecuperacao(String v) { this.totpRecuperacao = v; }

    protected Usuario() { }

    public Usuario(String nome, String email, String senhaHash, Papel papel) {
        this.nome = nome;
        this.email = normalizarEmail(email);
        this.senhaHash = senhaHash;
        this.papel = papel;
    }

    public static String normalizarEmail(String email) {
        return email == null ? null : email.trim().toLowerCase();
    }

    public Long getId() { return id; }
    public String getNome() { return nome; }
    public void setNome(String nome) { this.nome = nome; }
    public String getEmail() { return email; }
    public String getSenhaHash() { return senhaHash; }
    public void setSenhaHash(String senhaHash) { this.senhaHash = senhaHash; }
    public Papel getPapel() { return papel; }
    public void setPapel(Papel papel) { this.papel = papel; }
    public boolean isAtivo() { return ativo; }
    public void setAtivo(boolean ativo) { this.ativo = ativo; }
    public boolean isTrocarSenha() { return trocarSenha; }
    public void setTrocarSenha(boolean trocarSenha) { this.trocarSenha = trocarSenha; }
    public LocalDateTime getCriadoEm() { return criadoEm; }
    public LocalDateTime getUltimoAcesso() { return ultimoAcesso; }
    public void setUltimoAcesso(LocalDateTime ultimoAcesso) { this.ultimoAcesso = ultimoAcesso; }
}
