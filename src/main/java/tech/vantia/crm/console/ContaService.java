package tech.vantia.crm.console;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Service;
import tech.vantia.crm.auditoria.AuditoriaService;
import tech.vantia.crm.auth.AuthService;
import tech.vantia.crm.comum.EmailService;
import tech.vantia.crm.comum.NegocioException;
import tech.vantia.crm.empresa.Segmento;
import tech.vantia.crm.plano.Modulo;
import tech.vantia.crm.plano.PlanoService;

import java.math.BigDecimal;
import java.sql.Date;
import java.sql.Timestamp;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;
import java.util.*;

/**
 * Console Vantia: contas dos clientes (todas as empresas). Criar conta já no plano certo (em teste grátis
 * ou pagante), liberar módulos extras, limitar usuários, suspender, entrar como suporte, e acompanhar a
 * carteira: receita mensal, saúde/uso de cada conta, implantação e histórico do que a Vantia fez.
 */
@Service
public class ContaService {

    private static final Logger LOG = LoggerFactory.getLogger(ContaService.class);

    /** Motivo gravado quando o teste acaba: é assim que se sabe que a suspensão foi do teste. */
    public static final String MOTIVO_TESTE = "O período de teste grátis terminou";
    private static final DateTimeFormatter DIA = DateTimeFormatter.ofPattern("dd/MM/yyyy");

    public record Conta(Long id, String nome, String documento, String segmento, String segmentoNome, Long planoId, String plano,
                        List<String> extras, Integer maxUsuarios, Set<String> modulos, Integer limiteUsuarios, String observacao,
                        boolean ativa, String bloqueioMotivo, LocalDateTime criadoEm, long usuarios, long oportunidades,
                        LocalDateTime ultimoAcesso, String admin, String adminEmail,
                        LocalDate testeAte, LocalDate pagoDesde, BigDecimal valorCombinado, BigDecimal valorTabela,
                        BigDecimal valorMensal, SaudeContas.Saude saude) {
        public boolean emTeste() { return testeAte != null; }
    }

    public record Resumo(long contas, long ativas, long suspensas, long ativas7dias, long novas30dias, long emTeste, long emRisco,
                         List<Conta> lista) { }

    public record ReceitaPlano(String plano, long contas, BigDecimal receita) { }

    /**
     * Visão da carteira. receitaMensal = soma das contas pagantes ativas; receitaEmTeste = quanto entra se
     * os testes atuais virarem clientes. semPreco = contas pagantes sem preço definido (plano sem valor).
     */
    public record Painel(long ativas, long pagantes, long emTeste, long suspensas, BigDecimal receitaMensal, BigDecimal receitaEmTeste,
                         BigDecimal ticketMedio, long novas30dias, long convertidas30dias, long testesEncerrados30dias,
                         long semPreco, long usaram7dias, List<Conta> testesAcabando, List<Conta> emRisco, List<Conta> atencao,
                         List<ReceitaPlano> porPlano) { }

    public record Evento(LocalDateTime em, String acao, String acaoNome, String quem, String detalhe) { }

    /** testeDias > 0 = começa em teste grátis; vazio/0 = já é cliente pagante. */
    public record NovaConta(String empresa, String segmento, Long planoId, String nome, String email, Integer testeDias) { }

    /** Plano, extras, limite próprio (null = o do plano), valor combinado (null = tabela) e a anotação interna. */
    public record EditarConta(Long planoId, List<String> extras, Integer maxUsuarios, String observacao, BigDecimal valorCombinado) { }

    public record Suspender(boolean suspender, String motivo) { }

    public record Teste(Integer dias) { }

    public record Converter(BigDecimal valorCombinado) { }

    /** Token da sessão de suporte e o endereço do CRM que abre com ele. */
    public record Suporte(String token, String url) { }

    private final JdbcTemplate jdbc;
    private final AuthService auth;
    private final AuditoriaService auditoria;
    private final PlanoService planos;
    private final SaudeContas saude;
    private final EmailService email;
    private final String urlPublica;

    public ContaService(JdbcTemplate jdbc, AuthService auth, AuditoriaService auditoria, PlanoService planos, SaudeContas saude,
                        EmailService email, @Value("${vantia.url-publica}") String urlPublica) {
        this.jdbc = jdbc;
        this.auth = auth;
        this.auditoria = auditoria;
        this.planos = planos;
        this.saude = saude;
        this.email = email;
        this.urlPublica = urlPublica.replaceAll("/+$", "");
    }

    // ---------- leitura ----------

    public Resumo resumo(String q, String situacao) {
        List<Conta> todas = contas();
        String f = q == null ? "" : q.trim().toLowerCase();
        String dig = f.replaceAll("\\D", "");
        List<Conta> lista = todas.stream().filter(c -> f.isEmpty() || c.nome().toLowerCase().contains(f)
                || (!dig.isEmpty() && c.documento() != null && c.documento().contains(dig))
                || (c.adminEmail() != null && c.adminEmail().toLowerCase().contains(f)))
                .filter(c -> situacao == null || situacao.isBlank() || switch (situacao) {
                    case "teste" -> c.ativa() && c.emTeste();
                    case "pagantes" -> c.ativa() && !c.emTeste();
                    case "risco" -> c.saude().nivel() == SaudeContas.Nivel.RISCO || c.saude().nivel() == SaudeContas.Nivel.ATENCAO;
                    case "suspensas" -> !c.ativa();
                    default -> true;
                }).toList();
        LocalDateTime semana = LocalDateTime.now().minusDays(7), mes = LocalDateTime.now().minusDays(30);
        return new Resumo(todas.size(), todas.stream().filter(Conta::ativa).count(), todas.stream().filter(c -> !c.ativa()).count(),
                todas.stream().filter(c -> c.ultimoAcesso() != null && c.ultimoAcesso().isAfter(semana)).count(),
                todas.stream().filter(c -> c.criadoEm().isAfter(mes)).count(),
                todas.stream().filter(c -> c.ativa() && c.emTeste()).count(),
                todas.stream().filter(c -> c.saude().nivel() == SaudeContas.Nivel.RISCO).count(), lista);
    }

    public Conta conta(Long id) {
        return contas().stream().filter(c -> c.id().equals(id)).findFirst().orElseThrow(() -> NegocioException.naoEncontrado("Conta"));
    }

    public Painel painel() {
        List<Conta> todas = contas();
        LocalDateTime semana = LocalDateTime.now().minusDays(7);
        List<Conta> ativas = todas.stream().filter(Conta::ativa).toList();
        List<Conta> pagantes = ativas.stream().filter(c -> !c.emTeste()).toList();
        List<Conta> testes = ativas.stream().filter(Conta::emTeste).sorted(Comparator.comparing(Conta::testeAte)).toList();
        BigDecimal receita = soma(pagantes);
        long comValor = pagantes.stream().filter(c -> c.valorMensal() != null && c.valorMensal().signum() > 0).count();
        Map<String, List<Conta>> porPlano = new TreeMap<>();
        for (Conta c : pagantes) porPlano.computeIfAbsent(c.plano() == null ? "Sem plano" : c.plano(), k -> new ArrayList<>()).add(c);
        Timestamp mes = Timestamp.valueOf(LocalDateTime.now().minusDays(30));
        return new Painel(ativas.size(), pagantes.size(), testes.size(), todas.size() - ativas.size(), receita, soma(testes),
                comValor == 0 ? BigDecimal.ZERO : receita.divide(BigDecimal.valueOf(comValor), 2, java.math.RoundingMode.HALF_UP),
                todas.stream().filter(c -> c.criadoEm().isAfter(LocalDateTime.now().minusDays(30))).count(),
                contarAuditoria("VANTIA_CONVERSAO", mes), contarAuditoria("VANTIA_TESTE_FIM", mes),
                pagantes.size() - comValor,
                ativas.stream().filter(c -> c.ultimoAcesso() != null && c.ultimoAcesso().isAfter(semana)).count(),
                testes.stream().limit(10).toList(),
                ativas.stream().filter(c -> c.saude().nivel() == SaudeContas.Nivel.RISCO).limit(20).toList(),
                ativas.stream().filter(c -> c.saude().nivel() == SaudeContas.Nivel.ATENCAO).limit(20).toList(),
                porPlano.entrySet().stream().map(e -> new ReceitaPlano(e.getKey(), e.getValue().size(), soma(e.getValue())))
                        .sorted(Comparator.comparing(ReceitaPlano::receita).reversed()).toList());
    }

    /** Linha do tempo da conta: o que a Vantia fez (plano, teste, suspensão, suporte) e a criação. */
    public List<Evento> historico(Long id) {
        conta(id);
        return jdbc.query("""
                select em, acao, usuario_nome, detalhe from auditoria
                where empresa_id = ? and (acao like 'VANTIA%' or acao = 'CONTA_CRIADA')
                order by em desc, id desc limit 200""", (rs, i) -> new Evento(rs.getTimestamp("em").toLocalDateTime(),
                rs.getString("acao"), AuditoriaService.ACOES.getOrDefault(rs.getString("acao"), rs.getString("acao")),
                rs.getString("usuario_nome"), rs.getString("detalhe")), id);
    }

    private List<Conta> contas() {
        Map<String, BigDecimal> precoModulo = planos.precosModulos();
        List<Object[]> linhas = jdbc.query("""
                select e.*, p.nome as plano_nome, p.preco_mensal as plano_preco,
                  (select count(*) from usuarios u where u.empresa_id = e.id and u.ativo = true) as n_usuarios,
                  (select count(*) from oportunidades o where o.empresa_id = e.id) as n_ops,
                  (select max(u.ultimo_acesso) from usuarios u where u.empresa_id = e.id) as ultimo,
                  (select u.nome from usuarios u where u.empresa_id = e.id and u.papel = 'ADMIN' order by u.id limit 1) as admin_nome,
                  (select u.email from usuarios u where u.empresa_id = e.id and u.papel = 'ADMIN' order by u.id limit 1) as admin_email
                from empresas e left join planos p on p.id = e.plano_id
                order by e.criado_em desc""", (rs, i) -> {
            long id = rs.getLong("id");
            Segmento s = Segmento.de(rs.getString("segmento"));
            Timestamp ult = rs.getTimestamp("ultimo");
            Date teste = rs.getDate("teste_ate"), pago = rs.getDate("pago_desde");
            PlanoService.Liberado l = planos.liberado(id);
            BigDecimal tabela = rs.getBigDecimal("plano_preco");
            for (String x : l.extras()) {
                BigDecimal p = precoModulo.get(x);
                if (p != null) tabela = tabela == null ? p : tabela.add(p);
            }
            BigDecimal combinado = rs.getBigDecimal("valor_combinado");
            return new Object[]{id, s, rs.getString("nome"), rs.getString("documento"), rs.getObject("plano_id"), rs.getString("plano_nome"), l,
                    rs.getObject("max_usuarios"), rs.getString("observacao_vantia"), rs.getBoolean("ativa"), rs.getString("bloqueio_motivo"),
                    rs.getTimestamp("criado_em").toLocalDateTime(), rs.getLong("n_usuarios"), rs.getLong("n_ops"),
                    ult == null ? null : ult.toLocalDateTime(), rs.getString("admin_nome"), rs.getString("admin_email"),
                    teste == null ? null : teste.toLocalDate(), pago == null ? null : pago.toLocalDate(), combinado, tabela};
        });
        List<SaudeContas.Base> bases = new ArrayList<>();
        for (Object[] o : linhas) {
            PlanoService.Liberado l = (PlanoService.Liberado) o[6];
            bases.add(new SaudeContas.Base((Long) o[0], (Boolean) o[9], (LocalDateTime) o[11], (LocalDateTime) o[14], l.modulos(),
                    l.maxUsuarios(), (LocalDate) o[17]));
        }
        Map<Long, SaudeContas.Saude> s = saude.calcular(bases);
        List<Conta> r = new ArrayList<>();
        for (Object[] o : linhas) {
            Segmento seg = (Segmento) o[1];
            PlanoService.Liberado l = (PlanoService.Liberado) o[6];
            BigDecimal combinado = (BigDecimal) o[19], tabela = (BigDecimal) o[20];
            r.add(new Conta((Long) o[0], (String) o[2], (String) o[3], seg == null ? null : seg.name(), seg == null ? null : seg.nome(),
                    o[4] == null ? null : ((Number) o[4]).longValue(), (String) o[5], new ArrayList<>(l.extras()),
                    o[7] == null ? null : ((Number) o[7]).intValue(), l.modulos(), l.maxUsuarios(), (String) o[8], (Boolean) o[9],
                    (String) o[10], (LocalDateTime) o[11], (Long) o[12], (Long) o[13], (LocalDateTime) o[14], (String) o[15], (String) o[16],
                    (LocalDate) o[17], (LocalDate) o[18], combinado, tabela, combinado != null ? combinado : tabela, s.get((Long) o[0])));
        }
        return r;
    }

    // ---------- alterações ----------

    public AuthService.ContaCriada criar(NovaConta r) {
        if (r == null || vazio(r.empresa()) || vazio(r.nome()) || vazio(r.email()) || !r.email().contains("@")) {
            throw new NegocioException(HttpStatus.BAD_REQUEST, "Informe empresa, nome e e-mail do administrador.");
        }
        if (r.empresa().length() > 160 || r.nome().length() > 120 || r.email().length() > 160) {
            throw new NegocioException(HttpStatus.BAD_REQUEST, "Algum campo está longo demais.");
        }
        int dias = r.testeDias() == null ? 0 : r.testeDias();
        if (dias < 0 || dias > 90) throw new NegocioException(HttpStatus.BAD_REQUEST, "Teste grátis: de 1 a 90 dias.");
        Long plano = r.planoId() != null ? r.planoId() : planos.planoPadrao();
        AuthService.ContaCriada c = auth.criarContaCliente(r.empresa(), r.nome(), r.email(), r.segmento(), plano);
        if (dias > 0) {
            LocalDate ate = LocalDate.now().plusDays(dias);
            jdbc.update("update empresas set teste_ate = ?, pago_desde = null where id = ?", Date.valueOf(ate), c.empresaId());
            registrar(c.empresaId(), "CONTA_CRIADA", "Conta criada pela Vantia, em teste grátis até " + ate.format(DIA));
        } else {
            jdbc.update("update empresas set pago_desde = ? where id = ?", Date.valueOf(LocalDate.now()), c.empresaId());
            registrar(c.empresaId(), "CONTA_CRIADA", "Conta criada pela Vantia, já como cliente pagante");
        }
        planos.esquecer(c.empresaId());
        return c;
    }

    public void editar(Long id, EditarConta r) {
        Conta antes = conta(id);
        BigDecimal valor = PlanoService.preco(r.valorCombinado());
        planos.definirConta(id, r.planoId(), r.extras(), r.maxUsuarios());
        jdbc.update("update empresas set observacao_vantia = ?, valor_combinado = ? where id = ?", corta(r.observacao(), 1000), valor, id);
        Conta depois = conta(id);
        List<String> mudou = new ArrayList<>();
        if (!Objects.equals(antes.planoId(), depois.planoId())) mudou.add("plano " + nada(antes.plano()) + " → " + nada(depois.plano()));
        Set<String> entrou = new TreeSet<>(depois.extras()), saiu = new TreeSet<>(antes.extras());
        entrou.removeAll(antes.extras());
        saiu.removeAll(depois.extras());
        if (!entrou.isEmpty()) mudou.add("extras + " + nomes(entrou));
        if (!saiu.isEmpty()) mudou.add("extras − " + nomes(saiu));
        if (!Objects.equals(antes.maxUsuarios(), depois.maxUsuarios())) {
            mudou.add("limite de usuários " + (antes.maxUsuarios() == null ? "do plano" : antes.maxUsuarios()) + " → "
                    + (depois.maxUsuarios() == null ? "do plano" : depois.maxUsuarios()));
        }
        if (antes.valorCombinado() == null ? valor != null : (valor == null || antes.valorCombinado().compareTo(valor) != 0)) {
            mudou.add("valor combinado " + (antes.valorCombinado() == null ? "tabela" : reais(antes.valorCombinado())) + " → "
                    + (valor == null ? "tabela" : reais(valor)));
        }
        if (!Objects.equals(antes.observacao(), depois.observacao())) mudou.add("anotação interna");
        if (!mudou.isEmpty()) {
            String d = String.join("; ", mudou);
            registrar(id, "VANTIA_CONTA", Character.toUpperCase(d.charAt(0)) + d.substring(1));
        }
    }

    public void suspender(Long id, Suspender r) {
        conta(id);
        if (r.suspender() && vazio(r.motivo())) {
            throw new NegocioException(HttpStatus.BAD_REQUEST, "Diga o motivo (aparece para o cliente no login).");
        }
        jdbc.update("update empresas set ativa = ?, bloqueio_motivo = ? where id = ?",
                !r.suspender(), r.suspender() ? corta(r.motivo().trim(), 200) : null, id);
        registrar(id, "VANTIA_CONTA", r.suspender() ? "Conta suspensa: " + r.motivo().trim() : "Conta reativada");
    }

    /** Dá (ou estende) o teste grátis: termina daqui a {dias}. Conta parada pelo fim do teste volta a funcionar. */
    public void estenderTeste(Long id, Teste r) {
        Conta c = conta(id);
        int dias = r == null || r.dias() == null ? 0 : r.dias();
        if (dias < 1 || dias > 90) throw new NegocioException(HttpStatus.BAD_REQUEST, "Teste grátis: de 1 a 90 dias.");
        boolean paradaPeloTeste = !c.ativa() && MOTIVO_TESTE.equals(c.bloqueioMotivo());
        if (!c.emTeste() && !paradaPeloTeste) {
            throw new NegocioException(HttpStatus.BAD_REQUEST, "Esta conta já é cliente pagante.");
        }
        LocalDate ate = LocalDate.now().plusDays(dias);
        jdbc.update("update empresas set teste_ate = ?, teste_avisado_em = null, pago_desde = null where id = ?", Date.valueOf(ate), id);
        if (paradaPeloTeste) jdbc.update("update empresas set ativa = true, bloqueio_motivo = null where id = ?", id);
        planos.esquecer(id);
        registrar(id, "VANTIA_TESTE", (paradaPeloTeste ? "Teste reaberto" : "Teste estendido") + " até " + ate.format(DIA));
    }

    /** O cliente fechou: sai do teste e vira pagante (com valor combinado, se houver). */
    public void converter(Long id, Converter r) {
        Conta c = conta(id);
        boolean paradaPeloTeste = !c.ativa() && MOTIVO_TESTE.equals(c.bloqueioMotivo());
        if (!c.emTeste() && !paradaPeloTeste) throw new NegocioException(HttpStatus.BAD_REQUEST, "Esta conta já é cliente pagante.");
        BigDecimal valor = PlanoService.preco(r == null ? null : r.valorCombinado());
        jdbc.update("update empresas set teste_ate = null, teste_avisado_em = null, pago_desde = ? where id = ?", Date.valueOf(LocalDate.now()), id);
        if (valor != null) jdbc.update("update empresas set valor_combinado = ? where id = ?", valor, id);
        if (paradaPeloTeste) jdbc.update("update empresas set ativa = true, bloqueio_motivo = null where id = ?", id);
        planos.esquecer(id);
        Conta d = conta(id);
        registrar(id, "VANTIA_CONVERSAO", "Plano " + nada(d.plano())
                + (d.valorMensal() != null ? ", " + reais(d.valorMensal()) + "/mês" : ""));
    }

    /** Sessão de suporte (1 hora) como o administrador da conta, para configurar de longe. */
    public Suporte entrarComo(Long id) {
        conta(id);
        OperadorLogado op = OperadorLogado.atual();
        String token = auth.entrarComoSuporte(id, op.id(), op.nome()).token();
        return new Suporte(token, urlPublica + "/#/suporte/" + token);
    }

    // ---------- teste grátis: aviso e fim automáticos ----------

    /**
     * De hora em hora: avisa por e-mail o administrador da conta 3 dias antes do teste acabar e suspende
     * a conta quando o teste passa da data (a Vantia reabre ou converte pelo Console).
     */
    @Scheduled(cron = "${vantia.teste.cron:0 5 * * * *}")
    public void verificarTestes() {
        LocalDate hoje = LocalDate.now();
        for (Map<String, Object> e : jdbc.queryForList(
                "select id, nome, teste_ate from empresas where ativa = true and teste_ate is not null and teste_ate < ?", Date.valueOf(hoje))) {
            long id = ((Number) e.get("id")).longValue();
            jdbc.update("update empresas set ativa = false, bloqueio_motivo = ? where id = ?", MOTIVO_TESTE, id);
            planos.esquecer(id);
            auditoria.registrar(id, null, "Vantia (automático)", "VANTIA_TESTE_FIM", "Teste grátis acabou: conta suspensa até a Vantia converter ou reabrir");
            LOG.info("Teste grátis da conta {} ({}) acabou: conta suspensa.", id, e.get("nome"));
        }
        for (Map<String, Object> e : jdbc.queryForList("""
                select id, nome, teste_ate from empresas
                where ativa = true and teste_ate is not null and teste_avisado_em is null and teste_ate <= ?""",
                Date.valueOf(hoje.plusDays(3)))) {
            long id = ((Number) e.get("id")).longValue();
            LocalDate ate = ((Date) e.get("teste_ate")).toLocalDate();
            for (Map<String, Object> u : jdbc.queryForList(
                    "select nome, email from usuarios where empresa_id = ? and papel = 'ADMIN' and ativo = true", id)) {
                String primeiro = String.valueOf(u.get("nome")).split(" ")[0];
                email.enviar(new EmailService.Email((String) u.get("email"), "Vantia CRM: seu teste grátis termina em " + ate.format(DIA),
                        "Olá, " + primeiro + ".\n\nO teste grátis do Vantia CRM da " + e.get("nome") + " termina em " + ate.format(DIA)
                                + ". Depois dessa data a equipe deixa de conseguir entrar.\n\n"
                                + "Para continuar usando (e manter tudo o que já foi cadastrado), fale com a Vantia Tech.\n\n"
                                + "Acesse: " + urlPublica, null, "Vantia CRM"));
            }
            jdbc.update("update empresas set teste_avisado_em = ? where id = ?", Timestamp.valueOf(LocalDateTime.now()), id);
            auditoria.registrar(id, null, "Vantia (automático)", "VANTIA_TESTE", "Aviso de fim do teste enviado ao administrador");
        }
    }

    // ---------- apoio ----------

    private long contarAuditoria(String acao, Timestamp desde) {
        Long n = jdbc.queryForObject("select count(*) from auditoria where acao = ? and em >= ?", Long.class, acao, desde);
        return n == null ? 0 : n;
    }

    private void registrar(Long empresaId, String acao, String detalhe) {
        OperadorLogado op = OperadorLogado.atual();
        auditoria.registrar(empresaId, null, op.nome() + " (Vantia Tech)", acao, detalhe);
    }

    private static BigDecimal soma(List<Conta> l) {
        return l.stream().map(Conta::valorMensal).filter(Objects::nonNull).reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    private static String nomes(Collection<String> chaves) {
        List<String> r = new ArrayList<>();
        for (String k : chaves) { Modulo m = Modulo.daChave(k); r.add(m == null ? k : m.nome()); }
        return String.join(", ", r);
    }

    static String reais(BigDecimal v) {
        return "R$ " + String.format(new Locale("pt", "BR"), "%,.2f", v);
    }

    private static String nada(String s) { return s == null ? "sem plano" : s; }

    private static boolean vazio(String s) { return s == null || s.isBlank(); }

    private static String corta(String s, int max) {
        if (s == null || s.isBlank()) return null;
        String t = s.trim();
        return t.length() > max ? t.substring(0, max) : t;
    }
}
