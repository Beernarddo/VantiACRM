package tech.vantia.crm.oportunidade;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.time.LocalDateTime;
import java.util.Collection;
import java.util.List;
import java.util.Optional;

/**
 * Parâmetros "todos"/"resps": escopo de responsáveis visíveis (ver Acesso.Escopo)
 * (é assim que o vendedor fica restrito à própria carteira, ver Acesso).
 */
public interface OportunidadeRepository extends JpaRepository<Oportunidade, Long>,
        org.springframework.data.jpa.repository.JpaSpecificationExecutor<Oportunidade> {

    @Query("select o from Oportunidade o where o.codigoExterno = :codigo")
    Optional<Oportunidade> porCodigoExterno(@Param("codigo") String codigo);

    @Query("select distinct o.produto from Oportunidade o where o.produto is not null order by o.produto")
    List<String> produtos();

    @Query("""
            select o from Oportunidade o join fetch o.etapa join fetch o.responsavel
            left join fetch o.organizacao left join fetch o.contato
            where o.id = :id""")
    Optional<Oportunidade> buscar(@Param("id") Long id);

    @Query("""
            select o from Oportunidade o join fetch o.etapa join fetch o.responsavel left join fetch o.organizacao
            where o.status = tech.vantia.crm.oportunidade.Oportunidade.Status.ABERTA
              and (:todos = true or o.responsavel.id in :resps)
            order by o.atualizadoEm desc""")
    List<Oportunidade> abertas(@Param("todos") boolean todos, @Param("resps") java.util.Collection<Long> resps);

    @Query(value = """
            select o from Oportunidade o join fetch o.etapa join fetch o.responsavel left join fetch o.organizacao org
            where o.status in :status and (:todos = true or o.responsavel.id in :resps)
              and (lower(o.titulo) like :q or lower(coalesce(org.nome, '')) like :q)
            order by o.atualizadoEm desc""",
           countQuery = """
            select count(o) from Oportunidade o left join o.organizacao org
            where o.status in :status and (:todos = true or o.responsavel.id in :resps)
              and (lower(o.titulo) like :q or lower(coalesce(org.nome, '')) like :q)""")
    Page<Oportunidade> pesquisar(@Param("status") Collection<Oportunidade.Status> status, @Param("todos") boolean todos, @Param("resps") java.util.Collection<Long> resps,
                                 @Param("q") String q, Pageable pagina);

    @Query("""
            select o from Oportunidade o join fetch o.etapa join fetch o.responsavel
            where o.organizacao.id = :orgId and (:todos = true or o.responsavel.id in :resps)
            order by o.criadoEm desc""")
    List<Oportunidade> daOrganizacao(@Param("orgId") Long organizacaoId, @Param("todos") boolean todos, @Param("resps") java.util.Collection<Long> resps);

    @Query("""
            select o from Oportunidade o join fetch o.etapa join fetch o.responsavel
            where o.contato.id = :contatoId and (:todos = true or o.responsavel.id in :resps)
            order by o.criadoEm desc""")
    List<Oportunidade> doContato(@Param("contatoId") Long contatoId, @Param("todos") boolean todos, @Param("resps") java.util.Collection<Long> resps);

    @Query("select count(o) from Oportunidade o where o.etapa.id = :etapaId")
    long contarNaEtapa(@Param("etapaId") Long etapaId);

    @Query("select count(o) from Oportunidade o where o.organizacao.id = :orgId")
    long contarDaOrganizacao(@Param("orgId") Long organizacaoId);

    @Query("select count(o) from Oportunidade o where o.contato.id = :contatoId")
    long contarDoContato(@Param("contatoId") Long contatoId);

    /** Fechadas (ganhas/perdidas) no período, para painel e relatórios. */
    @Query("""
            select o from Oportunidade o join fetch o.responsavel
            where o.status in :status and o.fechadaEm >= :de and o.fechadaEm < :ate
              and (:todos = true or o.responsavel.id in :resps)""")
    List<Oportunidade> fechadasNoPeriodo(@Param("status") Collection<Oportunidade.Status> status,
                                         @Param("de") LocalDateTime de, @Param("ate") LocalDateTime ate,
                                         @Param("todos") boolean todos, @Param("resps") java.util.Collection<Long> resps);

    @Query("""
            select o from Oportunidade o join fetch o.responsavel
            where o.criadoEm >= :de and o.criadoEm < :ate and (:todos = true or o.responsavel.id in :resps)""")
    List<Oportunidade> criadasNoPeriodo(@Param("de") LocalDateTime de, @Param("ate") LocalDateTime ate,
                                        @Param("todos") boolean todos, @Param("resps") java.util.Collection<Long> resps);

    /** Descontos aguardando aprovação, para a gestão. */
    @Query("""
            select o from Oportunidade o join fetch o.etapa join fetch o.responsavel left join fetch o.organizacao
            where o.aprovacao = tech.vantia.crm.oportunidade.Oportunidade.Aprovacao.PENDENTE
              and o.status = tech.vantia.crm.oportunidade.Oportunidade.Status.ABERTA
              and (:todos = true or o.responsavel.id in :resps) order by o.atualizadoEm""")
    List<Oportunidade> aprovacoesPendentes(@Param("todos") boolean todos, @Param("resps") Collection<Long> resps);

    /** Descontos recusados das oportunidades abertas de uma pessoa (sino do vendedor). */
    @Query("""
            select o from Oportunidade o
            where o.aprovacao = tech.vantia.crm.oportunidade.Oportunidade.Aprovacao.RECUSADA
              and o.status = tech.vantia.crm.oportunidade.Oportunidade.Status.ABERTA and o.responsavel.id = :id""")
    List<Oportunidade> descontosRecusadosDe(@Param("id") Long usuarioId);

    /** Previsão: abertas com previsão de fechamento no período (e, se pedido, as vencidas antes dele). */
    @Query("""
            select o from Oportunidade o join fetch o.etapa join fetch o.responsavel left join fetch o.organizacao
            where o.status = tech.vantia.crm.oportunidade.Oportunidade.Status.ABERTA
              and o.previsaoFechamento is not null and o.previsaoFechamento <= :ate
              and (o.previsaoFechamento >= :de or :vencidas = true)
              and (:todos = true or o.responsavel.id in :resps)
            order by o.previsaoFechamento, o.id""")
    List<Oportunidade> abertasComPrevisao(@Param("de") java.time.LocalDate de, @Param("ate") java.time.LocalDate ate,
                                          @Param("vencidas") boolean vencidas, @Param("todos") boolean todos,
                                          @Param("resps") Collection<Long> resps);

    @Query("""
            select o from Oportunidade o join fetch o.etapa join fetch o.responsavel left join fetch o.organizacao
            where o.status = tech.vantia.crm.oportunidade.Oportunidade.Status.GANHA
              and o.fechadaEm >= :de and o.fechadaEm < :ate and (:todos = true or o.responsavel.id in :resps)
            order by o.fechadaEm""")
    List<Oportunidade> ganhasEntre(@Param("de") LocalDateTime de, @Param("ate") LocalDateTime ate,
                                   @Param("todos") boolean todos, @Param("resps") Collection<Long> resps);

    @Query("""
            select count(o) from Oportunidade o
            where o.status = tech.vantia.crm.oportunidade.Oportunidade.Status.ABERTA and o.previsaoFechamento is null
              and (:todos = true or o.responsavel.id in :resps)""")
    long abertasSemPrevisao(@Param("todos") boolean todos, @Param("resps") Collection<Long> resps);

    /** Totais de um grupo de empresas (matriz + filiais): [status, quantidade, soma do valor]. */
    @Query("""
            select o.status, count(o), coalesce(sum(o.valor), 0) from Oportunidade o
            where o.organizacao.id in :orgs and (:todos = true or o.responsavel.id in :resps) group by o.status""")
    List<Object[]> totaisDasEmpresas(@Param("orgs") Collection<Long> orgs, @Param("todos") boolean todos,
                                     @Param("resps") Collection<Long> resps);
}
