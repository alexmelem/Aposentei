import { useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";

// funções do dia a dia de cada perfil: "/rota" abre a tela; "@Aba|fiscal" abre a área do espaço
const ATALHOS: Record<string, [string, string, string][]> = {
  empresa: [["/pdv", "point-of-sale", "PDV · Caixa"], ["/os", "clipboard-check-outline", "Ordens de serviço"], ["/folha", "account-hard-hat-outline", "Folha"], ["/folha?ponto=1", "fingerprint", "Ponto e presença"], ["/fornecedores", "truck-outline", "Fornecedores"],
    ["/conta-digital", "bank-outline", "Conta Digital"], ["/agenda-pagamentos", "calendar-clock", "Pagamentos do mês"], ["/gastos", "chart-donut", "Gastos e resultado"]],
  escritorio: [["@Clientes", "account-search-outline", "Clientes e casos"], ["@Publicacoes", "newspaper-variant-outline", "Publicações"], ["@Agenda", "calendar-month-outline", "Prazos e agenda"],
    ["@Pecas", "file-document-edit-outline", "Peças e análises"], ["@Tempo", "calculator-variant-outline", "Tempo de contribuição"], ["@Gestão", "finance", "Financeiro"]],
  contabil: [["@Clientes", "account-search-outline", "Clientes"], ["/folha", "account-hard-hat-outline", "Folha"], ["@Fiscal|nfse", "receipt-text-outline", "Notas e guias"],
    ["@Fiscal|esocial", "account-hard-hat-outline", "eSocial"], ["@Agenda", "calendar-month-outline", "Obrigações e agenda"], ["@Gestão", "finance", "Financeiro"]],
};
const TOPO: Record<string, [string, string, string]> = { empresa: ["Minha empresa", "office-building", "Nome da empresa"], escritorio: ["Meu escritório", "scale-balance", "Nome do escritório"],
  contabil: ["Minha contabilidade", "calculator-variant", "Nome da contabilidade"] };

/** Topo do Início de cada perfil profissional: nome do espaço (o dono pode renomear) e atalhos das funções do perfil. */
export function EmpresaTopo({ nome, owner, onNome, kind = "empresa", onIr, pode = () => true }: { nome: string; owner: boolean; onNome: () => void; kind?: string; onIr?: (aba: string, fiscal?: string) => void; pode?: (aba: string) => boolean }) {
  const router = useRouter();
  const [kicker, icone, ph] = TOPO[kind] || TOPO.escritorio;
  const atalhos = (ATALHOS[kind] || ATALHOS.escritorio).filter(([r]) => !r.startsWith("@") || pode(r.slice(1).split("|")[0]));
  const abrir = (r: string) => (r.startsWith("@") ? onIr?.(r.slice(1).split("|")[0], r.split("|")[1]) : router.push(r as any));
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
        <View style={s.ic}><MaterialCommunityIcons name={icone as any} size={28} color={colors.onBrandPrimary} /></View>
        {edit ? (
          <View style={{ flex: 1, gap: spacing.xs }}>
            <TextInput testID="empresa-nome-input" style={s.input} value={v} onChangeText={setV} autoFocus maxLength={120} placeholder={ph} placeholderTextColor={colors.muted} onSubmitEditing={salvar} />
            <View style={s.row}>
              <Pressable testID="empresa-nome-salvar" onPress={salvar} disabled={busy || !ok} style={[s.btn, { backgroundColor: colors.brandPrimary, opacity: ok ? 1 : 0.5 }]} accessibilityRole="button">
                {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={[s.btnT, { color: colors.onBrandPrimary }]}>Salvar</Text>}
              </Pressable>
              <Pressable testID="empresa-nome-cancelar" onPress={() => { setEdit(false); setV(nome); setErr(null); }} style={s.btn} accessibilityRole="button"><Text style={s.btnT}>Cancelar</Text></Pressable>
            </View>
          </View>
        ) : (
          <View style={{ flex: 1, minWidth: 0 }}>
            <Text style={s.kicker}>{kicker}</Text>
            <Text style={s.nome} numberOfLines={2} testID="empresa-nome">{nome}</Text>
          </View>
        )}
        {owner && !edit ? (
          <Pressable testID="empresa-renomear" onPress={() => { setV(nome); setEdit(true); }} style={s.lapis} accessibilityRole="button" accessibilityLabel={`Mudar o ${ph.toLowerCase()}`}>
            <MaterialCommunityIcons name="pencil-outline" size={22} color={colors.brandPrimary} />
          </Pressable>
        ) : null}
      </View>
      {err ? <Text style={s.err} testID="empresa-nome-erro">{err}</Text> : null}
      <View style={s.grid}>
        {atalhos.map(([rota, ic, t]) => (
          <Pressable key={t} testID={`topo-atalho-${t.split(" ")[0].toLowerCase()}`} onPress={() => abrir(rota)} style={({ pressed }) => [s.at, pressed && { opacity: 0.75 }]} accessibilityRole="button">
            <MaterialCommunityIcons name={ic as any} size={26} color={colors.brandPrimary} />
            <Text style={s.atT} numberOfLines={2} adjustsFontSizeToFit minimumFontScale={0.8}>{t}</Text>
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
  atT: { fontSize: 12, fontWeight: "700", color: colors.onSurface, textAlign: "center" },
});
