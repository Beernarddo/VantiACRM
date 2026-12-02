package tech.vantia.crm.lead;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;

import java.util.List;

public interface RegraPontuacaoRepository extends JpaRepository<RegraPontuacao, Long> {

    @Query("select r from RegraPontuacao r order by r.ordem, r.id")
    List<RegraPontuacao> todas();
}
