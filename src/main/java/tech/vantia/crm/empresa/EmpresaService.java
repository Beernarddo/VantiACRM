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

    public record EmpresaDto(Long id, String nome, String documento) {
        static EmpresaDto de(Empresa e) {
            return new EmpresaDto(e.getId(), e.getNome(), e.getDocumento());
        }
    }

    private final EmpresaRepository repo;

    public EmpresaService(EmpresaRepository repo) {
        this.repo = repo;
    }

    @Transactional(readOnly = true)
    public EmpresaDto minha() {
        return EmpresaDto.de(daEmpresaLogada());
    }

    public EmpresaDto atualizar(String nome, String documento) {
        Empresa e = daEmpresaLogada();
        if (nome != null && !nome.isBlank()) e.setNome(nome.trim());
        if (documento != null) {
            String so = documento.replaceAll("\\D", "");
            e.setDocumento(so.isEmpty() ? null : so);
        }
        return EmpresaDto.de(e);
    }

    private Empresa daEmpresaLogada() {
        return repo.findById(UsuarioLogado.atual().empresaId())
                .orElseThrow(() -> NegocioException.naoEncontrado("Empresa"));
    }
}
