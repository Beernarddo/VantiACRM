package tech.vantia.crm.contato;

import tech.vantia.crm.comum.Ref;

import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;

public record ContatoDto(Long id, String nome, String email, String telefone, String celular, String ramal,
                         String cargo, String departamento, List<String> papeis, boolean papelLegal,
                         boolean papelCobranca, boolean papelAutorizacao, boolean papelInstalacao, String observacoes,
                         Ref organizacao, Ref responsavel, LocalDateTime criadoEm, LocalDateTime atualizadoEm,
                         java.util.Map<String, Object> extras) {

    public static ContatoDto de(Contato c) {
        List<String> papeis = new ArrayList<>();
        if (c.isPapelLegal()) papeis.add("Legal");
        if (c.isPapelCobranca()) papeis.add("Cobrança");
        if (c.isPapelAutorizacao()) papeis.add("Autorização");
        if (c.isPapelInstalacao()) papeis.add("Instalação");
        return new ContatoDto(c.getId(), c.getNome(), c.getEmail(), c.getTelefone(), c.getCelular(), c.getRamal(),
                c.getCargo(), c.getDepartamento(), papeis, c.isPapelLegal(), c.isPapelCobranca(), c.isPapelAutorizacao(),
                c.isPapelInstalacao(), c.getObservacoes(), Ref.de(c.getOrganizacao()), Ref.de(c.getResponsavel()),
                c.getCriadoEm(), c.getAtualizadoEm(), tech.vantia.crm.comum.Extras.ler(c.getExtras()));
    }
}
