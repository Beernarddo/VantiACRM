package tech.vantia.crm.distribuicao;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;

import java.util.List;

public interface RegraDistribuicaoRepository extends JpaRepository<RegraDistribuicao, Long> {

    @Query("select r from RegraDistribuicao r order by r.ordem, r.id")
    List<RegraDistribuicao> todas();
}
