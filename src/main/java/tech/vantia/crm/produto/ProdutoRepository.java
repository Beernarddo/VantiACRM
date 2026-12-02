package tech.vantia.crm.produto;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.util.List;
import java.util.Optional;

public interface ProdutoRepository extends JpaRepository<Produto, Long> {

    @Query("select p from Produto p where (:todos = true or p.ativo = true) order by p.ativo desc, lower(p.nome)")
    List<Produto> listar(@Param("todos") boolean incluirInativos);

    @Query("select p from Produto p where p.id = :id")
    Optional<Produto> buscar(@Param("id") Long id);
}
