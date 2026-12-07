package tech.vantia.crm.loja;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.data.domain.PageRequest;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import tech.vantia.crm.auditoria.AuditoriaService;
import tech.vantia.crm.canal.Telefones;
import tech.vantia.crm.comum.Cofre;
import tech.vantia.crm.comum.NegocioException;
import tech.vantia.crm.comum.Ref;
import tech.vantia.crm.comum.Referencias;
import tech.vantia.crm.contato.Contato;
import tech.vantia.crm.contato.ContatoRepository;
import tech.vantia.crm.contato.ContatoService;
import tech.vantia.crm.distribuicao.DistribuicaoService;
import tech.vantia.crm.empresa.EmpresaService;
import tech.vantia.crm.oportunidade.Oportunidade;
import tech.vantia.crm.oportunidade.OportunidadeDto;
import tech.vantia.crm.oportunidade.OportunidadeRepository;
import tech.vantia.crm.oportunidade.OportunidadeService;
import tech.vantia.crm.usuario.Usuario;

import java.time.LocalDateTime;
import java.util.List;
import java.util.Map;

/**
 * Lojas virtuais: cadastro (Configurações › Lojas virtuais, admin) e o que fazer com cada pedido.
 * Pedido novo vira oportunidade na etapa escolhida; pago vira venda ganha; cancelado vira perdida.
 * O cliente da loja vira contato (achado pelo e-mail ou telefone).
 */
@Service
@Transactional
public class LojaService {

    /** Segredos da loja (cifrados). segredo = chave do webhook; token e lojaId só na Nuvemshop. */
    public record Config(String segredo, String token, String lojaId) { }

    public record LojaReq(Loja.Plataforma plataforma, String nome, String segredo, String token, String lojaId,
                          Long etapaId, Long responsavelId, Boolean ganharQuandoPago, Boolean ativo) { }

    public record EventoDto(LocalDateTime recebidoEm, String pedido, String evento, LojaEvento.Resultado resultado,
                            String detalhe, Long oportunidadeId) { }

    public record LojaDto(Long id, Loja.Plataforma plataforma, String nome, boolean ativo, String webhookUrl, Ref etapa,
                          Ref responsavel, boolean ganharQuandoPago, int pedidos, LocalDateTime ultimoPedidoEm, String lojaId,
                          String segredoFinal, boolean temToken, List<EventoDto> eventos) { }

    private static final ObjectMapper JSON = new ObjectMapper();

    private final LojaRepository repo;
    private final LojaEventoRepository eventos;
    private final Cofre cofre;
    private final Referencias refs;
    private final OportunidadeService oportunidades;
    private final OportunidadeRepository opRepo;
    private final ContatoService contatoService;
    private final ContatoRepository contatos;
    private final DistribuicaoService distribuicao;
    private final EmpresaService empresa;
    private final String urlPublica;

    public LojaService(LojaRepository repo, LojaEventoRepository eventos, Cofre cofre, Referencias refs,
                       OportunidadeService oportunidades, OportunidadeRepository opRepo, ContatoService contatoService,
                       ContatoRepository contatos, DistribuicaoService distribuicao, EmpresaService empresa,
                       @Value("${vantia.url-publica}") String urlPublica) {
        this.repo = repo;
        this.eventos = eventos;
        this.cofre = cofre;
        this.refs = refs;
        this.oportunidades = oportunidades;
        this.opRepo = opRepo;
        this.contatoService = contatoService;
        this.contatos = contatos;
        this.distribuicao = distribuicao;
        this.empresa = empresa;
        this.urlPublica = urlPublica.replaceAll("/+$", "");
    }

    // ---------- cadastro ----------

    @Transactional(readOnly = true)
    public List<LojaDto> listar() {
        return repo.todas().stream().map(this::dto).toList();
    }

    public LojaDto criar(LojaReq r) {
        if (r.plataforma() == null) throw invalido("Escolha a plataforma.");
        Loja l = new Loja(r.plataforma(), Cofre.aleatorio(24), refs.eu());
        preencher(l, r, null);
        repo.save(l);
        AuditoriaService.anotar("LOJA", "Ligou a loja " + l.getNome() + " (" + l.getPlataforma() + ")");
        return dto(l);
    }

    public LojaDto atualizar(Long id, LojaReq r) {
        Loja l = buscar(id);
        preencher(l, r, config(l));
        if (r.ativo() != null) l.setAtivo(r.ativo());
        AuditoriaService.anotar("LOJA", "Alterou a loja " + l.getNome());
        return dto(l);
    }

    public void excluir(Long id) {
        Loja l = buscar(id);
        AuditoriaService.anotar("LOJA", "Removeu a loja " + l.getNome());
        eventos.deleteAll(repo.eventos(id, PageRequest.of(0, 100000)));
        repo.delete(l);
    }

    private void preencher(Loja l, LojaReq r, Config atual) {
        String nome = r.nome() == null || r.nome().isBlank() ? null : r.nome().trim();
        if (nome == null) throw invalido("Dê um nome para a loja.");
        l.setNome(nome.length() > 80 ? nome.substring(0, 80) : nome);
        String segredo = manter(r.segredo(), atual == null ? null : atual.segredo());
        if (segredo == null) {
            throw invalido(l.getPlataforma() == Loja.Plataforma.NUVEMSHOP ? "Informe o Client Secret do app da Nuvemshop."
                    : "Informe o segredo do webhook (a chave de assinatura que a plataforma mostra).");
        }
        String token = manter(r.token(), atual == null ? null : atual.token());
        String lojaId = r.lojaId() == null || r.lojaId().isBlank() ? (atual == null ? null : atual.lojaId()) : r.lojaId().trim();
        if (l.getPlataforma() == Loja.Plataforma.NUVEMSHOP && (token == null || lojaId == null)) {
            throw invalido("Na Nuvemshop, informe também o token de acesso e o ID da loja.");
        }
        try {
            l.setConfig(cofre.cifrar(JSON.writeValueAsString(new Config(segredo, token, lojaId))));
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
        l.setEtapa(r.etapaId() == null ? null : refs.etapa(r.etapaId()));
        l.setResponsavel(r.responsavelId() == null ? null : refs.responsavel(r.responsavelId()));
        l.setGanharQuandoPago(r.ganharQuandoPago() == null || r.ganharQuandoPago());
    }

    public Config config(Loja l) {
        try {
            return l.getConfig() == null ? null : JSON.readValue(cofre.decifrar(l.getConfig()), Config.class);
        } catch (Exception e) {
            throw new IllegalStateException("Configuração da loja ilegível.", e);
        }
    }

    private LojaDto dto(Loja l) {
        Config c = config(l);
        String s = c == null ? null : c.segredo();
        return new LojaDto(l.getId(), l.getPlataforma(), l.getNome(), l.isAtivo(), urlPublica + "/api/publico/lojas/" + l.getChave(),
                Ref.de(l.getEtapa()), Ref.de(l.getResponsavel()), l.isGanharQuandoPago(), l.getPedidos(), l.getUltimoPedidoEm(),
                c == null ? null : c.lojaId(), s == null ? null : "••••" + s.substring(Math.max(0, s.length() - 4)),
                c != null && c.token() != null,
                repo.eventos(l.getId(), PageRequest.of(0, 8)).stream().map(e -> new EventoDto(e.getRecebidoEm(), e.getPedido(),
                        e.getEvento(), e.getResultado(), e.getDetalhe(), e.getOportunidadeId())).toList());
    }

    private Loja buscar(Long id) {
        return repo.buscar(id).orElseThrow(() -> NegocioException.naoEncontrado("Loja"));
    }

    // ---------- pedido recebido (já na empresa da loja, como quem a cadastrou) ----------

    public LojaEvento processar(Long lojaId, Pedidos.Pedido p, String evento) {
        Loja l = buscar(lojaId);
        String codigo = "loja" + l.getId() + ":" + p.id();
        Oportunidade o = opRepo.porCodigoExterno(codigo).orElse(null);
        LojaEvento.Resultado res;
        if (o == null) {
            if (p.situacao() == Pedidos.Situacao.CANCELADO) {
                return eventos.save(new LojaEvento(l.getId(), p.numero(), evento, LojaEvento.Resultado.IGNORADO,
                        "Pedido já chegou cancelado.", null));
            }
            Contato c = contato(p, l);
            Usuario dono = l.getResponsavel() != null ? l.getResponsavel()
                    : distribuicao.escolher(nomePlataforma(l), null, p.resumoItens());
            if (dono == null) dono = l.getCriadoPor();
            List<String> tipos = empresa.personalizacao().tipos();
            String tipo = tipos.stream().filter(t -> t.equalsIgnoreCase("Loja virtual")).findFirst().orElse(null);
            String produto = p.itens().isEmpty() ? null : corta(p.itens().get(0).nome(), 120);
            String titulo = corta("Pedido " + p.numero() + (p.cliente() != null ? " · " + p.cliente() : ""), 160);
            OportunidadeDto criada = oportunidades.criar(new OportunidadeService.OportunidadeReq(titulo, p.total(),
                    l.getEtapa() == null ? null : l.getEtapa().getId(), null, c == null ? null : c.getId(), dono.getId(),
                    null, nomePlataforma(l), codigo, produto, tipo, null, null, Map.of()));
            o = oportunidades.buscar(criada.id());
            if (!p.itens().isEmpty()) oportunidades.registrar(o, corta("Itens do pedido: " + p.resumoItens(), 390));
            l.contarPedido();
            res = LojaEvento.Resultado.CRIADA;
        } else {
            res = LojaEvento.Resultado.ATUALIZADA;
        }
        if (p.situacao() == Pedidos.Situacao.PAGO && o.getStatus() == Oportunidade.Status.ABERTA && l.isGanharQuandoPago()) {
            oportunidades.ganhar(o.getId());
            res = LojaEvento.Resultado.GANHA;
        } else if (p.situacao() == Pedidos.Situacao.CANCELADO && o.getStatus() != Oportunidade.Status.PERDIDA) {
            if (o.getStatus() == Oportunidade.Status.GANHA) oportunidades.reabrir(o.getId());
            oportunidades.perderImportada(o.getId(), "Pedido cancelado");
            res = LojaEvento.Resultado.PERDIDA;
        }
        return eventos.save(new LojaEvento(l.getId(), p.numero(), evento, res,
                (p.cliente() == null ? "" : p.cliente() + " · ") + "R$ " + p.total().toPlainString().replace('.', ','), o.getId()));
    }

    public void registrarErro(Long lojaId, String pedido, String evento, String erro) {
        eventos.save(new LojaEvento(lojaId, pedido, evento, LojaEvento.Resultado.ERRO, erro, null));
    }

    private Contato contato(Pedidos.Pedido p, Loja l) {
        if (p.email() != null) {
            var achado = contatos.porEmail(p.email().toLowerCase()).stream().findFirst();
            if (achado.isPresent()) return achado.get();
        }
        if (p.telefone() != null && Telefones.final8(p.telefone()).length() == 8) {
            var achado = contatos.porFinalDeTelefone("%" + Telefones.final8(p.telefone()) + "%").stream()
                    .filter(c -> Telefones.mesmo(c.getCelular(), p.telefone()) || Telefones.mesmo(c.getTelefone(), p.telefone())).findFirst();
            if (achado.isPresent()) return achado.get();
        }
        if (p.cliente() == null && p.email() == null) return null;
        String email = p.email() != null && p.email().matches("[^@\\s]+@[^@\\s]+\\.[^@\\s]+") ? corta(p.email(), 160) : null;
        var novo = contatoService.criar(new ContatoService.ContatoReq(corta(p.cliente() != null ? p.cliente() : p.email(), 120),
                email, null, null, "Cliente da loja " + l.getNome(), null, null, corta(p.telefone(), 30), null, null,
                null, null, null, null, Map.of()));
        return contatos.findById(novo.id()).orElse(null);
    }

    private static String nomePlataforma(Loja l) {
        return switch (l.getPlataforma()) {
            case SHOPIFY -> "Shopify";
            case WOOCOMMERCE -> "WooCommerce";
            case NUVEMSHOP -> "Nuvemshop";
        };
    }

    private static String manter(String novo, String atual) {
        return novo == null || novo.isBlank() ? atual : novo.trim();
    }

    private static String corta(String s, int m) {
        return s == null ? null : (s.length() > m ? s.substring(0, m) : s);
    }

    private static NegocioException invalido(String m) {
        return new NegocioException(HttpStatus.BAD_REQUEST, m);
    }
}
