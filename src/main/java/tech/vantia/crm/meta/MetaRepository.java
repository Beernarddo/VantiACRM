package tech.vantia.crm.meta;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.util.List;

public interface MetaRepository extends JpaRepository<Meta, Long> {

    @Query("select m from Meta m where m.mes = :mes")
    List<Meta> doMes(@Param("mes") String mes);
}
