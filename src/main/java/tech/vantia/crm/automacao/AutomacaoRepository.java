package tech.vantia.crm.automacao;

import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import tech.vantia.crm.lead.Lead;
import tech.vantia.crm.oportunidade.Oportunidade;
import tech.vantia.crm.organizacao.Organizacao;

import java.time.LocalDateTime;
import java.util.List;
import java.util.Optional;

public interface AutomacaoRepository extends JpaRepository<Automacao, Long> {

    @Query("select a from Automacao a order by a.tipo, a.id")
    List<Automacao> todas();

    @Query("select a from Automacao a where a.ativo = true and a.tipo = :tipo")
    List<Automacao> ativas(@Param("tipo") Automacao.Tipo tipo);

    @Query("select a from Automacao a where a.id = :id")
    Optional<Automacao> buscar(@Param("id") Long id);

    @Query("select count(e) > 0 from AutomacaoExecucao e where e.automacaoId = :a and e.alvoId = :alvo and e.chave = :chave")
    boolean jaExecutou(@Param("a") Long automacaoId, @Param("alvo") Long alvoId, @Param("chave") String chave);

    @Query("""
            select l from Lead l join fetch l.responsavel r
            where r.ativo = true and l.status in (tech.vantia.crm.lead.Lead.Status.NOVO, tech.vantia.crm.lead.Lead.Status.EM_CONTATO)
              and l.atualizadoEm < :corte order by l.atualizadoEm""")
    List<Lead> leadsParados(@Param("corte") LocalDateTime corte, Pageable pagina);

    @Query("""
            select o from Oportunidade o join fetch o.responsavel r left join fetch o.organizacao
            where r.ativo = true and o.status = tech.vantia.crm.oportunidade.Oportunidade.Status.ABERTA
              and o.atualizadoEm < :corte order by o.atualizadoEm""")
    List<Oportunidade> oportunidadesParadas(@Param("corte") LocalDateTime corte, Pageable pagina);

    @Query("""
            select o from Organizacao o join fetch o.responsavel r
            where r.ativo = true and o.periodicidade is not null
              and o.situacao = tech.vantia.crm.organizacao.Organizacao.Situacao.CLIENTE""")
    List<Organizacao> clientesComPeriodicidade();
}
