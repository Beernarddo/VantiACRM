package tech.vantia.crm.canal;

/** Telefones do Brasil como o WhatsApp usa: 55 + DDD + número (o 9 do celular pode vir ou não). */
public final class Telefones {

    private Telefones() { }

    public static String digitos(String s) {
        return s == null ? "" : s.replaceAll("\\D", "");
    }

    /** Número para mandar à API: com 55 na frente quando vier só DDD + número. */
    public static String paraWhatsapp(String s) {
        String d = digitos(s).replaceFirst("^0+", "");
        if (d.length() == 10 || d.length() == 11) d = "55" + d;
        return d;
    }

    /** Mesmo telefone? Compara DDD e os 8 últimos dígitos (ignora o 55 e o 9 extra do celular). */
    public static boolean mesmo(String a, String b) {
        String x = local(a), y = local(b);
        if (x.length() < 10 || y.length() < 10) return !x.isEmpty() && x.equals(y);
        return x.substring(0, 2).equals(y.substring(0, 2)) && x.substring(x.length() - 8).equals(y.substring(y.length() - 8));
    }

    /** Últimos 8 dígitos (para pré-filtrar no banco). */
    public static String final8(String s) {
        String d = digitos(s);
        return d.length() <= 8 ? d : d.substring(d.length() - 8);
    }

    private static String local(String s) {
        String d = digitos(s).replaceFirst("^0+", "");
        if (d.length() >= 12 && d.startsWith("55")) d = d.substring(2);
        return d;
    }
}
