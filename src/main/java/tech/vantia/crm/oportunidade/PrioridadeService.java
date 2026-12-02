package tech.vantia.crm.oportunidade;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import tech.vantia.crm.auth.Acesso;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.temporal.ChronoUnit;
import java.util.*;

/**
 * "Comece por estas": pontua as oportunidades abertas por regras simples (sem IA) e devolve as
 * que mais pedem atenção hoje, com o porquê de cada uma.
 *
 * Pontos: chance da etapa (até 25), valor em relação à maior da lista (até 20), previsão vencida
 * (20) ou nos próximos 7 dias (15), tarefa atrasada (15), sem próxima tarefa (15), esfriando (15),
 * nova sem nenhum contato feito (10).
 */
@Service
@Transactional(readOnly = true)
public class PrioridadeService {

    public static final int LIMITE = 15;

    public record Prioridade(OportunidadeDto oportunidade, int pontos, List<String> motivos) { }

    private final OportunidadeRepository repo;
    private final OportunidadeService oportunidades;

    public PrioridadeService(OportunidadeRepository repo, OportunidadeService oportunidades) {
        this.repo = repo;
        this.oportunidades = oportunidades;
    }

    public List<Prioridade> doDia(Long responsavelId) {
        Acesso.Escopo resp = Acesso.Escopo.comFiltro(responsavelId);
        List<Oportunidade> abertas = repo.abertas(resp.todos(), resp.ids());
        if (abertas.isEmpty()) return List.of();
        Map<Long, OportunidadeService.ResumoAtividades> ativ = oportunidades.resumoAtividades(abertas);
        BigDecimal maior = abertas.stream().map(Oportunidade::getValor).max(Comparator.naturalOrder()).orElse(BigDecimal.ZERO);
        LocalDate hoje = LocalDate.now();
        LocalDateTime agora = LocalDateTime.now();

        List<Prioridade> lista = new ArrayList<>();
        for (Oportunidade o : abertas) {
            var a = ativ.get(o.getId());
            OportunidadeDto dto = OportunidadeDto.de(o, a);
            List<String> motivos = new ArrayList<>();
            double pontos = o.getEtapa().getProbabilidade() * 0.25;
            if (maior.signum() > 0 && o.getValor().signum() > 0) {
                double rel = o.getValor().doubleValue() / maior.doubleValue();
                pontos += Math.sqrt(rel) * 20;
                if (rel >= 0.5) motivos.add("Valor alto");
            }
            if (o.getPrevisaoFechamento() != null) {
                long dias = ChronoUnit.DAYS.between(hoje, o.getPrevisaoFechamento());
                if (dias < 0) { pontos += 20; motivos.add("Previsão de fechamento vencida"); }
                else if (dias <= 7) { pontos += 15; motivos.add(dias == 0 ? "Previsão de fechamento é hoje" : "Previsão de fechamento em " + dias + " dia(s)"); }
            }
            long pendentes = a == null ? 0 : a.pendentes();
            if (a != null && a.proximoPrazo() != null && a.proximoPrazo().isBefore(agora)) {
                pontos += 15; motivos.add("Tarefa atrasada");
            } else if (pendentes == 0) {
                pontos += 15; motivos.add("Sem próxima tarefa agendada");
            }
            if (dto.esfriando()) { pontos += 15; motivos.add("Esfriando: " + dto.diasSemAtividade() + " dia(s) sem atividade"); }
            boolean semContato = a == null || a.ultimaConcluida() == null;
            if (semContato && ChronoUnit.DAYS.between(o.getCriadoEm().toLocalDate(), hoje) <= 3) {
                pontos += 10; motivos.add("Nova: faça o primeiro contato");
            }
            lista.add(new Prioridade(dto, (int) Math.round(pontos), motivos));
        }
        lista.sort(Comparator.comparingInt(Prioridade::pontos).reversed()
                .thenComparing(p -> p.oportunidade().valor(), Comparator.reverseOrder()));
        return lista.subList(0, Math.min(LIMITE, lista.size()));
    }
}
