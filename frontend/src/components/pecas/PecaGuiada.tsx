import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Linking, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api, API_URL, getToken } from "@/src/utils/api";

export const PECA_SLUGS = ["recurso-negativa", "recurso-indeferimento", "peca-judicial-recurso", "acao-justica", "peticao-revisao", "analise-revisao", "revisao-beneficio"];
const ERROS: Record<string, string> = {
  servico_nao_pago: "Este serviço ainda não foi pago.", servico_nao_consumido: "Use o crédito do serviço antes de montar a peça.",
  relato_curto: "Conte os fatos do caso (pelo menos 2 frases) ou escolha um caso compartilhado pelo cliente.", limite_pecas_dia: "Limite diário de minutas atingido. Tente amanhã.",
  ia_indisponivel: "A IA não respondeu agora. Tente de novo em instantes.", fora_do_escopo: "O cliente não compartilhou o relatório deste caso.",
};

type Props = { slug: string; gerar: string; listar: string; arquivo: (id: string) => string; extra?: Record<string, any>; pedeRelato?: boolean; testID?: string };

/** Peça guiada por IA: monta a minuta com os documentos e a conferência do caso; o que falta vira pendência. */
export function PecaGuiada({ slug, gerar, listar, arquivo, extra, pedeRelato, testID = "peca" }: Props) {
  const [relato, setRelato] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [pecas, setPecas] = useState<any[]>([]);
  const load = useCallback(() => { api<any[]>(listar).then((r) => setPecas(r.filter((p) => p.slug === slug))).catch(() => setPecas([])); }, [listar, slug]);
  useEffect(load, [load]);
  const montar = async () => {
    setBusy(true); setErr(null);
    try { await api(gerar, { method: "POST", body: JSON.stringify({ slug, relato, ...(extra || {}) }) }); load(); }
    catch (e: any) { setErr(ERROS[String(e?.message)] || "Não foi possível montar a minuta agora."); }
    finally { setBusy(false); }
  };
  const abrir = async (id: string, f: string) => Linking.openURL(`${API_URL}/api${arquivo(id)}?formato=${f}&token=${encodeURIComponent((await getToken()) || "")}`);
  const p = pecas[0];
  return (
    <View style={s.card} testID={testID}>
      <View style={s.row}><MaterialCommunityIcons name="file-sign" size={26} color={colors.brandPrimary} /><Text style={s.h}>Montar a peça com IA</Text></View>
      <Text style={s.small}>{pedeRelato ? "A IA monta a minuta com o relato que você escrever abaixo." : "A IA usa os documentos e a conferência do caso."} O que faltar aparece marcado para completar antes de protocolar.</Text>
      <TextInput testID={`${testID}-relato`} value={relato} onChangeText={setRelato} multiline maxLength={3000} placeholderTextColor={colors.muted} style={s.input}
        placeholder={pedeRelato ? "Conte os fatos do caso: o que foi pedido, quando, o que o INSS respondeu" : "Quer acrescentar algo? (opcional) Ex.: o que aconteceu, datas que lembra"} />
      <Pressable testID={`${testID}-montar`} disabled={busy} onPress={montar} style={[s.btn, busy && { opacity: 0.6 }]} accessibilityRole="button">
        {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnT}>{p ? "Montar nova versão" : "Montar minuta"}</Text>}
      </Pressable>
      {busy ? <Text style={s.small}>Montando a minuta. Leva até 1 minuto.</Text> : null}
      {err ? <Text style={[s.small, { color: colors.error }]} testID={`${testID}-erro`}>{err}</Text> : null}
      {p ? (
        <View style={s.prev} testID={`${testID}-resultado`}>
          <Text style={s.t}>{p.titulo} · versão {p.versao}</Text>
          {p.secoes.slice(0, 3).map((x: any) => (
            <View key={x.titulo}><Text style={s.sec}>{x.titulo}</Text><Text style={s.small} numberOfLines={4}>{x.paragrafos.join(" ")}</Text></View>
          ))}
          {p.pendencias?.length ? (<>
            <Text style={[s.sec, { color: colors.warning }]}>Antes de protocolar, complete:</Text>
            {p.pendencias.slice(0, 8).map((x: string) => <Text key={x} style={s.small}>• {x}</Text>)}
          </>) : null}
          <View style={{ flexDirection: "row", gap: spacing.sm }}>
            <Pressable testID={`${testID}-pdf`} onPress={() => abrir(p.peca_id, "pdf")} style={s.btnO}><Text style={s.btnOT}>Abrir PDF</Text></Pressable>
            <Pressable testID={`${testID}-docx`} onPress={() => abrir(p.peca_id, "docx")} style={s.btnO}><Text style={s.btnOT}>Baixar Word</Text></Pressable>
          </View>
          <Text style={s.small}>{p.aviso}</Text>
        </View>
      ) : null}
    </View>
  );
}

const s = StyleSheet.create({
  card: { padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandPrimary, backgroundColor: colors.surfaceSecondary, gap: spacing.sm },
  row: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  sec: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface, marginTop: spacing.xs },
  small: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  input: { minHeight: 96, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface, padding: spacing.sm, fontSize: fontSize.base, color: colors.onSurface, textAlignVertical: "top" },
  btn: { minHeight: 56, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
  prev: { gap: spacing.xs, padding: spacing.sm, borderRadius: radius.sm, backgroundColor: colors.surface },
  btnO: { flex: 1, minHeight: 48, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnOT: { fontSize: fontSize.base, fontWeight: "700", color: colors.brandPrimary },
});
