package tech.vantia.crm.loja;

import jakarta.persistence.*;
import tech.vantia.crm.tenant.EntidadeDaEmpresa;

import java.time.LocalDateTime;

/** Aviso recebido de uma loja e o que o Vantia fez com ele. */
@Entity
@Table(name = "loja_eventos")
public class LojaEvento extends EntidadeDaEmpresa {

    public enum Resultado { CRIADA, ATUALIZADA, GANHA, PERDIDA, IGNORADO, ERRO }

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "loja_id", nullable = false) private Long lojaId;
    @Column(name = "recebido_em", nullable = false) private LocalDateTime recebidoEm = LocalDateTime.now();
    @Column(length = 60) private String pedido;
    @Column(length = 60) private String evento;
    @Enumerated(EnumType.STRING) @Column(nullable = false, length = 20) private Resultado resultado;
    @Column(length = 300) private String detalhe;
    @Column(name = "oportunidade_id") private Long oportunidadeId;

    protected LojaEvento() { }

    public LojaEvento(Long lojaId, String pedido, String evento, Resultado resultado, String detalhe, Long oportunidadeId) {
        this.lojaId = lojaId;
        this.pedido = corta(pedido, 60);
        this.evento = corta(evento, 60);
        this.resultado = resultado;
        this.detalhe = corta(detalhe, 300);
        this.oportunidadeId = oportunidadeId;
    }

    private static String corta(String s, int m) { return s == null ? null : (s.length() > m ? s.substring(0, m) : s); }

    public Long getId() { return id; }
    public Long getLojaId() { return lojaId; }
    public LocalDateTime getRecebidoEm() { return recebidoEm; }
    public String getPedido() { return pedido; }
    public String getEvento() { return evento; }
    public Resultado getResultado() { return resultado; }
    public String getDetalhe() { return detalhe; }
    public Long getOportunidadeId() { return oportunidadeId; }
}
