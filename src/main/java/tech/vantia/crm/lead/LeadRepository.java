package tech.vantia.crm.lead;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.JpaSpecificationExecutor;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.util.List;
import java.util.Optional;

public interface LeadRepository extends JpaRepository<Lead, Long>, JpaSpecificationExecutor<Lead> {

    @Query("select l from Lead l join fetch l.responsavel left join fetch l.organizacao where l.id = :id")
    Optional<Lead> buscar(@Param("id") Long id);

    @Query("select l from Lead l where l.oportunidadeId = :opId")
    List<Lead> daOportunidade(@Param("opId") Long oportunidadeId);

    @Query("select l from Lead l where l.codigoExterno = :codigo")
    Optional<Lead> porCodigoExterno(@Param("codigo") String codigo);

    @Query("select distinct l.interesse from Lead l where l.interesse is not null order by l.interesse")
    List<String> interesses();

    @Query("select distinct l.campanha from Lead l where l.campanha is not null order by l.campanha")
    List<String> campanhas();

    @Query("select l from Lead l where l.responsavel.id = :id and l.status = tech.vantia.crm.lead.Lead.Status.NOVO order by l.criadoEm desc")
    List<Lead> novosDe(@Param("id") Long responsavelId, org.springframework.data.domain.Pageable pagina);
}
