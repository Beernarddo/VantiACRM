package tech.vantia.crm.usuario;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.util.List;
import java.util.Optional;

/** Toda consulta aqui já vem filtrada pela empresa do usuário logado (ver TenantContext). */
public interface UsuarioRepository extends JpaRepository<Usuario, Long> {

    Optional<Usuario> findByEmail(String email);

    List<Usuario> findAllByOrderByNomeAsc();

    long countByPapelAndAtivoTrue(Papel papel);

    long countByAtivoTrue();

    @Query("select u.id from Usuario u where u.gestorId = :gestorId")
    List<Long> idsDaEquipe(@Param("gestorId") Long gestorId);

    /** Busca por id passando pelo filtro de empresa (usar em vez de findById). */
    @Query("select u from Usuario u where u.id = :id")
    Optional<Usuario> buscar(@Param("id") Long id);
}
