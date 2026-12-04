import { useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

export type Registro = { tipo: string; numero: string; uf: string; aceite: boolean };
const ERR: Record<string, string> = {
  registro_formato: "Confira o número (4 a 6 dígitos) e a UF (duas letras).", aceite_obrigatorio: "Marque “Confirmo a declaração” para salvar.",
  registro_recusado: "Esta declaração foi recusada. Fale com o suporte.",
};
export const registroErro = (code: string) => ERR[code];

/** Regra 05, texto literal: "Seu registro profissional". Só formato é validado; o conselho não é consultado. */
export function RegistroForm({ tipoFixo, onSalvar, salvarTitulo = "Salvar declaração", busy, erro }: {
  tipoFixo?: "OAB" | "CRC"; onSalvar: (r: Registro) => void; salvarTitulo?: string; busy?: boolean; erro?: string | null;
}) {
  const [r, setR] = useState<Registro>({ tipo: tipoFixo || "OAB", numero: "", uf: "", aceite: false });
  const [texto, setTexto] = useState("");
  useEffect(() => { api<any>("/registro").then((d) => setTexto(d.texto)).catch(() => {}); }, []);
  const ok = /^\d{4,6}$/.test(r.numero) && r.uf.length === 2 && r.aceite;
  return (
    <View style={s.box} testID="registro-form">
      <Text style={s.h}>Seu registro profissional</Text>
      {!tipoFixo ? (
        <View style={s.row}>
          {(["OAB", "CRC"] as const).map((t) => (
            <Pressable key={t} testID={`registro-tipo-${t}`} onPress={() => setR({ ...r, tipo: t })} accessibilityRole="radio" accessibilityState={{ selected: r.tipo === t }}
              style={[s.chip, r.tipo === t && s.chipOn]}><Text style={[s.chipT, r.tipo === t && { color: colors.onBrandPrimary }]}>{t}</Text></Pressable>
          ))}
        </View>
      ) : <Text style={s.lbl}>Tipo de registro: {tipoFixo}</Text>}
      <View style={s.row}>
        <View style={{ flex: 2, gap: 4 }}>
          <Text style={s.lbl}>Número</Text>
          <TextInput testID="registro-numero" value={r.numero} onChangeText={(v) => setR({ ...r, numero: v.replace(/\D/g, "").slice(0, 6) })} keyboardType="number-pad" placeholder="Ex.: 123456" placeholderTextColor={colors.muted} style={s.input} />
        </View>
        <View style={{ flex: 1, gap: 4 }}>
          <Text style={s.lbl}>UF</Text>
          <TextInput testID="registro-uf" value={r.uf} onChangeText={(v) => setR({ ...r, uf: v.replace(/[^a-zA-Z]/g, "").toUpperCase().slice(0, 2) })} autoCapitalize="characters" placeholder="PA" placeholderTextColor={colors.muted} style={s.input} />
        </View>
      </View>
      <Text style={s.small}>{texto || "Declaro que o registro informado é verdadeiro e que sou responsável pela informação. O sistema não consulta o conselho de classe e não confirma este número."}</Text>
      <Pressable testID="registro-aceite" onPress={() => setR({ ...r, aceite: !r.aceite })} accessibilityRole="checkbox" accessibilityState={{ checked: r.aceite }} style={s.check}>
        <MaterialCommunityIcons name={r.aceite ? "checkbox-marked" : "checkbox-blank-outline"} size={28} color={r.aceite ? colors.brandPrimary : colors.muted} />
        <Text style={s.lbl}>Confirmo a declaração</Text>
      </Pressable>
      {erro ? <Text style={[s.small, { color: colors.error }]} testID="registro-erro">{erro}</Text> : null}
      <Pressable testID="registro-salvar" disabled={!ok || busy} onPress={() => onSalvar(r)} accessibilityRole="button" style={[s.btn, (!ok || busy) && { opacity: 0.5 }]}>
        <Text style={s.btnT}>{busy ? "Salvando..." : salvarTitulo}</Text>
      </Pressable>
      <Text style={s.small}>Você pode alterar ou remover esta declaração a qualquer momento.</Text>
    </View>
  );
}

const s = StyleSheet.create({
  box: { gap: spacing.sm },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  row: { flexDirection: "row", gap: spacing.sm, flexWrap: "wrap" },
  chip: { minHeight: 48, minWidth: 72, paddingHorizontal: spacing.md, borderRadius: radius.pill, borderWidth: 1, borderColor: colors.border, alignItems: "center", justifyContent: "center" },
  chipOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  chipT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  lbl: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  input: { minHeight: 56, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, paddingHorizontal: spacing.md, fontSize: fontSize.base, color: colors.onSurface },
  small: { fontSize: fontSize.sm, lineHeight: 22, color: colors.muted },
  check: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 48 },
  btn: { minHeight: 56, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
});
