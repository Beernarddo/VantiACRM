package tech.vantia.crm.contato;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.util.List;
import java.util.Optional;

public interface ContatoRepository extends JpaRepository<Contato, Long> {

    @Query("select c from Contato c left join fetch c.organizacao where c.id = :id")
    Optional<Contato> buscar(@Param("id") Long id);

    @Query(value = """
            select c from Contato c left join fetch c.organizacao org
            where lower(c.nome) like :q or lower(coalesce(c.email, '')) like :q or coalesce(c.telefone, '') like :q
               or lower(coalesce(org.nome, '')) like :q or lower(coalesce(c.cargo, '')) like :q
               or lower(coalesce(c.departamento, '')) like :q or coalesce(c.buscaTelefones, '') like :tel
            order by lower(c.nome)""",
           countQuery = """
            select count(c) from Contato c left join c.organizacao org
            where lower(c.nome) like :q or lower(coalesce(c.email, '')) like :q or coalesce(c.telefone, '') like :q
               or lower(coalesce(org.nome, '')) like :q or lower(coalesce(c.cargo, '')) like :q
               or lower(coalesce(c.departamento, '')) like :q or coalesce(c.buscaTelefones, '') like :tel""")
    Page<Contato> pesquisar(@Param("q") String q, @Param("tel") String telefoneDigitos, Pageable pagina);

    @Query("select c from Contato c where c.organizacao.id = :orgId order by lower(c.nome)")
    List<Contato> daOrganizacao(@Param("orgId") Long organizacaoId);

    @Query("select count(c) from Contato c where c.organizacao.id = :orgId")
    long contarDaOrganizacao(@Param("orgId") Long organizacaoId);
}
