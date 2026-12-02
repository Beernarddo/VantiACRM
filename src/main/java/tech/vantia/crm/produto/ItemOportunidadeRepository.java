package tech.vantia.crm.produto;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.util.List;

public interface ItemOportunidadeRepository extends JpaRepository<ItemOportunidade, Long> {

    @Query("select i from ItemOportunidade i left join fetch i.produto where i.oportunidade.id = :opId order by i.ordem, i.id")
    List<ItemOportunidade> daOportunidade(@Param("opId") Long oportunidadeId);
}
