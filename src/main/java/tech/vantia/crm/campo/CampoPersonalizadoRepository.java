package tech.vantia.crm.campo;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.util.List;
import java.util.Optional;

public interface CampoPersonalizadoRepository extends JpaRepository<CampoPersonalizado, Long> {

    @Query("select c from CampoPersonalizado c where c.entidade = :entidade and c.ativo = true order by c.ordem, c.id")
    List<CampoPersonalizado> ativos(@Param("entidade") CampoPersonalizado.Entidade entidade);

    @Query("select c from CampoPersonalizado c where c.ativo = true order by c.entidade, c.ordem, c.id")
    List<CampoPersonalizado> todosAtivos();

    @Query("select c from CampoPersonalizado c where c.id = :id")
    Optional<CampoPersonalizado> buscar(@Param("id") Long id);

    @Query("select count(c) from CampoPersonalizado c where c.entidade = :entidade and c.ativo = true")
    long contarAtivos(@Param("entidade") CampoPersonalizado.Entidade entidade);
}
