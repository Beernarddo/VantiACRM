package tech.vantia.crm.previsao;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.util.List;
import java.util.Optional;

public interface AjustePrevisaoRepository extends JpaRepository<AjustePrevisao, Long> {

    @Query("select a from AjustePrevisao a where a.mes = :mes")
    List<AjustePrevisao> doMes(@Param("mes") String mes);

    @Query("select a from AjustePrevisao a where a.mes = :mes and a.usuarioId = :usuario")
    Optional<AjustePrevisao> de(@Param("mes") String mes, @Param("usuario") Long usuarioId);
}
