package tech.vantia.crm.empresa;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import tech.vantia.crm.auth.UsuarioLogado;
import tech.vantia.crm.comum.NegocioException;

/**
 * A tabela de empresas não tem filtro automático. A guarda aqui é usar sempre o id da
 * empresa do usuário logado, nunca um id vindo da requisição.
 */
@Service
@Transactional
public class EmpresaService {

    /** Vai no /api/eu: a tela usa a personalização para montar menu e formulários. */
    /** modulos = o que o plano (+ extras) libera; a tela esconde o resto. */
    public record EmpresaDto(Long id, String nome, String documento, String segmento, Personalizacao personalizacao,
                             String plano, java.util.Set<String> modulos, Integer maxUsuarios,
                             java.time.LocalDate testeAte) { }

    @org.springframework.beans.factory.annotation.Autowired
    private tech.vantia.crm.plano.PlanoService planos;

    private EmpresaDto dto(Empresa e) {
        var l = planos.liberado(e.getId());
        return new EmpresaDto(e.getId(), e.getNome(), e.getDocumento(), e.getSegmento(), ler(e), l.plano(), l.modulos(), l.maxUsuarios(), l.testeAte());
    }

    /** Aplicar modelo: trocarFunil também substitui etapas e motivos de perda (só sem oportunidades). */
    public record AplicarReq(String segmento, boolean trocarFunil) { }

    private static final com.fasterxml.jackson.databind.ObjectMapper JSON = new com.fasterxml.jackson.databind.ObjectMapper();

    private final EmpresaRepository repo;
    private final tech.vantia.crm.funil.FunilService funil;
    private final tech.vantia.crm.perda.MotivoPerdaService motivos;
    private final tech.vantia.crm.oportunidade.OportunidadeRepository oportunidades;

    public EmpresaService(EmpresaRepository repo, tech.vantia.crm.funil.FunilService funil,
                          tech.vantia.crm.perda.MotivoPerdaService motivos,
                          tech.vantia.crm.oportunidade.OportunidadeRepository oportunidades) {
        this.repo = repo;
        this.funil = funil;
        this.motivos = motivos;
        this.oportunidades = oportunidades;
    }

    static Personalizacao ler(Empresa e) {
        if (e.getPersonalizacao() == null || e.getPersonalizacao().isBlank()) return Personalizacao.padrao();
        try {
            return JSON.readValue(e.getPersonalizacao(), Personalizacao.class).normalizada();
        } catch (Exception ex) {
            return Personalizacao.padrao();
        }
    }

    private static void gravar(Empresa e, Personalizacao p) {
        try {
            e.setPersonalizacao(JSON.writeValueAsString(p.normalizada()));
        } catch (Exception ex) {
            throw new IllegalStateException(ex);
        }
    }

    /** Põe o modelo do segmento na empresa (menu e campos). Usado também no cadastro, antes de salvar. */
    public static void aplicar(Empresa e, Segmento s) {
        e.setSegmento(s.name());
        gravar(e, s.personalizacao());
    }

    @Transactional(readOnly = true)
    public Personalizacao personalizacao() {
        return ler(daEmpresaLogada());
    }

    public EmpresaDto salvarPersonalizacao(Personalizacao p) {
        if (p == null) throw new NegocioException(org.springframework.http.HttpStatus.BAD_REQUEST, "Personalização vazia.");
        Empresa e = daEmpresaLogada();
        gravar(e, p);
        tech.vantia.crm.auditoria.AuditoriaService.anotar("CONFIGURACAO", "Personalização (menu e campos)");
        return dto(e);
    }

    /** Troca o modelo de partida. Menu e campos sempre; etapas e motivos só se pedido e sem oportunidades. */
    public EmpresaDto aplicarSegmento(AplicarReq r) {
        Segmento s = r == null || r.segmento() == null || r.segmento().isBlank() ? null : Segmento.de(r.segmento());
        if (s == null) throw new NegocioException(org.springframework.http.HttpStatus.BAD_REQUEST, "Escolha o tipo de negócio.");
        Empresa e = daEmpresaLogada();
        if (r.trocarFunil()) {
            long n = oportunidades.count();
            if (n > 0) {
                throw new NegocioException(org.springframework.http.HttpStatus.CONFLICT, "Sua conta já tem " + n
                        + " oportunidade(s), então as etapas do funil não foram trocadas. Ajuste-as em Conta e funil"
                        + " ou aplique o modelo sem trocar o funil.");
            }
            funil.salvar(s.etapas().stream().map(x -> new tech.vantia.crm.funil.FunilService.EtapaReq(null, x.nome(), x.probabilidade())).toList());
            var atuais = motivos.listar(true);
            motivos.salvar(s.motivosPerda().stream().map(nome -> new tech.vantia.crm.perda.MotivoPerdaService.MotivoReq(
                    atuais.stream().filter(m -> m.nome().equalsIgnoreCase(nome)).map(tech.vantia.crm.perda.MotivoPerdaService.MotivoDto::id)
                            .findFirst().orElse(null), nome, true)).toList());
        }
        aplicar(e, s);
        tech.vantia.crm.auditoria.AuditoriaService.anotar("CONFIGURACAO", "Aplicou o modelo " + s.nome() + (r.trocarFunil() ? " (com funil)" : ""));
        return dto(e);
    }

    @Transactional(readOnly = true)
    public EmpresaDto minha() {
        return dto(daEmpresaLogada());
    }

    public EmpresaDto atualizar(String nome, String documento) {
        Empresa e = daEmpresaLogada();
        if (nome != null && !nome.isBlank()) e.setNome(nome.trim());
        if (documento != null) {
            String so = documento.replaceAll("\\D", "");
            e.setDocumento(so.isEmpty() ? null : so);
        }
        return dto(e);
    }

    /** Limites de desconto na proposta sem aprovação (%). null = sem limite. */
    public record Descontos(java.math.BigDecimal vendedor, java.math.BigDecimal gestor) { }

    @Transactional(readOnly = true)
    public Descontos descontos() {
        Empresa e = daEmpresaLogada();
        return new Descontos(e.getDescontoMaxVendedor(), e.getDescontoMaxGestor());
    }

    public Descontos salvarDescontos(Descontos d) {
        for (java.math.BigDecimal v : new java.math.BigDecimal[]{d.vendedor(), d.gestor()}) {
            if (v != null && (v.signum() < 0 || v.compareTo(java.math.BigDecimal.valueOf(100)) > 0)) {
                throw new NegocioException(org.springframework.http.HttpStatus.BAD_REQUEST, "Desconto máximo vai de 0 a 100%.");
            }
        }
        Empresa e = daEmpresaLogada();
        e.setDescontoMaxVendedor(d.vendedor());
        e.setDescontoMaxGestor(d.gestor());
        tech.vantia.crm.auditoria.AuditoriaService.anotar("CONFIGURACAO", "Limites de desconto: vendedor " + d.vendedor() + "%, gestor " + d.gestor() + "%");
        return descontos();
    }

    /** Até quantos % o papel dá de desconto sem aprovação. null = sem limite (admin nunca tem). */
    @Transactional(readOnly = true)
    public java.math.BigDecimal limiteDesconto(tech.vantia.crm.usuario.Papel papel) {
        Empresa e = daEmpresaLogada();
        return switch (papel) {
            case ADMIN -> null;
            case GESTOR -> e.getDescontoMaxGestor();
            default -> e.getDescontoMaxVendedor();
        };
    }

    private Empresa daEmpresaLogada() {
        return repo.findById(UsuarioLogado.atual().empresaId())
                .orElseThrow(() -> NegocioException.naoEncontrado("Empresa"));
    }
}
