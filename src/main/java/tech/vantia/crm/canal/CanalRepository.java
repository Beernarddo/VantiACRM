package tech.vantia.crm.canal;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.util.Optional;

public interface CanalRepository extends JpaRepository<Canal, Long> {

    @Query("select c from Canal c where c.tipo = :tipo")
    Optional<Canal> doTipo(@Param("tipo") Canal.Tipo tipo);

    /** Usado pelo webhook, rodando como SISTEMA (ainda sem empresa). */
    @Query("select c from Canal c where c.chave = :chave")
    Optional<Canal> porChave(@Param("chave") String chave);
}
