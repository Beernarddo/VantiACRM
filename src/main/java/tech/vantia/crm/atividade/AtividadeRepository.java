package tech.vantia.crm.atividade;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.time.LocalDateTime;
import java.util.List;
import java.util.Optional;

/** "todos"/"resps": escopo de responsáveis visíveis (ver Acesso.Escopo). */
public interface AtividadeRepository extends JpaRepository<Atividade, Long> {

    String JUNTA = """
            select a from Atividade a join fetch a.responsavel
            left join fetch a.oportunidade left join fetch a.contato left join fetch a.organizacao
            """;

    @Query(JUNTA + "where a.id = :id")
    Optional<Atividade> buscar(@Param("id") Long id);

    /** Pendentes com prazo entre de e ate. */
    @Query(value = JUNTA + """
            where a.concluida = false and a.prazo >= :de and a.prazo < :ate and (:todos = true or a.responsavel.id in :resps)
            order by a.prazo""",
           countQuery = """
            select count(a) from Atividade a
            where a.concluida = false and a.prazo >= :de and a.prazo < :ate and (:todos = true or a.responsavel.id in :resps)""")
    Page<Atividade> pendentesEntre(@Param("de") LocalDateTime de, @Param("ate") LocalDateTime ate,
                                   @Param("todos") boolean todos, @Param("resps") java.util.Collection<Long> resps, Pageable pagina);

    @Query(value = JUNTA + """
            where a.concluida = false and a.prazo is null and (:todos = true or a.responsavel.id in :resps)
            order by a.criadoEm desc""",
           countQuery = """
            select count(a) from Atividade a
            where a.concluida = false and a.prazo is null and (:todos = true or a.responsavel.id in :resps)""")
    Page<Atividade> pendentesSemPrazo(@Param("todos") boolean todos, @Param("resps") java.util.Collection<Long> resps, Pageable pagina);

    @Query(value = JUNTA + """
            where a.concluida = true and (:todos = true or a.responsavel.id in :resps)
            order by a.concluidaEm desc""",
           countQuery = """
            select count(a) from Atividade a where a.concluida = true and (:todos = true or a.responsavel.id in :resps)""")
    Page<Atividade> concluidas(@Param("todos") boolean todos, @Param("resps") java.util.Collection<Long> resps, Pageable pagina);

    @Query("""
            select count(a) from Atividade a
            where a.concluida = false and a.prazo < :agora and (:todos = true or a.responsavel.id in :resps)""")
    long contarAtrasadas(@Param("agora") LocalDateTime agora, @Param("todos") boolean todos, @Param("resps") java.util.Collection<Long> resps);

    @Query(JUNTA + "where a.oportunidade.id = :id and (:todos = true or a.responsavel.id in :resps) order by a.concluida, a.prazo, a.criadoEm desc")
    List<Atividade> daOportunidade(@Param("id") Long id, @Param("todos") boolean todos, @Param("resps") java.util.Collection<Long> resps);

    @Query(JUNTA + "where a.contato.id = :id and (:todos = true or a.responsavel.id in :resps) order by a.concluida, a.prazo, a.criadoEm desc")
    List<Atividade> doContato(@Param("id") Long id, @Param("todos") boolean todos, @Param("resps") java.util.Collection<Long> resps);

    @Query(JUNTA + "where a.organizacao.id = :id and (:todos = true or a.responsavel.id in :resps) order by a.concluida, a.prazo, a.criadoEm desc")
    List<Atividade> daOrganizacao(@Param("id") Long id, @Param("todos") boolean todos, @Param("resps") java.util.Collection<Long> resps);

    /**
     * Calendário: o que tem prazo no intervalo, mais o que foi registrado sem prazo (nota,
     * ligação feita) e concluído no intervalo.
     */
    @Query(JUNTA + """
            where (:todos = true or a.responsavel.id in :resps)
              and ((a.prazo >= :de and a.prazo < :ate)
                   or (a.prazo is null and a.concluida = true and a.concluidaEm >= :de and a.concluidaEm < :ate))
            order by a.prazo, a.concluidaEm""")
    List<Atividade> doCalendario(@Param("de") LocalDateTime de, @Param("ate") LocalDateTime ate, @Param("todos") boolean todos, @Param("resps") java.util.Collection<Long> resps);

    @Query("select count(a) from Atividade a where a.contato.id = :id")
    long contarDoContato(@Param("id") Long id);

    @Query("select count(a) from Atividade a where a.organizacao.id = :id")
    long contarDaOrganizacao(@Param("id") Long id);

    @Query("""
            select a from Atividade a join fetch a.responsavel
            where a.concluida = true and a.concluidaEm >= :de and a.concluidaEm < :ate and (:todos = true or a.responsavel.id in :resps)""")
    List<Atividade> concluidasNoPeriodo(@Param("de") LocalDateTime de, @Param("ate") LocalDateTime ate, @Param("todos") boolean todos, @Param("resps") java.util.Collection<Long> resps);

    /** Por oportunidade: [id, última concluída, próximo prazo pendente, quantas pendentes]. */
    @Query("""
            select a.oportunidade.id, max(a.concluidaEm),
                   min(case when a.concluida = false then a.prazo end),
                   sum(case when a.concluida = false then 1 else 0 end)
            from Atividade a where a.oportunidade.id in :ids group by a.oportunidade.id""")
    List<Object[]> resumoPorOportunidade(@Param("ids") java.util.Collection<Long> ids);
}
