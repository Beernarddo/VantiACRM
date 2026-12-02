package tech.vantia.crm.distribuicao;

import jakarta.persistence.*;
import tech.vantia.crm.tenant.EntidadeDaEmpresa;

import java.time.LocalDateTime;

/**
 * Regra do rodízio de leads: se o lead bate no campo/valor (vazio = qualquer lead), vai para o
 * próximo da fila de usuários. A fila anda a partir do último que recebeu.
 */
@Entity
@Table(name = "distribuicao_regras")
public class RegraDistribuicao extends EntidadeDaEmpresa {

    public enum Campo { ORIGEM, CAMPANHA, INTERESSE }

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false) private int ordem;
    @Enumerated(EnumType.STRING) @Column(length = 12) private Campo campo;
    @Column(length = 80) private String valor;
    /** JSON com os ids dos usuários da fila, na ordem. */
    @Column(nullable = false, length = 2000) private String usuarios;
    @Column(name = "ultimo_usuario_id") private Long ultimoUsuarioId;
    @Column(nullable = false) private boolean ativo = true;
    @Column(name = "criado_em", nullable = false) private LocalDateTime criadoEm = LocalDateTime.now();

    protected RegraDistribuicao() { }

    public RegraDistribuicao(int ordem) {
        this.ordem = ordem;
    }

    public Long getId() { return id; }
    public int getOrdem() { return ordem; }
    public void setOrdem(int ordem) { this.ordem = ordem; }
    public Campo getCampo() { return campo; }
    public void setCampo(Campo campo) { this.campo = campo; }
    public String getValor() { return valor; }
    public void setValor(String valor) { this.valor = valor; }
    public String getUsuarios() { return usuarios; }
    public void setUsuarios(String usuarios) { this.usuarios = usuarios; }
    public Long getUltimoUsuarioId() { return ultimoUsuarioId; }
    public void setUltimoUsuarioId(Long ultimoUsuarioId) { this.ultimoUsuarioId = ultimoUsuarioId; }
    public boolean isAtivo() { return ativo; }
    public void setAtivo(boolean ativo) { this.ativo = ativo; }
}
