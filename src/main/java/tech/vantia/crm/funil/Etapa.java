package tech.vantia.crm.funil;

import jakarta.persistence.*;
import tech.vantia.crm.tenant.EntidadeDaEmpresa;

@Entity
@Table(name = "funil_etapas")
public class Etapa extends EntidadeDaEmpresa {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 60) private String nome;
    @Column(nullable = false) private int ordem;
    /** Chance de fechar (0 a 100), usada na previsão ponderada do painel. */
    @Column(nullable = false) private int probabilidade;
    /** Playbook: objetivo e roteiro da etapa, mostrado na oportunidade. */
    @Column(length = 2000) private String playbook;
    /** JSON com as chaves dos campos exigidos para entrar na etapa (ver RegrasEtapa). */
    @Column(name = "campos_obrigatorios", length = 1000) private String camposObrigatorios;
    /** Dias sem atividade para a negociação "esfriar" nesta etapa. null = não avisa. */
    @Column(name = "dias_esfriar") private Integer diasEsfriar = 7;

    public String getPlaybook() { return playbook; }
    public void setPlaybook(String playbook) { this.playbook = playbook; }
    public String getCamposObrigatorios() { return camposObrigatorios; }
    public void setCamposObrigatorios(String camposObrigatorios) { this.camposObrigatorios = camposObrigatorios; }
    public Integer getDiasEsfriar() { return diasEsfriar; }
    public void setDiasEsfriar(Integer diasEsfriar) { this.diasEsfriar = diasEsfriar; }

    protected Etapa() { }

    public Etapa(String nome, int ordem, int probabilidade) {
        this.nome = nome;
        this.ordem = ordem;
        this.probabilidade = probabilidade;
    }

    public Long getId() { return id; }
    public String getNome() { return nome; }
    public void setNome(String nome) { this.nome = nome; }
    public int getOrdem() { return ordem; }
    public void setOrdem(int ordem) { this.ordem = ordem; }
    public int getProbabilidade() { return probabilidade; }
    public void setProbabilidade(int probabilidade) { this.probabilidade = probabilidade; }
}
