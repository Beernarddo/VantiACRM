package tech.vantia.crm.automacao;

import jakarta.persistence.*;
import tech.vantia.crm.tenant.EntidadeDaEmpresa;

import java.time.LocalDateTime;

/** Marca que a regra já agiu sobre aquele alvo naquela situação (evita tarefa repetida). */
@Entity
@Table(name = "automacao_execucoes")
public class AutomacaoExecucao extends EntidadeDaEmpresa {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "automacao_id", nullable = false) private Long automacaoId;
    @Column(name = "alvo_id", nullable = false) private Long alvoId;
    @Column(nullable = false, length = 40) private String chave;
    @Column(name = "criado_em", nullable = false) private LocalDateTime criadoEm = LocalDateTime.now();

    protected AutomacaoExecucao() { }

    public AutomacaoExecucao(Long automacaoId, Long alvoId, String chave) {
        this.automacaoId = automacaoId;
        this.alvoId = alvoId;
        this.chave = chave;
    }
}
