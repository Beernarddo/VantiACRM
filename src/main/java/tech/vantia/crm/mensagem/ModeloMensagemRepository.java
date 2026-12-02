package tech.vantia.crm.mensagem;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.util.List;
import java.util.Optional;

public interface ModeloMensagemRepository extends JpaRepository<ModeloMensagem, Long> {

    @Query("select m from ModeloMensagem m where m.ativo = true order by m.canal, lower(m.nome)")
    List<ModeloMensagem> ativos();

    @Query("select m from ModeloMensagem m where m.id = :id")
    Optional<ModeloMensagem> buscar(@Param("id") Long id);
}
