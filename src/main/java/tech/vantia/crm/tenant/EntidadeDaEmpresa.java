package tech.vantia.crm.tenant;

import jakarta.persistence.Column;
import jakarta.persistence.MappedSuperclass;
import org.hibernate.annotations.TenantId;

/**
 * Base de toda entidade que pertence a uma empresa cliente. O Hibernate preenche o
 * empresa_id no insert e o usa como filtro em toda consulta JPQL/Criteria.
 *
 * Consultas nativas (SQL puro) NÃO passam por esse filtro: não use nativeQuery nessas tabelas.
 */
@MappedSuperclass
public abstract class EntidadeDaEmpresa {

    @TenantId
    @Column(name = "empresa_id", nullable = false, updatable = false)
    private Long empresaId;

    public Long getEmpresaId() {
        return empresaId;
    }

    /** Só tem efeito rodando como SISTEMA (cadastro de conta). Numa empresa, o Hibernate impõe a dela. */
    public void setEmpresaId(Long empresaId) {
        this.empresaId = empresaId;
    }
}
