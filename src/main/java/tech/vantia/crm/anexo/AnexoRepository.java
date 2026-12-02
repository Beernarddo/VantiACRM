package tech.vantia.crm.anexo;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.util.List;
import java.util.Optional;

public interface AnexoRepository extends JpaRepository<Anexo, Long> {

    /** Lista sem carregar o conteúdo (consulta por construtor). */
    @Query("""
            select new tech.vantia.crm.anexo.AnexoService$AnexoDto(a.id, a.nome, a.tipo, a.tamanho, u.id, u.nome, a.criadoEm)
            from Anexo a join a.usuario u where a.organizacao.id = :id order by a.criadoEm desc""")
    List<AnexoService.AnexoDto> listaDaOrganizacao(@Param("id") Long organizacaoId);

    @Query("""
            select new tech.vantia.crm.anexo.AnexoService$AnexoDto(a.id, a.nome, a.tipo, a.tamanho, u.id, u.nome, a.criadoEm)
            from Anexo a join a.usuario u where a.oportunidade.id = :id order by a.criadoEm desc""")
    List<AnexoService.AnexoDto> listaDaOportunidade(@Param("id") Long oportunidadeId);

    @Query("select a from Anexo a join fetch a.usuario left join fetch a.organizacao left join fetch a.oportunidade where a.id = :id")
    Optional<Anexo> buscar(@Param("id") Long id);

    @Query("select coalesce(sum(a.tamanho), 0) from Anexo a")
    long espacoUsado();

    @Modifying
    @Query("delete from Anexo a where a.oportunidade.id = :id")
    void apagarDaOportunidade(@Param("id") Long oportunidadeId);

    @Modifying
    @Query("delete from Anexo a where a.organizacao.id = :id")
    void apagarDaOrganizacao(@Param("id") Long organizacaoId);

    @Modifying
    @Query("update Anexo a set a.organizacao.id = :destino where a.organizacao.id = :origem")
    int moverOrganizacao(@Param("origem") Long origem, @Param("destino") Long destino);
}
