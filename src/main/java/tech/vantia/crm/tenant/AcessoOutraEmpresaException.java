package tech.vantia.crm.tenant;

import org.springframework.http.HttpStatus;
import tech.vantia.crm.comum.NegocioException;

/** Responde como "não encontrado": quem tenta não fica sabendo que o registro existe. */
public class AcessoOutraEmpresaException extends NegocioException {
    public AcessoOutraEmpresaException() {
        super(HttpStatus.NOT_FOUND, "Não encontrado.");
    }
}
