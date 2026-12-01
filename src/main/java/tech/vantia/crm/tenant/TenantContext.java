package tech.vantia.crm.tenant;

import org.springframework.transaction.support.TransactionSynchronizationManager;

import java.util.function.Supplier;

/**
 * Empresa da requisição atual. O {@link TenantResolver} entrega este valor ao Hibernate, que
 * filtra sozinho toda consulta a entidades {@link EntidadeDaEmpresa} e grava o empresa_id
 * nos inserts. Ninguém precisa lembrar de escrever "where empresa_id = ?".
 *
 * Sem empresa definida, o valor é {@link #NENHUMA}: as consultas não enxergam nada.
 * {@link #SISTEMA} enxerga todas as empresas e só existe para o login e o cadastro.
 */
public final class TenantContext {

    public static final long SISTEMA = 0L;
    public static final long NENHUMA = -1L;

    private static final ThreadLocal<Long> ATUAL = new ThreadLocal<>();

    private TenantContext() { }

    public static Long atual() {
        Long v = ATUAL.get();
        return v == null ? NENHUMA : v;
    }

    public static void definir(long empresaId) {
        ATUAL.set(empresaId);
    }

    public static void limpar() {
        ATUAL.remove();
    }

    /** Roda como "sistema" (todas as empresas). Use só no login e no cadastro de conta. */
    public static <T> T comoSistema(Supplier<T> acao) {
        return comoEmpresa(SISTEMA, acao);
    }

    public static <T> T comoEmpresa(long empresaId, Supplier<T> acao) {
        // O Hibernate fixa a empresa quando abre a sessão. Trocar no meio de uma transação
        // não teria efeito nenhum, e o código pareceria certo. Por isso é proibido.
        if (TransactionSynchronizationManager.isActualTransactionActive()) {
            throw new IllegalStateException("Troca de empresa dentro de uma transação aberta");
        }
        Long anterior = ATUAL.get();
        ATUAL.set(empresaId);
        try {
            return acao.get();
        } finally {
            if (anterior == null) ATUAL.remove(); else ATUAL.set(anterior);
        }
    }
}
