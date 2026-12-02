package tech.vantia.crm.atividade;

import tech.vantia.crm.comum.Ref;

import java.time.LocalDateTime;

public record AtividadeDto(Long id, Atividade.Tipo tipo, String titulo, String descricao, LocalDateTime prazo,
                           boolean concluida, LocalDateTime concluidaEm, boolean atrasada,
                           Atividade.ResultadoLigacao resultadoLigacao, Integer duracaoMin,
                           Ref responsavel, Ref oportunidade, Ref contato, Ref organizacao, LocalDateTime criadoEm) {

    public static AtividadeDto de(Atividade a) {
        boolean atrasada = !a.isConcluida() && a.getPrazo() != null && a.getPrazo().isBefore(LocalDateTime.now());
        Ref op = a.getOportunidade() == null ? null : new Ref(a.getOportunidade().getId(), a.getOportunidade().getTitulo());
        return new AtividadeDto(a.getId(), a.getTipo(), a.getTitulo(), a.getDescricao(), a.getPrazo(),
                a.isConcluida(), a.getConcluidaEm(), atrasada, a.getResultadoLigacao(), a.getDuracaoMin(),
                Ref.de(a.getResponsavel()), op, Ref.de(a.getContato()), Ref.de(a.getOrganizacao()), a.getCriadoEm());
    }
}
