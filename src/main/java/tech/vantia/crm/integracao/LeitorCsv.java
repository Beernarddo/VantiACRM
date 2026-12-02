package tech.vantia.crm.integracao;

import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.Charset;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;

/**
 * Lê CSV como o Excel brasileiro salva: separador ; (ou , ou tab, detectado), aspas, quebra
 * de linha dentro de aspas, e arquivo em UTF-8 ou Windows-1252 (o "CSV" comum do Excel).
 */
public final class LeitorCsv {

    private LeitorCsv() { }

    public static List<List<String>> ler(byte[] bytes) {
        String texto = decodificar(bytes);
        if (texto.startsWith("﻿")) texto = texto.substring(1);
        char sep = detectarSeparador(texto);
        List<List<String>> linhas = new ArrayList<>();
        List<String> atual = new ArrayList<>();
        StringBuilder campo = new StringBuilder();
        boolean aspas = false;
        for (int i = 0; i < texto.length(); i++) {
            char c = texto.charAt(i);
            if (aspas) {
                if (c == '"') {
                    if (i + 1 < texto.length() && texto.charAt(i + 1) == '"') { campo.append('"'); i++; }
                    else aspas = false;
                } else campo.append(c);
            } else if (c == '"') {
                aspas = true;
            } else if (c == sep) {
                atual.add(campo.toString()); campo.setLength(0);
            } else if (c == '\n' || c == '\r') {
                if (c == '\r' && i + 1 < texto.length() && texto.charAt(i + 1) == '\n') i++;
                atual.add(campo.toString()); campo.setLength(0);
                if (!atual.stream().allMatch(String::isBlank)) linhas.add(atual);
                atual = new ArrayList<>();
            } else campo.append(c);
        }
        atual.add(campo.toString());
        if (!atual.stream().allMatch(String::isBlank)) linhas.add(atual);
        return linhas;
    }

    private static String decodificar(byte[] bytes) {
        try {
            return StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT).onUnmappableCharacter(CodingErrorAction.REPORT)
                    .decode(ByteBuffer.wrap(bytes)).toString();
        } catch (CharacterCodingException e) {
            return new String(bytes, Charset.forName("windows-1252"));
        }
    }

    private static char detectarSeparador(String texto) {
        int fim = texto.indexOf('\n');
        String cabecalho = fim < 0 ? texto : texto.substring(0, fim);
        int pv = 0, v = 0, tab = 0;
        boolean aspas = false;
        for (char c : cabecalho.toCharArray()) {
            if (c == '"') aspas = !aspas;
            else if (!aspas && c == ';') pv++;
            else if (!aspas && c == ',') v++;
            else if (!aspas && c == '\t') tab++;
        }
        if (tab > pv && tab > v) return '\t';
        return pv >= v ? ';' : ',';
    }
}
