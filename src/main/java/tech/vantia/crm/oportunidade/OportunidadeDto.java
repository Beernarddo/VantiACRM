package tech.vantia.crm.oportunidade;

import tech.vantia.crm.comum.Ref;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.temporal.ChronoUnit;

/**
 * ultimaAtividade = o mais recente entre a última edição da oportunidade e a última atividade concluída.
 * esfriando = aberta e sem atividade há {diasEsfriar da etapa} dias ou mais.
 */
public record OportunidadeDto(Long id, String codigoExterno, String titulo, String produto, String tipo,
                              BigDecimal mensalidade, BigDecimal instalacao, BigDecimal valor,
                              Oportunidade.Status status, Ref etapa, int probabilidade, Ref organizacao, String cnpj,
                              Ref contato, Ref responsavel, LocalDate previsaoFechamento, boolean previsaoVencida,
                              String origem, String motivoPerda, String detalhePerda, Long leadId, LocalDateTime etapaDesde,
                              LocalDateTime fechadaEm, LocalDateTime criadoEm, LocalDateTime atualizadoEm,
                              java.util.Map<String, Object> extras,
                              LocalDateTime ultimaAtividade, long diasSemAtividade, boolean esfriando,
                              LocalDateTime proximaTarefa, long tarefasPendentes,
                              Oportunidade.Categoria categoria, Oportunidade.Aprovacao aprovacao, BigDecimal aprovacaoDesconto,
                              String aprovacaoObs, LocalDateTime aprovacaoEm) {

    public static OportunidadeDto de(Oportunidade o) {
        return de(o, null);
    }

    public static OportunidadeDto de(Oportunidade o, OportunidadeService.ResumoAtividades ativ) {
        boolean aberta = o.getStatus() == Oportunidade.Status.ABERTA;
        boolean vencida = aberta && o.getPrevisaoFechamento() != null && o.getPrevisaoFechamento().isBefore(LocalDate.now());
        LocalDateTime ultima = o.getAtualizadoEm();
        if (ativ != null && ativ.ultimaConcluida() != null && (ultima == null || ativ.ultimaConcluida().isAfter(ultima))) {
            ultima = ativ.ultimaConcluida();
        }
        long dias = ultima == null ? 0 : Math.max(0, ChronoUnit.DAYS.between(ultima.toLocalDate(), LocalDate.now()));
        Integer limite = o.getEtapa().getDiasEsfriar();
        boolean esfriando = aberta && limite != null && dias >= limite;
        return new OportunidadeDto(o.getId(), o.getCodigoExterno(), o.getTitulo(), o.getProduto(), o.getTipo(),
                o.getMensalidade(), o.getInstalacao(), o.getValor(), o.getStatus(),
                Ref.de(o.getEtapa()), o.getEtapa().getProbabilidade(),
                Ref.de(o.getOrganizacao()), o.getOrganizacao() == null ? null : o.getOrganizacao().getDocumento(),
                Ref.de(o.getContato()), Ref.de(o.getResponsavel()),
                o.getPrevisaoFechamento(), vencida, o.getOrigem(), o.getMotivoPerda(), o.getDetalhePerda(), o.getLeadId(),
                o.getEtapaDesde(), o.getFechadaEm(), o.getCriadoEm(), o.getAtualizadoEm(),
                tech.vantia.crm.comum.Extras.ler(o.getExtras()),
                ultima, dias, esfriando,
                ativ == null ? null : ativ.proximoPrazo(), ativ == null ? 0 : ativ.pendentes(),
                o.getCategoria(), o.getAprovacao(), o.getAprovacaoDesconto(), o.getAprovacaoObs(), o.getAprovacaoEm());
    }
}
