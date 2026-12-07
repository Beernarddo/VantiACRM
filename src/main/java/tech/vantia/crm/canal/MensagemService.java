package tech.vantia.crm.canal;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.data.domain.PageRequest;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import tech.vantia.crm.auth.Acesso;
import tech.vantia.crm.auth.UsuarioLogado;
import tech.vantia.crm.comum.EmailService;
import tech.vantia.crm.comum.NegocioException;
import tech.vantia.crm.comum.Ref;
import tech.vantia.crm.comum.Referencias;
import tech.vantia.crm.contato.Contato;
import tech.vantia.crm.contato.ContatoRepository;
import tech.vantia.crm.oportunidade.Oportunidade;
import tech.vantia.crm.oportunidade.OportunidadeService;
import tech.vantia.crm.organizacao.Organizacao;
import tech.vantia.crm.usuario.Usuario;

import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.util.*;

/**
 * Conversas de WhatsApp e e-mail enviadas e recebidas pelo Vantia. O vendedor vê as conversas dele
 * (e as de número ainda sem dono); administrador e gestor veem as do seu escopo.
 */
@Service
@Transactional
public class MensagemService {

    public record EnviarReq(Canal.Tipo canal, String para, Long contatoId, Long organizacaoId, Long oportunidadeId,
                            String assunto, String texto, String modeloMeta) { }

    public record MensagemDto(Long id, Canal.Tipo canal, Mensagem.Direcao direcao, Mensagem.Status status, String numero,
                              String nomeExterno, Ref contato, Ref usuario, String assunto, String texto, String erro,
                              LocalDateTime criadoEm) {
        static MensagemDto de(Mensagem m) {
            return new MensagemDto(m.getId(), m.getCanal(), m.getDirecao(), m.getStatus(), m.getNumero(), m.getNomeExterno(),
                    Ref.de(m.getContato()), Ref.de(m.getUsuario()), m.getAssunto(), m.getTexto(), m.getErro(), m.getCriadoEm());
        }
    }

    public record Conversa(Canal.Tipo canal, String numero, Ref contato, String nome, String ultimoTexto,
                           Mensagem.Direcao ultimaDirecao, LocalDateTime quando, long naoLidas, Ref responsavel) { }

    public record Thread(Canal.Tipo canal, String numero, Ref contato, String nome, String organizacao,
                         List<MensagemDto> mensagens, boolean podeTextoLivre) { }

    /** Estado dos canais para a tela decidir: enviar pelo Vantia ou abrir o app (wa.me/mailto). */
    public record Estado(boolean whatsapp, boolean email) { }

    /** Publicado ao receber mensagem (os avisos no celular escutam). */
    public record Recebida(Long empresaId, Long usuarioId, String de, String texto, String link) { }

    private final MensagemRepository repo;
    private final CanalService canais;
    private final WhatsappCliente whatsapp;
    private final EmailService email;
    private final ContatoRepository contatos;
    private final Referencias refs;
    private final OportunidadeService oportunidades;
    private final ApplicationEventPublisher eventos;

    public MensagemService(MensagemRepository repo, CanalService canais, WhatsappCliente whatsapp, EmailService email,
                           ContatoRepository contatos, Referencias refs, OportunidadeService oportunidades,
                           ApplicationEventPublisher eventos) {
        this.repo = repo;
        this.canais = canais;
        this.whatsapp = whatsapp;
        this.email = email;
        this.contatos = contatos;
        this.refs = refs;
        this.oportunidades = oportunidades;
        this.eventos = eventos;
    }

    @Transactional(readOnly = true)
    public Estado estado() {
        return new Estado(canais.whatsappAtivo() != null, canais.emailAtivo() != null);
    }

    /** Número como guardamos: 55 + DDD + número, com o 9 do celular. E-mail em minúsculas. */
    static String canonico(Canal.Tipo canal, String s) {
        if (canal == Canal.Tipo.EMAIL) return s == null ? "" : s.trim().toLowerCase(Locale.ROOT);
        String d = Telefones.paraWhatsapp(s);
        if (d.startsWith("55") && d.length() == 12 && "6789".indexOf(d.charAt(4)) >= 0) d = d.substring(0, 4) + "9" + d.substring(4);
        return d;
    }

    public MensagemDto enviar(EnviarReq r) {
        if (r == null || r.canal() == null) throw invalido("Escolha WhatsApp ou e-mail.");
        Contato contato = r.contatoId() == null ? null : refs.contato(r.contatoId());
        Oportunidade op = r.oportunidadeId() == null ? null : oportunidades.buscar(r.oportunidadeId());
        Organizacao org = r.organizacaoId() != null ? refs.organizacao(r.organizacaoId())
                : contato != null ? contato.getOrganizacao() : op != null ? op.getOrganizacao() : null;
        if (contato == null && op != null) contato = op.getContato();
        String texto = r.texto() == null ? "" : r.texto().trim();
        Usuario eu = refs.eu();

        if (r.canal() == Canal.Tipo.WHATSAPP) {
            CanalService.Whatsapp cfg = canais.whatsappAtivo();
            if (cfg == null) throw new NegocioException(HttpStatus.CONFLICT, "O WhatsApp da empresa não está ligado ao Vantia.");
            String destino = r.para() != null && !r.para().isBlank() ? r.para()
                    : contato != null ? (contato.getCelular() != null ? contato.getCelular() : contato.getTelefone()) : null;
            String numero = canonico(Canal.Tipo.WHATSAPP, destino);
            if (numero.length() < 12) throw invalido("Telefone inválido para WhatsApp. Use DDD + número.");
            boolean modelo = r.modeloMeta() != null && !r.modeloMeta().isBlank();
            if (!modelo && texto.isEmpty()) throw invalido("Escreva a mensagem.");
            if (texto.length() > 4000) throw invalido("Mensagem muito longa (máximo 4.000 caracteres).");
            WhatsappCliente.Envio env = modelo ? whatsapp.modelo(cfg, numero, r.modeloMeta().trim(), "pt_BR")
                    : whatsapp.texto(cfg, numero, texto);
            Mensagem m = new Mensagem(Canal.Tipo.WHATSAPP, Mensagem.Direcao.ENVIADA, numero,
                    modelo ? "[modelo " + r.modeloMeta().trim() + "]" + (texto.isEmpty() ? "" : " " + texto) : texto);
            ligar(m, contato, org, op, eu);
            if (env.erro() != null) { m.setStatus(Mensagem.Status.FALHOU); m.setErro(corta(env.erro(), 300)); }
            m.setIdExterno(env.idExterno());
            return MensagemDto.de(repo.save(m));
        }

        CanalService.Email cfg = canais.emailAtivo();
        if (cfg == null) throw new NegocioException(HttpStatus.CONFLICT, "O e-mail da empresa não está ligado ao Vantia.");
        String para = r.para() != null && !r.para().isBlank() ? r.para().trim() : contato != null ? contato.getEmail() : null;
        if (para == null || !para.matches("[^@\\s]+@[^@\\s]+\\.[^@\\s]+")) throw invalido("E-mail do destinatário inválido.");
        if (texto.isEmpty()) throw invalido("Escreva a mensagem.");
        String assunto = r.assunto() == null || r.assunto().isBlank() ? "(sem assunto)" : r.assunto().trim();
        EmailService.Smtp smtp = "PROPRIO".equals(cfg.modo())
                ? new EmailService.Smtp(cfg.host(), cfg.porta() == null ? 587 : cfg.porta(), cfg.usuario(), cfg.senha(), cfg.remetente(), cfg.tls() == null || cfg.tls())
                : null;
        String nomeRem = cfg.nomeRemetente() != null ? cfg.nomeRemetente() : eu.getNome();
        Mensagem m = new Mensagem(Canal.Tipo.EMAIL, Mensagem.Direcao.ENVIADA, canonico(Canal.Tipo.EMAIL, para), texto);
        m.setAssunto(corta(assunto, 200));
        ligar(m, contato, org, op, eu);
        try {
            EmailService.Resultado res = email.enviar(new EmailService.Email(para, assunto, texto, eu.getEmail(), nomeRem), smtp);
            if (res == EmailService.Resultado.SIMULADO) {
                m.setStatus(Mensagem.Status.SIMULADA);
                m.setErro("Servidor de e-mail ainda não configurado: a mensagem ficou registrada, mas não saiu.");
            }
        } catch (NegocioException e) {
            m.setStatus(Mensagem.Status.FALHOU);
            m.setErro(corta(e.getMessage(), 300));
        }
        return MensagemDto.de(repo.save(m));
    }

    private static void ligar(Mensagem m, Contato c, Organizacao o, Oportunidade op, Usuario u) {
        m.setContato(c);
        m.setOrganizacao(o);
        m.setOportunidade(op);
        m.setUsuario(u);
        if (c != null) m.setNomeExterno(c.getNome());
    }

    @Transactional(readOnly = true)
    public List<Conversa> conversas() {
        Map<String, Conversa> porNumero = new LinkedHashMap<>();
        Map<String, Long> naoLidas = new HashMap<>();
        for (Mensagem m : visiveis(repo.recentes(PageRequest.of(0, 2000)))) {
            String k = m.getCanal() + ":" + m.getNumero();
            if (!m.isLida()) naoLidas.merge(k, 1L, Long::sum);
            porNumero.putIfAbsent(k, null);
            if (porNumero.get(k) == null) {
                porNumero.put(k, new Conversa(m.getCanal(), m.getNumero(), Ref.de(m.getContato()),
                        m.getContato() != null ? m.getContato().getNome() : m.getNomeExterno(), corta(m.getTexto(), 120),
                        m.getDirecao(), m.getCriadoEm(), 0, Ref.de(m.getUsuario())));
            }
        }
        return porNumero.entrySet().stream().limit(200).map(e -> {
            Conversa c = e.getValue();
            return new Conversa(c.canal(), c.numero(), c.contato(), c.nome(), c.ultimoTexto(), c.ultimaDirecao(), c.quando(),
                    naoLidas.getOrDefault(e.getKey(), 0L), c.responsavel());
        }).toList();
    }

    /** Abre a conversa (e marca como lidas as recebidas). */
    public Thread conversa(Canal.Tipo canal, String numeroInformado) {
        String numero = canonico(canal, numeroInformado);
        List<Mensagem> todas = visiveis(repo.doNumero(numero)).stream().filter(m -> m.getCanal() == canal).toList();
        todas.stream().filter(m -> !m.isLida()).forEach(m -> m.setLida(true));
        Contato c = todas.stream().map(Mensagem::getContato).filter(Objects::nonNull).reduce((a, b) -> b)
                .orElseGet(() -> acharContato(canal, numero));
        String nome = c != null ? c.getNome() : todas.stream().map(Mensagem::getNomeExterno).filter(Objects::nonNull).reduce((a, b) -> b).orElse(null);
        // Texto livre no WhatsApp só até 24 h depois da última mensagem recebida do cliente.
        LocalDateTime ultimaRecebida = todas.stream().filter(m -> m.getDirecao() == Mensagem.Direcao.RECEBIDA)
                .map(Mensagem::getCriadoEm).max(Comparator.naturalOrder()).orElse(null);
        boolean livre = canal == Canal.Tipo.EMAIL || (ultimaRecebida != null && ultimaRecebida.isAfter(LocalDateTime.now().minusHours(24)));
        return new Thread(canal, numero, Ref.de(c), nome, c != null && c.getOrganizacao() != null ? c.getOrganizacao().getNome() : null,
                todas.stream().map(MensagemDto::de).toList(), livre);
    }

    /** Liga as mensagens de um número desconhecido a um contato cadastrado. */
    public void vincular(Canal.Tipo canal, String numeroInformado, Long contatoId) {
        String numero = canonico(canal, numeroInformado);
        Contato c = refs.contato(contatoId);
        for (Mensagem m : visiveis(repo.doNumero(numero))) {
            if (m.getCanal() != canal) continue;
            m.setContato(c);
            if (m.getOrganizacao() == null) m.setOrganizacao(c.getOrganizacao());
        }
    }

    @Transactional(readOnly = true)
    public List<MensagemDto> naoLidasMinhas() {
        Long eu = UsuarioLogado.atual().id();
        boolean gestao = Acesso.veTudo();
        return visiveis(repo.naoLidas()).stream()
                .filter(m -> m.getUsuario() == null ? gestao : m.getUsuario().getId().equals(eu))
                .map(MensagemDto::de).toList();
    }

    private List<Mensagem> visiveis(List<Mensagem> l) {
        Acesso.Escopo e = Acesso.Escopo.visivel();
        if (e.todos()) return l;
        return l.stream().filter(m -> m.getUsuario() == null || e.inclui(m.getUsuario().getId())).toList();
    }

    // ---------- webhook (já na empresa do canal, sem usuário logado) ----------

    public void receber(WhatsappCliente.Evento ev, Long empresaId) {
        for (WhatsappCliente.Recebida r : ev.mensagens()) {
            if (r.id() != null && repo.porIdExterno(r.id()).isPresent()) continue; // a Meta reenvia: não duplicar
            String numero = canonico(Canal.Tipo.WHATSAPP, r.de());
            Mensagem m = new Mensagem(Canal.Tipo.WHATSAPP, Mensagem.Direcao.RECEBIDA, numero,
                    r.texto() == null || r.texto().isEmpty() ? "[mensagem]" : corta(r.texto(), 4000));
            m.setIdExterno(r.id());
            m.setNomeExterno(corta(r.nome(), 120));
            Contato c = acharContato(Canal.Tipo.WHATSAPP, numero);
            m.setContato(c);
            if (c != null) m.setOrganizacao(c.getOrganizacao());
            // Dono da conversa: quem mandou a última mensagem para o número; senão o responsável do contato/cliente.
            Usuario dono = repo.ultimasEnviadas(numero, PageRequest.of(0, 1)).stream().map(Mensagem::getUsuario)
                    .filter(Objects::nonNull).findFirst().orElse(null);
            if (dono == null && c != null) dono = c.getResponsavel() != null ? c.getResponsavel()
                    : c.getOrganizacao() != null ? c.getOrganizacao().getResponsavel() : null;
            m.setUsuario(dono);
            repo.save(m);
            eventos.publishEvent(new Recebida(empresaId, dono == null ? null : dono.getId(),
                    c != null ? c.getNome() : (r.nome() != null ? r.nome() : "+" + numero), m.getTexto(),
                    "#/conversas/WHATSAPP/" + numero));
        }
        for (WhatsappCliente.StatusMudou s : ev.status()) {
            repo.porIdExterno(s.id()).ifPresent(m -> {
                Mensagem.Status novo = switch (s.status()) {
                    case "delivered" -> Mensagem.Status.ENTREGUE;
                    case "read" -> Mensagem.Status.LIDA;
                    case "failed" -> Mensagem.Status.FALHOU;
                    default -> null;
                };
                // Não volta atrás (a Meta pode mandar "entregue" depois de "lida").
                if (novo != null && (m.getStatus() == Mensagem.Status.ENVIADA || novo == Mensagem.Status.FALHOU
                        || (m.getStatus() == Mensagem.Status.ENTREGUE && novo == Mensagem.Status.LIDA))) {
                    m.setStatus(novo);
                    if (novo == Mensagem.Status.FALHOU) m.setErro(corta(s.erro(), 300));
                }
            });
        }
    }

    private Contato acharContato(Canal.Tipo canal, String numero) {
        if (canal == Canal.Tipo.EMAIL) return contatos.porEmail(numero).stream().findFirst().orElse(null);
        String f = Telefones.final8(numero);
        if (f.length() < 8) return null;
        return contatos.porFinalDeTelefone("%" + f + "%").stream()
                .filter(c -> Telefones.mesmo(c.getCelular(), numero) || Telefones.mesmo(c.getTelefone(), numero))
                .findFirst().orElse(null);
    }

    static LocalDateTime quando(long epoch) {
        return epoch <= 0 ? LocalDateTime.now() : LocalDateTime.ofInstant(Instant.ofEpochSecond(epoch), ZoneId.systemDefault());
    }

    private static String corta(String s, int max) {
        return s == null ? null : (s.length() > max ? s.substring(0, max) : s);
    }

    private static NegocioException invalido(String m) {
        return new NegocioException(HttpStatus.BAD_REQUEST, m);
    }
}
