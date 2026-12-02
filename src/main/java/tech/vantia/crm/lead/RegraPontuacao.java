package tech.vantia.crm.lead;

import jakarta.persistence.*;
import tech.vantia.crm.tenant.EntidadeDaEmpresa;

import java.time.LocalDateTime;

/** Regra da nota do lead: se o campo atende o operador, soma (ou tira) pontos. */
@Entity
@Table(name = "lead_pontuacao_regras")
public class RegraPontuacao extends EntidadeDaEmpresa {

    public enum Operador { PREENCHIDO, IGUAL, CONTEM }

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false) private int ordem;
    /** ORIGEM, CAMPANHA, INTERESSE, CONTATO, TELEFONE, EMAIL, CNPJ ou c{id} (campo personalizado do lead). */
    @Column(nullable = false, length = 40) private String campo;
    @Enumerated(EnumType.STRING) @Column(nullable = false, length = 12) private Operador operador;
    @Column(length = 120) private String valor;
    @Column(nullable = false) private int pontos;
    @Column(name = "criado_em", nullable = false) private LocalDateTime criadoEm = LocalDateTime.now();

    protected RegraPontuacao() { }

    public RegraPontuacao(int ordem, String campo, Operador operador, String valor, int pontos) {
        this.ordem = ordem;
        this.campo = campo;
        this.operador = operador;
        this.valor = valor;
        this.pontos = pontos;
    }

    public Long getId() { return id; }
    public int getOrdem() { return ordem; }
    public String getCampo() { return campo; }
    public Operador getOperador() { return operador; }
    public String getValor() { return valor; }
    public int getPontos() { return pontos; }
}
