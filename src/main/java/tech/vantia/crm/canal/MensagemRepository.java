package tech.vantia.crm.canal;

import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.util.List;
import java.util.Optional;

public interface MensagemRepository extends JpaRepository<Mensagem, Long> {

    @Query("""
            select m from Mensagem m left join fetch m.contato left join fetch m.usuario
            order by m.criadoEm desc, m.id desc""")
    List<Mensagem> recentes(Pageable limite);

    @Query("""
            select m from Mensagem m left join fetch m.contato left join fetch m.usuario
            where m.numero = :numero order by m.criadoEm asc, m.id asc""")
    List<Mensagem> doNumero(@Param("numero") String numero);

    @Query("select m from Mensagem m where m.idExterno = :id")
    Optional<Mensagem> porIdExterno(@Param("id") String idExterno);

    @Query("""
            select m from Mensagem m left join fetch m.usuario
            where m.numero = :numero and m.direcao = tech.vantia.crm.canal.Mensagem.Direcao.ENVIADA
            order by m.criadoEm desc""")
    List<Mensagem> ultimasEnviadas(@Param("numero") String numero, Pageable limite);

    @Query("""
            select m from Mensagem m left join fetch m.contato left join fetch m.usuario
            where m.lida = false order by m.criadoEm desc""")
    List<Mensagem> naoLidas();

    @Query("select count(m) from Mensagem m where m.contato.id = :contatoId")
    long contarDoContato(@Param("contatoId") Long contatoId);
}
