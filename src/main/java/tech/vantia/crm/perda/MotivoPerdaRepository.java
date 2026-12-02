package tech.vantia.crm.perda;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;

import java.util.List;

public interface MotivoPerdaRepository extends JpaRepository<MotivoPerda, Long> {

    @Query("select m from MotivoPerda m order by m.ordem, m.id")
    List<MotivoPerda> todos();

    @Query("select m from MotivoPerda m where m.ativo = true order by m.ordem, m.id")
    List<MotivoPerda> ativos();
}
