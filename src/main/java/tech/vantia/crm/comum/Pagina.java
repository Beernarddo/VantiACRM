package tech.vantia.crm.comum;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;

import java.util.List;
import java.util.function.Function;

/** Página de resultados. "pagina" começa em 0. */
public record Pagina<T>(List<T> itens, int pagina, int totalPaginas, long total) {

    public static final int TAMANHO = 50;

    public static Pageable pedir(Integer pagina) {
        return PageRequest.of(pagina == null || pagina < 0 ? 0 : pagina, TAMANHO);
    }

    public static <E, T> Pagina<T> de(Page<E> p, Function<E, T> mapa) {
        return new Pagina<>(p.getContent().stream().map(mapa).toList(), p.getNumber(), p.getTotalPages(), p.getTotalElements());
    }

    /** Texto de busca para "like": minúsculo, com % nas pontas. Vazio vira "%" (tudo). */
    public static String like(String q) {
        if (q == null || q.isBlank()) return "%";
        String limpo = q.trim().toLowerCase().replace("\\", "").replace("%", "").replace("_", "");
        return "%" + limpo + "%";
    }
}
