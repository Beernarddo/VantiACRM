package tech.vantia.crm.integracao;

import tech.vantia.crm.comum.NegocioException;
import org.springframework.http.HttpStatus;

import java.math.BigDecimal;
import java.text.Normalizer;
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.List;

/** Conversões tolerantes para dados que chegam de fora (planilha brasileira, outro CRM). */
public final class Texto {

    private Texto() { }

    /** "Razão Social" -> "razaosocial". */
    public static String chave(String s) {
        if (s == null) return "";
        String semAcento = Normalizer.normalize(s, Normalizer.Form.NFD).replaceAll("\\p{M}", "");
        return semAcento.toLowerCase().replaceAll("[^a-z0-9]", "");
    }

    public static String limpo(String s) {
        if (s == null) return null;
        String t = s.trim();
        return t.isEmpty() ? null : t;
    }

    /** "R$ 1.200,50", "1200.50", "1,200.50" -> 1200.50. */
    public static BigDecimal numero(String s, String campo) {
        String t = limpo(s);
        if (t == null) return null;
        t = t.replaceAll("[^0-9,.-]", "");
        if (t.isEmpty()) return null;
        int virgula = t.lastIndexOf(','), ponto = t.lastIndexOf('.');
        if (virgula >= 0 && ponto >= 0) {
            t = virgula > ponto ? t.replace(".", "").replace(',', '.') : t.replace(",", "");
        } else if (virgula >= 0) {
            t = t.replace(".", "").replace(',', '.');
        } else if (ponto >= 0 && t.matches("-?\\d{1,3}(\\.\\d{3})+")) {
            t = t.replace(".", ""); // 1.200 = mil e duzentos
        }
        try {
            return new BigDecimal(t);
        } catch (NumberFormatException e) {
            throw invalido("Valor inválido em \"" + campo + "\": " + s);
        }
    }

    private static final List<DateTimeFormatter> DATAS = List.of(
            DateTimeFormatter.ISO_LOCAL_DATE, DateTimeFormatter.ofPattern("dd/MM/yyyy"),
            DateTimeFormatter.ofPattern("d/M/yyyy"), DateTimeFormatter.ofPattern("dd/MM/yy"),
            DateTimeFormatter.ofPattern("dd-MM-yyyy"), DateTimeFormatter.ofPattern("dd.MM.yyyy"));

    public static LocalDate data(String s, String campo) {
        String t = limpo(s);
        if (t == null) return null;
        if (t.length() > 10 && t.charAt(4) == '-') t = t.substring(0, 10); // 2026-12-01T10:00:00
        for (DateTimeFormatter f : DATAS) {
            try { return LocalDate.parse(t, f); } catch (DateTimeParseException ignorada) { }
        }
        throw invalido("Data inválida em \"" + campo + "\": " + s + " (use dd/mm/aaaa ou aaaa-mm-dd)");
    }

    public static NegocioException invalido(String msg) {
        return new NegocioException(HttpStatus.BAD_REQUEST, msg);
    }
}
