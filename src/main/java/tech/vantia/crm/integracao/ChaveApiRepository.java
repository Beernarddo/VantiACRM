package tech.vantia.crm.integracao;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.util.List;
import java.util.Optional;

public interface ChaveApiRepository extends JpaRepository<ChaveApi, Long> {

    /** Usado no filtro, rodando como SISTEMA: a chave é que diz de qual empresa é. */
    @Query("select c from ChaveApi c join fetch c.criadoPor where c.hash = :hash")
    Optional<ChaveApi> porHash(@Param("hash") String hash);

    @Query("select c from ChaveApi c join fetch c.criadoPor order by c.revogada, c.criadoEm desc")
    List<ChaveApi> todas();

    @Query("select c from ChaveApi c where c.id = :id")
    Optional<ChaveApi> buscar(@Param("id") Long id);
}
