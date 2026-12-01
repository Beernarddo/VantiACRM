package tech.vantia.crm.comum;

import org.springframework.http.HttpStatus;

/** Erro esperado, com mensagem pronta para mostrar na tela. */
public class NegocioException extends RuntimeException {

    private final HttpStatus status;

    public NegocioException(HttpStatus status, String mensagem) {
        super(mensagem);
        this.status = status;
    }

    public HttpStatus getStatus() {
        return status;
    }

    public static NegocioException naoEncontrado(String oque) {
        return new NegocioException(HttpStatus.NOT_FOUND, oque + " não encontrado.");
    }
}
