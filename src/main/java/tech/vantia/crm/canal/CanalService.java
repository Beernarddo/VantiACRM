package tech.vantia.crm.canal;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import tech.vantia.crm.auditoria.AuditoriaService;
import tech.vantia.crm.comum.Cofre;
import tech.vantia.crm.comum.EmailService;
import tech.vantia.crm.comum.NegocioException;

import java.util.LinkedHashMap;
import java.util.Map;

/**
 * Configuração dos canais da empresa (Configurações › WhatsApp e e-mail, só administrador).
 * Os segredos ficam cifrados e nunca voltam para a tela: só os 4 últimos caracteres.
 */
@Service
@Transactional
public class CanalService {

    /** API oficial do WhatsApp (WhatsApp Business Platform / Cloud API da Meta). */
    public record Whatsapp(String phoneNumberId, String token, String appSecret, String verifyToken, String numero) { }

    /** modo VANTIA = SMTP da Vantia (responder-para = o vendedor); PROPRIO = servidor da empresa. */
    public record Email(String modo, String host, Integer porta, String usuario, String senha, String remetente,
                        Boolean tls, String nomeRemetente) { }

    public record CanalDto(Canal.Tipo tipo, boolean ativo, boolean configurado, String webhookUrl, String verifyToken,
                           Map<String, Object> dados) { }

    private static final ObjectMapper JSON = new ObjectMapper();

    private final CanalRepository repo;
    private final Cofre cofre;
    private final EmailService email;
    private final String urlPublica;

    public CanalService(CanalRepository repo, Cofre cofre, EmailService email, @Value("${vantia.url-publica}") String urlPublica) {
        this.repo = repo;
        this.cofre = cofre;
        this.email = email;
        this.urlPublica = urlPublica.replaceAll("/+$", "");
    }

    @Transactional(readOnly = true)
    public Map<String, CanalDto> listar() {
        Map<String, CanalDto> m = new LinkedHashMap<>();
        m.put("WHATSAPP", repo.doTipo(Canal.Tipo.WHATSAPP).map(this::dto)
                .orElse(new CanalDto(Canal.Tipo.WHATSAPP, false, false, null, null, Map.of())));
        m.put("EMAIL", repo.doTipo(Canal.Tipo.EMAIL).map(this::dto)
                .orElse(new CanalDto(Canal.Tipo.EMAIL, false, false, null, null,
                        Map.of("modo", "VANTIA", "vantiaConfigurado", email.plataformaConfigurada()))));
        return m;
    }

    public CanalDto salvarWhatsapp(Whatsapp r) {
        Canal c = repo.doTipo(Canal.Tipo.WHATSAPP).orElseGet(() -> repo.save(new Canal(Canal.Tipo.WHATSAPP, Cofre.aleatorio(24))));
        Whatsapp atual = whatsapp(c);
        String phone = limpo(r.phoneNumberId());
        if (phone == null || !phone.matches("\\d{5,30}")) throw invalido("Informe o Phone number ID (só números, está no painel da Meta).");
        String token = manter(r.token(), atual == null ? null : atual.token());
        if (token == null) throw invalido("Informe o token de acesso permanente.");
        String secret = manter(r.appSecret(), atual == null ? null : atual.appSecret());
        String verify = atual != null && atual.verifyToken() != null ? atual.verifyToken() : Cofre.aleatorio(18);
        gravar(c, new Whatsapp(phone, token, secret, verify, corta(r.numero(), 30)));
        c.setAtivo(true);
        AuditoriaService.anotar("CANAL", "Configurou o WhatsApp");
        return dto(c);
    }

    public CanalDto salvarEmail(Email r) {
        Canal c = repo.doTipo(Canal.Tipo.EMAIL).orElseGet(() -> repo.save(new Canal(Canal.Tipo.EMAIL, Cofre.aleatorio(24))));
        Email atual = email(c);
        boolean proprio = "PROPRIO".equals(r.modo());
        Email novo;
        if (proprio) {
            if (limpo(r.host()) == null) throw invalido("Informe o servidor SMTP.");
            if (limpo(r.remetente()) == null || !r.remetente().contains("@")) throw invalido("Informe o e-mail remetente.");
            novo = new Email("PROPRIO", limpo(r.host()), r.porta() == null ? 587 : r.porta(), limpo(r.usuario()),
                    manter(r.senha(), atual == null ? null : atual.senha()), limpo(r.remetente()), r.tls() == null || r.tls(),
                    corta(r.nomeRemetente(), 80));
        } else {
            novo = new Email("VANTIA", null, null, null, null, null, true, corta(r.nomeRemetente(), 80));
        }
        gravar(c, novo);
        c.setAtivo(true);
        AuditoriaService.anotar("CANAL", "Configurou o e-mail (" + (proprio ? "servidor próprio" : "servidor da Vantia") + ")");
        return dto(c);
    }

    public void desligar(Canal.Tipo tipo) {
        repo.doTipo(tipo).ifPresent(c -> c.setAtivo(false));
        AuditoriaService.anotar("CANAL", "Desligou o " + (tipo == Canal.Tipo.WHATSAPP ? "WhatsApp" : "e-mail"));
    }

    // ---------- leitura para quem envia/recebe ----------

    /** WhatsApp ativo e configurado da empresa atual, ou null. */
    @Transactional(readOnly = true)
    public Whatsapp whatsappAtivo() {
        return repo.doTipo(Canal.Tipo.WHATSAPP).filter(Canal::isAtivo).map(this::whatsapp).orElse(null);
    }

    /** SMTP a usar (null = o da Vantia) e o nome de remetente. */
    @Transactional(readOnly = true)
    public Email emailAtivo() {
        return repo.doTipo(Canal.Tipo.EMAIL).filter(Canal::isAtivo).map(this::email).orElse(null);
    }

    public Whatsapp whatsapp(Canal c) {
        return ler(c, Whatsapp.class);
    }

    public Email email(Canal c) {
        return ler(c, Email.class);
    }

    private <T> T ler(Canal c, Class<T> tipo) {
        if (c == null || c.getConfig() == null) return null;
        try {
            return JSON.readValue(cofre.decifrar(c.getConfig()), tipo);
        } catch (Exception e) {
            throw new IllegalStateException("Configuração do canal ilegível.", e);
        }
    }

    private void gravar(Canal c, Object cfg) {
        try {
            c.setConfig(cofre.cifrar(JSON.writeValueAsString(cfg)));
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
    }

    private CanalDto dto(Canal c) {
        Map<String, Object> d = new LinkedHashMap<>();
        if (c.getTipo() == Canal.Tipo.WHATSAPP) {
            Whatsapp w = whatsapp(c);
            if (w != null) {
                d.put("phoneNumberId", w.phoneNumberId());
                d.put("numero", w.numero());
                d.put("tokenFinal", fim(w.token()));
                d.put("appSecretFinal", fim(w.appSecret()));
            }
            return new CanalDto(c.getTipo(), c.isAtivo(), w != null, urlPublica + "/api/publico/whatsapp/" + c.getChave(),
                    w == null ? null : w.verifyToken(), d);
        }
        Email e = email(c);
        if (e != null) {
            d.put("modo", e.modo());
            d.put("host", e.host());
            d.put("porta", e.porta());
            d.put("usuario", e.usuario());
            d.put("remetente", e.remetente());
            d.put("tls", e.tls());
            d.put("nomeRemetente", e.nomeRemetente());
            d.put("senhaFinal", fim(e.senha()));
        }
        d.put("vantiaConfigurado", email.plataformaConfigurada());
        return new CanalDto(c.getTipo(), c.isAtivo(), e != null, null, null, d);
    }

    private static String fim(String s) {
        return s == null || s.length() < 4 ? (s == null ? null : "••••") : "••••" + s.substring(s.length() - 4);
    }

    /** Campo de segredo vazio no formulário = manter o que já estava. */
    private static String manter(String novo, String atual) {
        String n = limpo(novo);
        return n != null ? n : atual;
    }

    private static String limpo(String s) {
        return s == null || s.isBlank() ? null : s.trim();
    }

    private static String corta(String s, int max) {
        String t = limpo(s);
        return t == null ? null : (t.length() > max ? t.substring(0, max) : t);
    }

    private static NegocioException invalido(String m) {
        return new NegocioException(HttpStatus.BAD_REQUEST, m);
    }
}
