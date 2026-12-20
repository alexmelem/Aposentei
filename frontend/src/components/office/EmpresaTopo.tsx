import { useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";

// funções do dia a dia de uma empresa, cada uma abre a tela dela
const ATALHOS: [string, string, string][] = [
  ["/folha", "account-hard-hat-outline", "Folha"],
  ["/folha", "fingerprint", "Ponto"],
  ["/fornecedores", "truck-outline", "Fornecedores"],
  ["/conta-digital", "bank-outline", "Conta Digital"],
  ["/agenda-pagamentos", "calendar-clock", "Pagamentos do mês"],
  ["/gastos", "chart-donut", "Gastos e resultado"],
];

/** Topo do Início do perfil Empresa: nome da empresa (o dono pode renomear) e atalhos das funções da empresa. */
export function EmpresaTopo({ nome, owner, onNome }: { nome: string; owner: boolean; onNome: () => void }) {
  const router = useRouter();
  const [edit, setEdit] = useState(false);
  const [v, setV] = useState(nome);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const ok = (v.match(/\p{L}/gu) || []).length >= 3;  // mesma regra do servidor: 3 letras
  const salvar = async () => {
    if (!ok) return;
    setBusy(true); setErr(null);
    try { await api("/office/marca", { method: "POST", body: JSON.stringify({ nome: v.trim() }) }); setEdit(false); onNome(); }
    catch (e) { setErr(msgErro(e, "Não foi possível renomear agora.")); }
    finally { setBusy(false); }
  };
  return (
    <View style={s.root} testID="empresa-topo">
      <View style={s.head}>
        <View style={s.ic}><MaterialCommunityIcons name="office-building" size={28} color={colors.onBrandPrimary} /></View>
        {edit ? (
          <View style={{ flex: 1, gap: spacing.xs }}>
            <TextInput testID="empresa-nome-input" style={s.input} value={v} onChangeText={setV} autoFocus maxLength={120} placeholder="Nome da empresa" placeholderTextColor={colors.muted} onSubmitEditing={salvar} />
            <View style={s.row}>
              <Pressable testID="empresa-nome-salvar" onPress={salvar} disabled={busy || !ok} style={[s.btn, { backgroundColor: colors.brandPrimary, opacity: ok ? 1 : 0.5 }]} accessibilityRole="button">
                {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={[s.btnT, { color: colors.onBrandPrimary }]}>Salvar</Text>}
              </Pressable>
              <Pressable testID="empresa-nome-cancelar" onPress={() => { setEdit(false); setV(nome); setErr(null); }} style={s.btn} accessibilityRole="button"><Text style={s.btnT}>Cancelar</Text></Pressable>
            </View>
          </View>
        ) : (
          <View style={{ flex: 1, minWidth: 0 }}>
            <Text style={s.kicker}>Minha empresa</Text>
            <Text style={s.nome} numberOfLines={2} testID="empresa-nome">{nome}</Text>
          </View>
        )}
        {owner && !edit ? (
          <Pressable testID="empresa-renomear" onPress={() => { setV(nome); setEdit(true); }} style={s.lapis} accessibilityRole="button" accessibilityLabel="Mudar o nome da empresa">
            <MaterialCommunityIcons name="pencil-outline" size={22} color={colors.brandPrimary} />
          </Pressable>
        ) : null}
      </View>
      {err ? <Text style={s.err} testID="empresa-nome-erro">{err}</Text> : null}
      <View style={s.grid}>
        {ATALHOS.map(([rota, ic, t]) => (
          <Pressable key={t} testID={`empresa-atalho-${ic}`} onPress={() => router.push(rota as any)} style={({ pressed }) => [s.at, pressed && { opacity: 0.75 }]} accessibilityRole="button">
            <MaterialCommunityIcons name={ic as any} size={26} color={colors.brandPrimary} />
            <Text style={s.atT} numberOfLines={2}>{t}</Text>
          </Pressable>
        ))}
      </View>
    </View>
  );
}

const s = StyleSheet.create({
  root: { gap: spacing.md, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandTertiary, backgroundColor: colors.surface },
  head: { flexDirection: "row", alignItems: "center", gap: spacing.md },
  ic: { width: 52, height: 52, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  kicker: { fontSize: 12, fontWeight: "800", color: colors.brandPrimary, textTransform: "uppercase", letterSpacing: 0.5 },
  nome: { fontSize: fontSize.xl, fontWeight: "800", color: colors.onSurface },
  lapis: { width: 44, height: 44, borderRadius: 22, alignItems: "center", justifyContent: "center", backgroundColor: colors.brandTertiary },
  input: { minHeight: 48, borderWidth: 1, borderColor: colors.brandPrimary, borderRadius: radius.sm, paddingHorizontal: spacing.sm, fontSize: fontSize.base, color: colors.onSurface },
  row: { flexDirection: "row", gap: spacing.sm },
  btn: { minHeight: 44, paddingHorizontal: spacing.md, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary },
  err: { fontSize: fontSize.sm, color: colors.error, fontWeight: "700" },
  grid: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  at: { flexGrow: 1, flexBasis: "30%", minWidth: 96, minHeight: 84, alignItems: "center", justifyContent: "center", gap: 6, padding: spacing.xs, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary },
  atT: { fontSize: 13, fontWeight: "700", color: colors.onSurface, textAlign: "center" },
});
