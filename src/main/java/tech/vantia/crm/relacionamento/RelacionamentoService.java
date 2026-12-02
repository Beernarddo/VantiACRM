package tech.vantia.crm.relacionamento;

import jakarta.validation.constraints.Size;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import tech.vantia.crm.auth.Acesso;
import tech.vantia.crm.comum.NegocioException;
import tech.vantia.crm.comum.Referencias;
import tech.vantia.crm.contato.Contato;
import tech.vantia.crm.organizacao.Organizacao;

import java.time.LocalDate;
import java.time.LocalDateTime;

/**
 * "Registrar contato" com o cliente (como no Nexo). O histórico é da empresa toda (todos veem);
 * corrigir ou apagar é de quem registrou (ou de um gestor). Mantém o "último contato" do cliente.
 */
@Service
@Transactional
public class RelacionamentoService {

    public record RelacionamentoReq(LocalDate data, String tipo, String motivo,
                                    @Size(max = 2000, message = "Descrição muito longa.") String descricao,
                                    Long contatoId) { }

    private final RelacionamentoRepository repo;
    private final Referencias refs;

    public RelacionamentoService(RelacionamentoRepository repo, Referencias refs) {
        this.repo = repo;
        this.refs = refs;
    }

    public Long registrar(Long organizacaoId, RelacionamentoReq r) {
        Organizacao org = refs.organizacao(organizacaoId);
        if (org == null) throw new NegocioException(HttpStatus.BAD_REQUEST, "Cliente não informado.");
        Relacionamento rel = new Relacionamento(org, refs.eu());
        preencher(rel, r, org);
        repo.save(rel);
        recalcularUltimoContato(org);
        return rel.getId();
    }

    public void editar(Long id, RelacionamentoReq r) {
        Relacionamento rel = buscarMeu(id);
        preencher(rel, r, rel.getOrganizacao());
        rel.setEditadoEm(LocalDateTime.now());
        recalcularUltimoContato(rel.getOrganizacao());
    }

    public void excluir(Long id) {
        Relacionamento rel = buscarMeu(id);
        Organizacao org = rel.getOrganizacao();
        repo.delete(rel);
        repo.flush();
        recalcularUltimoContato(org);
    }

    private void preencher(Relacionamento rel, RelacionamentoReq r, Organizacao org) {
        if (r.tipo() == null || !OpcoesCrm.TIPOS.contains(r.tipo())) throw invalido("Escolha o tipo de contato.");
        String motivo = Referencias.texto(r.motivo());
        if (motivo != null && !OpcoesCrm.MOTIVOS.contains(motivo)) throw invalido("Motivo inválido.");
        LocalDate data = r.data() == null ? LocalDate.now() : r.data();
        if (data.isAfter(LocalDate.now())) throw invalido("A data do contato não pode ser no futuro. Para agendar, use a Agenda.");
        String descricao = Referencias.texto(r.descricao());
        if (descricao == null) throw invalido("Conte como foi o contato.");
        Contato contato = refs.contato(r.contatoId());
        if (contato != null && (contato.getOrganizacao() == null || !contato.getOrganizacao().getId().equals(org.getId()))) {
            throw invalido("Este contato não é deste cliente.");
        }
        rel.setData(data);
        rel.setTipo(r.tipo());
        rel.setMotivo(motivo);
        rel.setDescricao(descricao);
        rel.setContato(contato);
    }

    private Relacionamento buscarMeu(Long id) {
        Relacionamento rel = repo.buscar(id).orElseThrow(() -> NegocioException.naoEncontrado("Registro"));
        if (!Acesso.veTudo() && !rel.getUsuario().getId().equals(Acesso.eu().id())) {
            throw new NegocioException(HttpStatus.FORBIDDEN, "Só quem registrou (ou um gestor) pode corrigir ou apagar.");
        }
        return rel;
    }

    private void recalcularUltimoContato(Organizacao org) {
        repo.flush();
        org.setUltimoContato(repo.ultimaData(org.getId()));
    }

    private static NegocioException invalido(String msg) {
        return new NegocioException(HttpStatus.BAD_REQUEST, msg);
    }
}
