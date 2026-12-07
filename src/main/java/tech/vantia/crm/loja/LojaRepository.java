package tech.vantia.crm.loja;

import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.util.List;
import java.util.Optional;

public interface LojaRepository extends JpaRepository<Loja, Long> {

    @Query("select l from Loja l left join fetch l.etapa left join fetch l.responsavel order by l.criadoEm")
    List<Loja> todas();

    @Query("select l from Loja l where l.id = :id")
    Optional<Loja> buscar(@Param("id") Long id);

    /** Webhook, rodando como SISTEMA. */
    @Query("select l from Loja l join fetch l.criadoPor where l.chave = :chave")
    Optional<Loja> porChave(@Param("chave") String chave);

    @Query("select e from LojaEvento e where e.lojaId = :lojaId order by e.recebidoEm desc, e.id desc")
    List<LojaEvento> eventos(@Param("lojaId") Long lojaId, Pageable limite);
}
