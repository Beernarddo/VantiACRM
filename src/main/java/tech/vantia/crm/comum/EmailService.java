package tech.vantia.crm.comum;

import jakarta.mail.internet.InternetAddress;
import jakarta.mail.internet.MimeMessage;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.mail.javamail.JavaMailSenderImpl;
import org.springframework.mail.javamail.MimeMessageHelper;
import org.springframework.stereotype.Service;

import java.time.LocalDateTime;
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.List;
import java.util.Properties;

/**
 * Envio de e-mail. Por padrão usa o SMTP da Vantia (VANTIA_SMTP_*); a empresa pode ter o próprio
 * SMTP (Configurações › Canais). Sem SMTP nenhum, o e-mail é "simulado": vai para o log e para a
 * lista {@link #simulados()} (útil em desenvolvimento e nos testes), e quem chamou fica sabendo.
 */
@Service
public class EmailService {

    private static final Logger LOG = LoggerFactory.getLogger(EmailService.class);

    /** Servidor SMTP. senha em texto (já decifrada). */
    public record Smtp(String host, int porta, String usuario, String senha, String remetente, boolean tls) {
        public boolean configurado() { return host != null && !host.isBlank(); }
    }

    public record Email(String para, String assunto, String texto, String responderPara, String nomeRemetente) { }

    public record Simulado(Email email, LocalDateTime em) { }

    public enum Resultado { ENVIADO, SIMULADO }

    private final Smtp plataforma;
    private final Deque<Simulado> simulados = new ArrayDeque<>();

    public EmailService(@Value("${vantia.email.smtp-host:}") String host,
                        @Value("${vantia.email.smtp-porta:587}") int porta,
                        @Value("${vantia.email.smtp-usuario:}") String usuario,
                        @Value("${vantia.email.smtp-senha:}") String senha,
                        @Value("${vantia.email.remetente:nao-responda@vantia.tech}") String remetente) {
        this.plataforma = new Smtp(host, porta, usuario, senha, remetente, true);
    }

    public boolean plataformaConfigurada() {
        return plataforma.configurado();
    }

    /** Envia pelo SMTP da Vantia. */
    public Resultado enviar(Email e) {
        return enviar(e, null);
    }

    /** Envia pelo SMTP dado (o da empresa) ou, se null/vazio, pelo da Vantia. Lança erro legível se falhar. */
    public Resultado enviar(Email e, Smtp proprio) {
        Smtp s = proprio != null && proprio.configurado() ? proprio : plataforma;
        if (!s.configurado()) {
            synchronized (simulados) {
                simulados.addFirst(new Simulado(e, LocalDateTime.now()));
                while (simulados.size() > 50) simulados.removeLast();
            }
            LOG.info("E-mail SIMULADO (sem SMTP configurado) para {}: {}\n{}", e.para(), e.assunto(), e.texto());
            return Resultado.SIMULADO;
        }
        try {
            JavaMailSenderImpl sender = new JavaMailSenderImpl();
            sender.setHost(s.host());
            sender.setPort(s.porta());
            if (s.usuario() != null && !s.usuario().isBlank()) {
                sender.setUsername(s.usuario());
                sender.setPassword(s.senha());
            }
            Properties p = sender.getJavaMailProperties();
            p.put("mail.smtp.auth", String.valueOf(s.usuario() != null && !s.usuario().isBlank()));
            p.put("mail.smtp.starttls.enable", String.valueOf(s.tls()));
            p.put("mail.smtp.connectiontimeout", "10000");
            p.put("mail.smtp.timeout", "15000");
            p.put("mail.smtp.writetimeout", "15000");
            MimeMessage m = sender.createMimeMessage();
            MimeMessageHelper h = new MimeMessageHelper(m, "UTF-8");
            h.setFrom(new InternetAddress(s.remetente(), e.nomeRemetente() == null ? "Vantia CRM" : e.nomeRemetente(), "UTF-8"));
            h.setTo(e.para());
            if (e.responderPara() != null && !e.responderPara().isBlank()) h.setReplyTo(e.responderPara());
            h.setSubject(e.assunto() == null ? "" : e.assunto());
            h.setText(e.texto() == null ? "" : e.texto());
            sender.send(m);
            return Resultado.ENVIADO;
        } catch (Exception ex) {
            LOG.warn("Falha ao enviar e-mail para {}: {}", e.para(), ex.getMessage());
            throw new NegocioException(org.springframework.http.HttpStatus.BAD_GATEWAY,
                    "O servidor de e-mail recusou o envio: " + raiz(ex));
        }
    }

    public List<Simulado> simulados() {
        synchronized (simulados) {
            return List.copyOf(simulados);
        }
    }

    private static String raiz(Throwable t) {
        while (t.getCause() != null && t.getCause() != t) t = t.getCause();
        String m = t.getMessage();
        return m == null ? t.getClass().getSimpleName() : (m.length() > 160 ? m.substring(0, 160) : m);
    }
}
