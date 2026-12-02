package tech.vantia.crm.perda;

import jakarta.persistence.*;
import tech.vantia.crm.tenant.EntidadeDaEmpresa;

import java.time.LocalDateTime;

/** Motivo de perda da lista da empresa (Preço, Concorrente...). Usado no "Perdeu" e no relatório. */
@Entity
@Table(name = "motivos_perda")
public class MotivoPerda extends EntidadeDaEmpresa {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 80) private String nome;
    @Column(nullable = false) private int ordem;
    @Column(nullable = false) private boolean ativo = true;
    @Column(name = "criado_em", nullable = false) private LocalDateTime criadoEm = LocalDateTime.now();

    protected MotivoPerda() { }

    public MotivoPerda(String nome, int ordem) {
        this.nome = nome;
        this.ordem = ordem;
    }

    public Long getId() { return id; }
    public String getNome() { return nome; }
    public void setNome(String nome) { this.nome = nome; }
    public int getOrdem() { return ordem; }
    public void setOrdem(int ordem) { this.ordem = ordem; }
    public boolean isAtivo() { return ativo; }
    public void setAtivo(boolean ativo) { this.ativo = ativo; }
}
