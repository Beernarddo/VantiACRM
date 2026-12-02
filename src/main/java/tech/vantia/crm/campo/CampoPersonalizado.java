package tech.vantia.crm.campo;

import jakarta.persistence.*;
import tech.vantia.crm.tenant.EntidadeDaEmpresa;

@Entity
@Table(name = "campos_personalizados")
public class CampoPersonalizado extends EntidadeDaEmpresa {

    public enum Entidade { CLIENTE, CONTATO, LEAD, OPORTUNIDADE }

    public enum Tipo { TEXTO, NUMERO, DATA, LISTA, SIM_NAO }

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Enumerated(EnumType.STRING) @Column(nullable = false, length = 20) private Entidade entidade;
    @Column(nullable = false, length = 60) private String nome;
    @Enumerated(EnumType.STRING) @Column(nullable = false, length = 12) private Tipo tipo;
    /** Para LISTA: uma opção por linha. */
    @Column(length = 2000) private String opcoes;
    @Column(nullable = false) private boolean obrigatorio;
    @Column(nullable = false) private int ordem;
    @Column(nullable = false) private boolean ativo = true;

    protected CampoPersonalizado() { }

    public CampoPersonalizado(Entidade entidade, String nome, Tipo tipo) {
        this.entidade = entidade;
        this.nome = nome;
        this.tipo = tipo;
    }

    public Long getId() { return id; }
    public Entidade getEntidade() { return entidade; }
    public String getNome() { return nome; }
    public void setNome(String nome) { this.nome = nome; }
    public Tipo getTipo() { return tipo; }
    public void setTipo(Tipo tipo) { this.tipo = tipo; }
    public String getOpcoes() { return opcoes; }
    public void setOpcoes(String opcoes) { this.opcoes = opcoes; }
    public boolean isObrigatorio() { return obrigatorio; }
    public void setObrigatorio(boolean obrigatorio) { this.obrigatorio = obrigatorio; }
    public int getOrdem() { return ordem; }
    public void setOrdem(int ordem) { this.ordem = ordem; }
    public boolean isAtivo() { return ativo; }
    public void setAtivo(boolean ativo) { this.ativo = ativo; }
}
