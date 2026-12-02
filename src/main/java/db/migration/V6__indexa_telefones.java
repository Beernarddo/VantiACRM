package db.migration;

import org.flywaydb.core.api.migration.BaseJavaMigration;
import org.flywaydb.core.api.migration.Context;

import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.Statement;

/**
 * Preenche a coluna de "só dígitos" dos telefones que já existiam antes da V5, para a busca por
 * número achar também os registros antigos. Em Java porque o REGEXP_REPLACE muda entre H2 e PostgreSQL.
 */
public class V6__indexa_telefones extends BaseJavaMigration {

    @Override
    public void migrate(Context context) throws Exception {
        indexar(context, "organizacoes", "busca_telefones", "telefone");
        indexar(context, "leads", "busca_telefone", "telefone");
        indexar(context, "contatos", "busca_telefones", "telefone");
    }

    private static void indexar(Context context, String tabela, String destino, String origem) throws Exception {
        try (Statement s = context.getConnection().createStatement();
             ResultSet rs = s.executeQuery("SELECT id, " + origem + " FROM " + tabela + " WHERE " + origem + " IS NOT NULL");
             PreparedStatement up = context.getConnection().prepareStatement(
                     "UPDATE " + tabela + " SET " + destino + " = ? WHERE id = ?")) {
            while (rs.next()) {
                String digitos = rs.getString(2).replaceAll("\\D", "");
                up.setString(1, digitos.isEmpty() ? null : digitos);
                up.setLong(2, rs.getLong(1));
                up.addBatch();
            }
            up.executeBatch();
        }
    }
}
