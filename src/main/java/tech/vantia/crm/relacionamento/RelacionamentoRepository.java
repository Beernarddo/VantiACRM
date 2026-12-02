package tech.vantia.crm.relacionamento;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.time.LocalDate;
import java.util.List;
import java.util.Optional;

public interface RelacionamentoRepository extends JpaRepository<Relacionamento, Long> {

    @Query("""
            select r from Relacionamento r join fetch r.usuario left join fetch r.contato
            where r.organizacao.id = :orgId order by r.data desc, r.id desc""")
    List<Relacionamento> daOrganizacao(@Param("orgId") Long organizacaoId);

    @Query("select r from Relacionamento r join fetch r.organizacao join fetch r.usuario where r.id = :id")
    Optional<Relacionamento> buscar(@Param("id") Long id);

    @Query("select max(r.data) from Relacionamento r where r.organizacao.id = :orgId")
    LocalDate ultimaData(@Param("orgId") Long organizacaoId);

    @Query("select count(r) from Relacionamento r where r.organizacao.id = :orgId")
    long contarDaOrganizacao(@Param("orgId") Long organizacaoId);

    @Query("select count(r) from Relacionamento r where r.contato.id = :contatoId")
    long contarDoContato(@Param("contatoId") Long contatoId);
}
