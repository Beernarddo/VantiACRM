package tech.vantia.crm.relacionamento;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.util.List;

public interface OrganizacaoAlteracaoRepository extends JpaRepository<OrganizacaoAlteracao, Long> {

    @Query("select a from OrganizacaoAlteracao a join fetch a.usuario where a.organizacao.id = :orgId order by a.criadoEm desc, a.id desc")
    List<OrganizacaoAlteracao> daOrganizacao(@Param("orgId") Long organizacaoId);
}
