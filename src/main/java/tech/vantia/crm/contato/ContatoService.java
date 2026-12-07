package tech.vantia.crm.contato;

import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import tech.vantia.crm.atividade.AtividadeDto;
import tech.vantia.crm.atividade.AtividadeRepository;
import tech.vantia.crm.auth.Acesso;
import tech.vantia.crm.comum.NegocioException;
import tech.vantia.crm.comum.Pagina;
import tech.vantia.crm.comum.Referencias;
import tech.vantia.crm.oportunidade.OportunidadeDto;
import tech.vantia.crm.oportunidade.OportunidadeRepository;

import java.util.List;

@Service
@Transactional
public class ContatoService {

    public record ContatoReq(
            @NotBlank(message = "Informe o nome do contato.") @Size(max = 120, message = "Nome muito longo.") String nome,
            @Email(message = "E-mail inválido.") @Size(max = 160) String email,
            @Size(max = 30, message = "Telefone muito longo.") String telefone,
            @Size(max = 80, message = "Cargo muito longo.") String cargo,
            @Size(max = 2000, message = "Observações muito longas.") String observacoes,
            Long organizacaoId,
            Long responsavelId,
            @Size(max = 30, message = "Celular muito longo.") String celular,
            @Size(max = 10, message = "Ramal muito longo.") String ramal,
            @Size(max = 80, message = "Departamento muito longo.") String departamento,
            Boolean papelLegal, Boolean papelCobranca, Boolean papelAutorizacao, Boolean papelInstalacao,
            java.util.Map<String, Object> extras) { }

    public record ContatoDetalhe(ContatoDto contato, List<OportunidadeDto> oportunidades, List<AtividadeDto> atividades) { }

    private final ContatoRepository repo;
    private final OportunidadeRepository oportunidades;
    private final AtividadeRepository atividades;
    private final Referencias refs;

    /** Campos personalizados (valida e mistura os valores). */
    @org.springframework.beans.factory.annotation.Autowired
    private tech.vantia.crm.campo.CampoService campos;
    private final tech.vantia.crm.relacionamento.RelacionamentoRepository relacionamentos;

    public ContatoService(ContatoRepository repo, OportunidadeRepository oportunidades,
                          AtividadeRepository atividades, Referencias refs,
                          tech.vantia.crm.relacionamento.RelacionamentoRepository relacionamentos) {
        this.relacionamentos = relacionamentos;
        this.repo = repo;
        this.oportunidades = oportunidades;
        this.atividades = atividades;
        this.refs = refs;
    }

    @Transactional(readOnly = true)
    public Pagina<ContatoDto> pesquisar(String q, Integer pagina) {
        String digitos = q == null ? "" : q.replaceAll("\\D", "");
        // Com 3+ dígitos também procura pelo telefone/celular (com ou sem máscara).
        String porTelefone = digitos.length() >= 3 ? "%" + digitos + "%" : "#nunca#";
        return Pagina.de(repo.pesquisar(Pagina.like(q), porTelefone, Pagina.pedir(pagina)), ContatoDto::de);
    }

    @Transactional(readOnly = true)
    public ContatoDetalhe detalhe(Long id) {
        Contato c = buscar(id);
        Acesso.Escopo resp = Acesso.Escopo.visivel();
        return new ContatoDetalhe(ContatoDto.de(c),
                oportunidades.doContato(id, resp.todos(), resp.ids()).stream().map(OportunidadeDto::de).toList(),
                atividades.doContato(id, resp.todos(), resp.ids()).stream().map(AtividadeDto::de).toList());
    }

    public ContatoDto criar(ContatoReq r) {
        Contato c = new Contato(r.nome().trim());
        preencher(c, r);
        c.setResponsavel(refs.responsavel(r.responsavelId()));
        return ContatoDto.de(repo.save(c));
    }

    public ContatoDto atualizar(Long id, ContatoReq r) {
        Contato c = buscar(id);
        c.setNome(r.nome().trim());
        preencher(c, r);
        if (Acesso.veTudo() && r.responsavelId() != null) c.setResponsavel(refs.responsavel(r.responsavelId()));
        return ContatoDto.de(c);
    }

    public void excluir(Long id) {
        Acesso.exigirGestao();
        Contato c = buscar(id);
        tech.vantia.crm.auditoria.AuditoriaService.anotar("EXCLUSAO", "Contato #" + c.getId() + " " + c.getNome());
        if (oportunidades.contarDoContato(id) + atividades.contarDoContato(id) + relacionamentos.contarDoContato(id) > 0) {
            throw new NegocioException(HttpStatus.CONFLICT,
                    "Este contato tem oportunidades, atividades ou relacionamento registrado. Remova os vínculos antes de excluir.");
        }
        repo.delete(c);
    }

    private void preencher(Contato c, ContatoReq r) {
        c.setEmail(Referencias.texto(r.email()));
        c.setTelefone(Referencias.texto(r.telefone()));
        c.setCargo(Referencias.texto(r.cargo()));
        c.setObservacoes(Referencias.texto(r.observacoes()));
        c.setOrganizacao(refs.organizacao(r.organizacaoId()));
        c.setCelular(Referencias.texto(r.celular()));
        c.setRamal(Referencias.texto(r.ramal()));
        c.setDepartamento(Referencias.texto(r.departamento()));
        c.setPapelLegal(Boolean.TRUE.equals(r.papelLegal()));
        c.setPapelCobranca(Boolean.TRUE.equals(r.papelCobranca()));
        c.setPapelAutorizacao(Boolean.TRUE.equals(r.papelAutorizacao()));
        c.setPapelInstalacao(Boolean.TRUE.equals(r.papelInstalacao()));
        c.setExtras(campos.aplicar(tech.vantia.crm.campo.CampoPersonalizado.Entidade.CONTATO, c.getExtras(), r.extras()));
    }

    private Contato buscar(Long id) {
        return repo.buscar(id).orElseThrow(() -> NegocioException.naoEncontrado("Contato"));
    }
}
