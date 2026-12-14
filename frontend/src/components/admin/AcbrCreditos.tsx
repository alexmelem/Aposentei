import { useCallback, useState } from "react";
import { ActivityIndicator, Linking, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { useFocusEffect } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { BotaoAcao } from "@/src/components/BotaoAcao";

/** Créditos da conta ACBr da plataforma (NFS-e): saldo, limite do aviso à equipe e atalho para recarregar. */
export function AcbrCreditos() {
  const [c, setC] = useState<any>(null);
  const [err, setErr] = useState<string | null>(null);
  const [lim, setLim] = useState("");
  const [busy, setBusy] = useState(false);
  const [ok, setOk] = useState(false);
  const load = useCallback(() => {
    setErr(null);
    return api<any>("/admin/acbr/cota").then((x) => { setC(x); setLim(String(x.limite)); }).catch((e) => setErr(msgErro(e)));
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));
  const salvar = async () => {
    setBusy(true); setOk(false);
    try { await api("/admin/acbr/cota", { method: "PUT", body: JSON.stringify({ limite: Number(lim) }) }); await load(); setOk(true); }
    catch (e) { setErr(msgErro(e)); } finally { setBusy(false); }
  };
  const cor = c?.baixo ? colors.error : colors.success;
  return (
    <View style={s.box} testID="acbr-creditos">
      <Text style={s.h}>Créditos da ACBr (notas fiscais)</Text>
      {err ? <Text style={[s.d, { color: colors.error }]}>{err}</Text> : null}
      {!c && !err ? <ActivityIndicator color={colors.brandPrimary} /> : null}
      {c ? (<>
        <View style={s.row}>
          <MaterialCommunityIcons name={c.baixo ? "alert-circle" : "check-circle"} size={28} color={cor} />
          <View style={{ flex: 1 }}>
            <Text style={[s.n, { color: cor }]} testID="acbr-creditos-saldo">{Number(c.creditos).toLocaleString("pt-BR")} créditos disponíveis</Text>
            <Text style={s.d}>{c.baixo ? "Abaixo do limite: a equipe foi avisada por e-mail e no app." : "Acima do limite de aviso."} Consultado em {c.checado_br}.</Text>
            {c.alertado_br ? <Text style={s.d}>Último aviso: {c.alertado_br}</Text> : null}
          </View>
        </View>
        <Text style={s.d}>Avisar a equipe quando restarem (créditos):</Text>
        <TextInput testID="acbr-limite" value={lim} onChangeText={(t) => setLim(t.replace(/\D/g, ""))} keyboardType="number-pad" style={s.input} />
        <BotaoAcao testID="acbr-limite-salvar" onPress={salvar} disabled={!lim} loading={busy} icon="content-save-outline" title="Salvar limite do aviso" />
        {ok ? <Text style={[s.d, { color: colors.success, fontWeight: "700" }]}>Limite salvo.</Text> : null}
        <Pressable testID="acbr-recarregar" onPress={() => Linking.openURL(c.console)} style={[s.btn, { backgroundColor: colors.surface, borderWidth: 2, borderColor: colors.brandPrimary }]} accessibilityRole="link">
          <Text style={[s.btnT, { color: colors.brandPrimary }]}>Recarregar no console da ACBr</Text>
        </Pressable>
        <Text style={s.d}>A ACBr não permite compra de créditos pela API; a recarga é feita no console dela. Se o saldo zerar, as notas pausam sem cobrar o cliente.</Text>
      </>) : null}
    </View>
  );
}

const s = StyleSheet.create({
  box: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.border, backgroundColor: colors.surface },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  row: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  n: { fontSize: fontSize.base, fontWeight: "800" },
  d: { fontSize: fontSize.sm, color: colors.onSurface, lineHeight: 20 },
  input: { minHeight: 48, borderWidth: 2, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.sm, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surface },
  btn: { minHeight: 48, alignItems: "center", justifyContent: "center", borderRadius: radius.md, backgroundColor: colors.brandPrimary, paddingHorizontal: spacing.md },
  btnT: { color: colors.onBrandPrimary, fontSize: fontSize.base, fontWeight: "800" },
});
