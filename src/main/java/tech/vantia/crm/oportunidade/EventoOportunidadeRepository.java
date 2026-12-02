package tech.vantia.crm.oportunidade;

import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.time.LocalDateTime;
import java.util.Collection;
import java.util.List;

public interface EventoOportunidadeRepository extends JpaRepository<EventoOportunidade, Long> {

    @Query("""
            select e from EventoOportunidade e
            where e.criadoEm >= :de and e.criadoEm < :ate and (:todos = true or e.responsavelId in :resps)
            order by e.criadoEm desc, e.id desc""")
    List<EventoOportunidade> entre(@Param("de") LocalDateTime de, @Param("ate") LocalDateTime ate,
                                   @Param("todos") boolean todos, @Param("resps") Collection<Long> resps, Pageable pagina);

    @Modifying
    @Query("delete from EventoOportunidade e where e.oportunidadeId = :id")
    void apagarDaOportunidade(@Param("id") Long id);
}
