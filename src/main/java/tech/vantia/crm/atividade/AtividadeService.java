package tech.vantia.crm.atividade;

import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import tech.vantia.crm.auth.Acesso;
import tech.vantia.crm.comum.NegocioException;
import tech.vantia.crm.comum.Pagina;
import tech.vantia.crm.comum.Referencias;
import tech.vantia.crm.contato.Contato;
import tech.vantia.crm.oportunidade.Oportunidade;
import tech.vantia.crm.oportunidade.OportunidadeService;
import tech.vantia.crm.organizacao.Organizacao;

import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.Map;

@Service
@Transactional
public class AtividadeService {

    public record AtividadeReq(
            @NotNull(message = "Escolha o tipo da atividade.") Atividade.Tipo tipo,
            @Size(max = 160, message = "Título muito longo.") String titulo,
            @Size(max = 4000, message = "Descrição muito longa.") String descricao,
            LocalDateTime prazo,
            Boolean concluida,
            Atividade.ResultadoLigacao resultadoLigacao,
            @Min(value = 0, message = "Duração inválida.") @Max(value = 1440, message = "Duração inválida.") Integer duracaoMin,
            Long responsavelId,
            Long oportunidadeId,
            Long contatoId,
            Long organizacaoId) { }

    private static final Map<Atividade.Tipo, String> TITULO_PADRAO = Map.of(
            Atividade.Tipo.TAREFA, "Tarefa", Atividade.Tipo.REUNIAO, "Reunião", Atividade.Tipo.LIGACAO, "Ligação",
            Atividade.Tipo.EMAIL, "E-mail", Atividade.Tipo.WHATSAPP, "WhatsApp", Atividade.Tipo.NOTA, "Nota");

    private static final Map<Atividade.ResultadoLigacao, String> RESULTADO = Map.of(
            Atividade.ResultadoLigacao.ATENDEU, "atendeu", Atividade.ResultadoLigacao.NAO_ATENDEU, "não atendeu",
            Atividade.ResultadoLigacao.CAIXA_POSTAL, "caixa postal", Atividade.ResultadoLigacao.NUMERO_ERRADO, "número errado",
            Atividade.ResultadoLigacao.RETORNAR, "pediu retorno");

    private final AtividadeRepository repo;
    private final OportunidadeService oportunidades;
    private final Referencias refs;

    public AtividadeService(AtividadeRepository repo, OportunidadeService oportunidades, Referencias refs) {
        this.repo = repo;
        this.oportunidades = oportunidades;
        this.refs = refs;
    }

    /**
     * filtro: atrasadas, hoje, proximas, sem-prazo, concluidas.
     * Vendedor vê só as dele; gestor/admin escolhem "responsavelId" ou veem todas (null).
     */
    @Transactional(readOnly = true)
    public Pagina<AtividadeDto> listar(String filtro, Long responsavelId, Integer pagina) {
        Acesso.Escopo resp = Acesso.Escopo.comFiltro(responsavelId);
        LocalDateTime agora = LocalDateTime.now();
        LocalDateTime amanha = LocalDate.now().plusDays(1).atStartOfDay();
        var p = Pagina.pedir(pagina);
        var resultado = switch (filtro == null ? "hoje" : filtro) {
            case "atrasadas" -> repo.pendentesEntre(LocalDateTime.of(1970, 1, 1, 0, 0), agora, resp.todos(), resp.ids(), p);
            case "proximas" -> repo.pendentesEntre(amanha, LocalDateTime.of(9999, 1, 1, 0, 0), resp.todos(), resp.ids(), p);
            case "sem-prazo" -> repo.pendentesSemPrazo(resp.todos(), resp.ids(), p);
            case "concluidas" -> repo.concluidas(resp.todos(), resp.ids(), p);
            default -> repo.pendentesEntre(agora, amanha, resp.todos(), resp.ids(), p);
        };
        return Pagina.de(resultado, AtividadeDto::de);
    }

    /** Calendário da Agenda: datas inclusivas, no máximo ~6 semanas por vez. */
    @Transactional(readOnly = true)
    public java.util.List<AtividadeDto> calendario(LocalDate de, LocalDate ate, Long responsavelId) {
        if (de == null || ate == null || ate.isBefore(de)) throw new NegocioException(HttpStatus.BAD_REQUEST, "Período inválido.");
        if (de.plusDays(62).isBefore(ate)) throw new NegocioException(HttpStatus.BAD_REQUEST, "Período máximo: 2 meses.");
        Acesso.Escopo resp = Acesso.Escopo.comFiltro(responsavelId);
        return repo.doCalendario(de.atStartOfDay(), ate.plusDays(1).atStartOfDay(), resp.todos(), resp.ids()).stream().map(AtividadeDto::de).toList();
    }

    public AtividadeDto criar(AtividadeReq r) {
        Atividade a = new Atividade(r.tipo(), "", refs.responsavel(r.responsavelId()), refs.eu());
        preencher(a, r);
        // Nota e ligação com resultado são registro do que já aconteceu: nascem concluídas.
        boolean registro = r.tipo() == Atividade.Tipo.NOTA
                || (r.tipo() == Atividade.Tipo.LIGACAO && r.resultadoLigacao() != null);
        a.concluir(registro || Boolean.TRUE.equals(r.concluida()));
        return AtividadeDto.de(repo.save(a));
    }

    public AtividadeDto atualizar(Long id, AtividadeReq r) {
        Atividade a = buscar(id);
        a.setTipo(r.tipo());
        if (Acesso.veTudo() && r.responsavelId() != null) a.setResponsavel(refs.responsavel(r.responsavelId()));
        preencher(a, r);
        if (r.concluida() != null && r.concluida() != a.isConcluida()) a.concluir(r.concluida());
        return AtividadeDto.de(a);
    }

    public AtividadeDto concluir(Long id, boolean concluida) {
        Atividade a = buscar(id);
        if (a.isConcluida() != concluida) a.concluir(concluida);
        return AtividadeDto.de(a);
    }

    public void excluir(Long id) {
        Atividade a = buscar(id);
        if (!Acesso.veTudo() && !a.getCriadoPor().getId().equals(Acesso.eu().id())) {
            throw new NegocioException(HttpStatus.FORBIDDEN, "Só quem criou a atividade (ou um gestor) pode excluí-la.");
        }
        repo.delete(a);
    }

    private void preencher(Atividade a, AtividadeReq r) {
        String titulo = Referencias.texto(r.titulo());
        if (titulo == null) {
            titulo = TITULO_PADRAO.get(r.tipo());
            if (r.resultadoLigacao() != null) titulo += " (" + RESULTADO.get(r.resultadoLigacao()) + ")";
        }
        a.setTitulo(titulo);
        a.setDescricao(Referencias.texto(r.descricao()));
        a.setPrazo(r.prazo());
        a.setResultadoLigacao(r.tipo() == Atividade.Tipo.LIGACAO ? r.resultadoLigacao() : null);
        a.setDuracaoMin(r.duracaoMin());

        // Vínculos: a oportunidade (se houver) precisa ser visível para quem está registrando.
        Oportunidade op = r.oportunidadeId() == null ? null : oportunidades.buscar(r.oportunidadeId());
        Contato contato = refs.contato(r.contatoId());
        Organizacao org = refs.organizacao(r.organizacaoId());
        if (op != null) {
            if (contato == null) contato = op.getContato();
            if (org == null) org = op.getOrganizacao();
        }
        if (org == null && contato != null) org = contato.getOrganizacao();
        a.setOportunidade(op);
        a.setContato(contato);
        a.setOrganizacao(org);
    }

    private Atividade buscar(Long id) {
        Atividade a = repo.buscar(id).orElseThrow(() -> NegocioException.naoEncontrado("Atividade"));
        Acesso.exigirVer(a.getResponsavel(), "Atividade");
        return a;
    }
}
