package tech.vantia.crm.oportunidade;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.util.List;

public interface HistoricoOportunidadeRepository extends JpaRepository<HistoricoOportunidade, Long> {

    @Query("select h from HistoricoOportunidade h join fetch h.usuario where h.oportunidade.id = :opId order by h.criadoEm desc, h.id desc")
    List<HistoricoOportunidade> daOportunidade(@Param("opId") Long oportunidadeId);
}
