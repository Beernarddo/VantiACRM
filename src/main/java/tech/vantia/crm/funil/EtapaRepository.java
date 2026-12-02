package tech.vantia.crm.funil;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.util.List;
import java.util.Optional;

public interface EtapaRepository extends JpaRepository<Etapa, Long> {

    @Query("select e from Etapa e order by e.ordem, e.id")
    List<Etapa> emOrdem();

    @Query("select e from Etapa e where e.id = :id")
    Optional<Etapa> buscar(@Param("id") Long id);
}
