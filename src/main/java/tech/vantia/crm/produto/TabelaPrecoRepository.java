package tech.vantia.crm.produto;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.util.List;
import java.util.Optional;

public interface TabelaPrecoRepository extends JpaRepository<TabelaPreco, Long> {

    @Query("select t from TabelaPreco t left join fetch t.atualizadoPor where t.ativo = true order by lower(t.nome)")
    List<TabelaPreco> ativas();

    @Query("select t from TabelaPreco t left join fetch t.atualizadoPor where t.id = :id and t.ativo = true")
    Optional<TabelaPreco> buscar(@Param("id") Long id);
}
