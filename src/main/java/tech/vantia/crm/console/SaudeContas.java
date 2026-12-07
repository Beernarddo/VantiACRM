package tech.vantia.crm.console;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;

import java.sql.Timestamp;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.temporal.ChronoUnit;
import java.util.*;

/**
 * Como cada conta está: uso (quem entrou, o que foi lançado), passos da implantação, integrações com
 * problema e o nível de risco de cancelar. Consultas agrupadas por empresa (uma por tabela, não por conta).
 */
@Component
public class SaudeContas {

    /** Sem ninguém entrar há tantos dias a conta vira risco; metade disso já pede atenção. */
    static final int DIAS_RISCO = 10;
    static final int DIAS_ATENCAO = 5;
    /** Depois disso a implantação incompleta conta como parada. */
    static final int DIAS_IMPLANTACAO = 14;

    public enum Nivel { BOA, ATENCAO, RISCO, SUSPENSA }

    public record Passo(String chave, String nome, boolean feito) { }

    public record Saude(Nivel nivel, List<String> motivos, long usuariosAtivos7, long usuariosAtivos30, long oportunidades30,
                        long mensagens30, int passosFeitos, int passosTotal, List<Passo> passos, Boolean whatsappConectado,
                        long whatsappFalhas7, long lojas, long lojasErros7) { }

    /** O que a conta é, para decidir os passos e o risco. */
    record Base(long id, boolean ativa, LocalDateTime criadoEm, LocalDateTime ultimoAcesso, Set<String> modulos,
                Integer limiteUsuarios, LocalDate testeAte) { }

    private final JdbcTemplate jdbc;

    public SaudeContas(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    Map<Long, Saude> calcular(Collection<Base> contas) {
        LocalDateTime agora = LocalDateTime.now();
        Timestamp d7 = Timestamp.valueOf(agora.minusDays(7)), d30 = Timestamp.valueOf(agora.minusDays(30));
        Map<Long, Long> ativos7 = contar("select empresa_id, count(*) from usuarios where ativo = true and ultimo_acesso >= ? group by empresa_id", d7);
        Map<Long, Long> ativos30 = contar("select empresa_id, count(*) from usuarios where ativo = true and ultimo_acesso >= ? group by empresa_id", d30);
        Map<Long, Long> usuarios = contar("select empresa_id, count(*) from usuarios where ativo = true group by empresa_id");
        Map<Long, Long> entraram = contar("select empresa_id, count(*) from usuarios where ativo = true and ultimo_acesso is not null group by empresa_id");
        Map<Long, Long> ops = contar("select empresa_id, count(*) from oportunidades group by empresa_id");
        Map<Long, Long> ops30 = contar("select empresa_id, count(*) from oportunidades where criado_em >= ? group by empresa_id", d30);
        Map<Long, Long> orgs = contar("select empresa_id, count(*) from organizacoes group by empresa_id");
        Map<Long, Long> contatos = contar("select empresa_id, count(*) from contatos group by empresa_id");
        Map<Long, Long> msgs30 = contar("select empresa_id, count(*) from mensagens where criado_em >= ? group by empresa_id", d30);
        Map<Long, Long> falhas7 = contar("select empresa_id, count(*) from mensagens where canal = 'WHATSAPP' and status = 'FALHOU' and criado_em >= ? group by empresa_id", d7);
        Map<Long, Long> whats = contar("select empresa_id, count(*) from canais where tipo = 'WHATSAPP' and ativo = true group by empresa_id");
        Map<Long, Long> lojas = contar("select empresa_id, count(*) from lojas where ativo = true group by empresa_id");
        Map<Long, Long> lojasErro = contar("select empresa_id, count(*) from loja_eventos where resultado = 'ERRO' and recebido_em >= ? group by empresa_id", d7);
        Set<Long> comDocumento = new HashSet<>(jdbc.queryForList("select id from empresas where documento is not null and documento <> ''", Long.class));

        Map<Long, Saude> r = new HashMap<>();
        for (Base b : contas) {
            long id = b.id();
            List<Passo> passos = new ArrayList<>();
            passos.add(new Passo("empresa", "Dados da empresa (CNPJ)", comDocumento.contains(id)));
            boolean equipe = b.limiteUsuarios() == null || b.limiteUsuarios() > 1;
            if (equipe) {
                passos.add(new Passo("equipe", "Equipe convidada", n(usuarios, id) >= 2));
                passos.add(new Passo("entraram", "Equipe já entrou", n(entraram, id) >= 2));
            }
            passos.add(new Passo("clientes", "Clientes cadastrados", n(orgs, id) + n(contatos, id) > 0));
            passos.add(new Passo("oportunidade", "Primeira oportunidade lançada", n(ops, id) > 0));
            boolean temWhats = b.modulos().contains("whatsapp");
            if (temWhats) passos.add(new Passo("whatsapp", "WhatsApp conectado", n(whats, id) > 0));
            if (b.modulos().contains("lojas")) passos.add(new Passo("lojas", "Loja virtual conectada", n(lojas, id) > 0));
            int feitos = (int) passos.stream().filter(Passo::feito).count();

            List<String> risco = new ArrayList<>(), atencao = new ArrayList<>();
            long idade = ChronoUnit.DAYS.between(b.criadoEm().toLocalDate(), agora.toLocalDate());
            if (b.ativa()) {
                if (b.ultimoAcesso() == null) {
                    if (idade > 3) risco.add("Ninguém entrou ainda (conta criada há " + idade + " dias)");
                } else {
                    long parado = ChronoUnit.DAYS.between(b.ultimoAcesso().toLocalDate(), agora.toLocalDate());
                    if (parado >= DIAS_RISCO) risco.add("Ninguém entra há " + parado + " dias");
                    else if (parado >= DIAS_ATENCAO) atencao.add("Sem acesso há " + parado + " dias");
                }
                if (idade > DIAS_IMPLANTACAO && feitos < passos.size()) {
                    String m = "Implantação parada: " + feitos + " de " + passos.size() + " passos";
                    if (feitos * 2 < passos.size()) risco.add(m); else atencao.add(m);
                }
                long f = n(falhas7, id);
                if (f > 0) atencao.add(f + " mensagem(ns) de WhatsApp falharam na semana");
                long le = n(lojasErro, id);
                if (le > 0) atencao.add("Loja virtual: " + le + " pedido(s) com erro na semana");
                if (b.testeAte() != null) {
                    long faltam = ChronoUnit.DAYS.between(agora.toLocalDate(), b.testeAte());
                    if (faltam <= 3) atencao.add(faltam <= 0 ? "Teste grátis acaba hoje" : "Teste grátis acaba em " + faltam + " dia(s)");
                }
            }
            Nivel nivel = !b.ativa() ? Nivel.SUSPENSA : !risco.isEmpty() ? Nivel.RISCO : !atencao.isEmpty() ? Nivel.ATENCAO : Nivel.BOA;
            List<String> motivos = new ArrayList<>(risco);
            motivos.addAll(atencao);
            r.put(id, new Saude(nivel, motivos, n(ativos7, id), n(ativos30, id), n(ops30, id), n(msgs30, id), feitos, passos.size(),
                    passos, temWhats ? n(whats, id) > 0 : null, n(falhas7, id), n(lojas, id), n(lojasErro, id)));
        }
        return r;
    }

    private Map<Long, Long> contar(String sql, Object... args) {
        Map<Long, Long> m = new HashMap<>();
        jdbc.query(sql, rs -> { m.put(rs.getLong(1), rs.getLong(2)); }, args);
        return m;
    }

    private static long n(Map<Long, Long> m, long id) {
        return m.getOrDefault(id, 0L);
    }
}
