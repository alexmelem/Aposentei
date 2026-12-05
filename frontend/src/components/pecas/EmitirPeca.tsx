import { useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

/** Cliente: lê o documento inteiro, decide se altera ou emite; emitido fica travado e só baixa. Junto, a lista do que anexar. */
export function EmitirPeca({ p, nome, onAlterar, onEmitido, onBaixar, testID }: {
  p: any; nome: string; onAlterar: () => void; onEmitido: () => void; onBaixar: (f: "pdf" | "docx") => void; testID: string;
}) {
  const [conf, setConf] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const emitir = async () => {
    setBusy(true); setErr("");
    try { await api(`/pecas/${p.peca_id}/validar`, { method: "POST", body: JSON.stringify({ nome: (nome || "Titular").trim().padEnd(3, "."), aceite: true }) }); setConf(false); onEmitido(); }
    catch { setErr("Não foi possível emitir agora. Tente de novo."); } finally { setBusy(false); }  // em erro a confirmação fica aberta com a mensagem
  };
  return (
    <View style={{ gap: spacing.sm }}>
      <View style={s.doc} testID={`${testID}-completo`}>
        <Text style={s.h}>{p.titulo}</Text>
        {p.secoes.map((x: any) => (
          <View key={x.titulo} style={{ gap: spacing.xs }}>
            <Text style={s.sec}>{x.titulo}</Text>
            {x.paragrafos.map((t: string, i: number) => <Text key={i} style={s.par}>{t}</Text>)}
          </View>
        ))}
      </View>
      {p.anexos?.length ? (
        <View style={s.box} testID={`${testID}-anexos`}>
          <Text style={s.t}>Documentos que devem ir junto com o recurso</Text>
          {p.anexos.map((a: any) => (
            <Text key={a.documento} style={[s.small, a.falta && { color: colors.error }]}>• {a.documento}{a.falta ? " (ainda falta enviar)" : ""}</Text>
          ))}
        </View>
      ) : null}
      {p.validada ? (
        <View style={s.box} testID={`${testID}-emitido`}>
          <Text style={s.t}>Documento emitido</Text>
          <Text style={s.small}>Emitido em {p.validada.em_txt}. Esta versão não pode mais ser alterada; agora só é possível baixar.</Text>
          <View style={s.row}>
            <Pressable testID={`${testID}-pdf`} onPress={() => onBaixar("pdf")} style={s.btn} accessibilityRole="button"><Text style={s.btnT}>Baixar PDF</Text></Pressable>
            <Pressable testID={`${testID}-docx`} onPress={() => onBaixar("docx")} style={s.btnO} accessibilityRole="button"><Text style={s.btnOT}>Baixar Word</Text></Pressable>
          </View>
        </View>
      ) : conf ? (
        <View style={s.box} testID={`${testID}-emitir-conf`}>
          <Text style={s.t}>Emitir o documento?</Text>
          <Text style={s.small}>Depois de emitir, o documento fica travado e não poderá mais ser alterado. Você só poderá baixar.</Text>
          {err ? <Text style={[s.small, { color: colors.error }]}>{err}</Text> : null}
          <Pressable testID={`${testID}-emitir-ok`} disabled={busy} onPress={emitir} style={s.btn} accessibilityRole="button">
            {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnT}>Sim, emitir</Text>}
          </Pressable>
          <Pressable testID={`${testID}-emitir-voltar`} onPress={() => setConf(false)} style={s.btnO} accessibilityRole="button"><Text style={s.btnOT}>Voltar</Text></Pressable>
        </View>
      ) : (
        <View style={s.box} testID={`${testID}-decidir`}>
          <Text style={s.t}>Leu e conferiu? Quer alterar algo ou emitir?</Text>
          <View style={s.row}>
            <Pressable testID={`${testID}-alterar`} onPress={onAlterar} style={s.btnO} accessibilityRole="button"><Text style={s.btnOT}>Alterar</Text></Pressable>
            <Pressable testID={`${testID}-emitir`} onPress={() => setConf(true)} style={s.btn} accessibilityRole="button"><Text style={s.btnT}>Emitir</Text></Pressable>
          </View>
        </View>
      )}
    </View>
  );
}

const s = StyleSheet.create({
  doc: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  sec: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface, marginTop: spacing.xs },
  par: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 24 },
  box: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.brandPrimary, backgroundColor: colors.surfaceSecondary },
  t: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  small: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  row: { flexDirection: "row", gap: spacing.sm },
  btn: { flex: 1, minHeight: 52, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary, textAlign: "center", paddingHorizontal: spacing.xs },
  btnO: { flex: 1, minHeight: 48, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnOT: { fontSize: fontSize.base, fontWeight: "700", color: colors.brandPrimary, textAlign: "center", paddingHorizontal: spacing.xs },
});
