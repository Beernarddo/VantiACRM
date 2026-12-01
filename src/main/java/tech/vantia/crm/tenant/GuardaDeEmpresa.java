package tech.vantia.crm.tenant;

import jakarta.persistence.EntityManagerFactory;
import org.hibernate.engine.spi.SessionFactoryImplementor;
import org.hibernate.event.service.spi.EventListenerRegistry;
import org.hibernate.event.spi.EventType;
import org.hibernate.event.spi.PostLoadEvent;
import org.hibernate.event.spi.PostLoadEventListener;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

import java.util.Objects;

/**
 * Segunda trava do isolamento. O filtro do @TenantId cobre as consultas, mas NÃO cobre a carga
 * direta por id (findById, getReferenceById, relacionamentos @ManyToOne). Esta guarda confere
 * toda entidade que sai do banco: se for de outra empresa, a operação falha como "não encontrado".
 */
@Component
public class GuardaDeEmpresa implements PostLoadEventListener {

    private static final Logger log = LoggerFactory.getLogger(GuardaDeEmpresa.class);

    public GuardaDeEmpresa(EntityManagerFactory emf) {
        emf.unwrap(SessionFactoryImplementor.class)
                .getServiceRegistry()
                .getService(EventListenerRegistry.class)
                .appendListeners(EventType.POST_LOAD, this);
    }

    @Override
    public void onPostLoad(PostLoadEvent event) {
        if (!(event.getEntity() instanceof EntidadeDaEmpresa entidade)) return;
        Object empresaDaSessao = event.getSession().getTenantIdentifierValue();
        if (Objects.equals(empresaDaSessao, TenantContext.SISTEMA)) return;
        if (!Objects.equals(entidade.getEmpresaId(), empresaDaSessao)) {
            log.warn("BLOQUEADO: empresa {} tentou carregar {} da empresa {}",
                    empresaDaSessao, entidade.getClass().getSimpleName(), entidade.getEmpresaId());
            throw new AcessoOutraEmpresaException();
        }
    }
}
