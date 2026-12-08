import { useState } from "react";
import { ActivityIndicator, Linking, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import * as Clipboard from "expo-clipboard";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api, API_URL, getToken } from "@/src/utils/api";

const CAMPOS: { id: string; rotulo: string; so?: "ctc" }[] = [
  { id: "orgao", rotulo: "Nome do órgão ou da prefeitura" },
  { id: "cargo", rotulo: "Cargo que você tinha" },
  { id: "matricula", rotulo: "Matrícula (se souber)" },
  { id: "pis", rotulo: "PIS/PASEP (se souber)" },
  { id: "inicio", rotulo: "Entrada (dd/mm/aaaa)" },
  { id: "fim", rotulo: "Saída (dd/mm/aaaa, ou 'atual' se ainda trabalha)" },
  { id: "cidade", rotulo: "Cidade" },
  { id: "parte_anos", rotulo: "Quantos anos quer trazer (vazio = todo o tempo)", so: "ctc" },
];

/** Pedido pronto para o cliente entregar: DTC e DTS ao RH do órgão, ou CTC ao instituto de previdência do servidor. */
export function PedidoOrgao({ tipos, testID = "pedido-orgao" }: { tipos: ("dtc" | "ctc")[]; testID?: string }) {
  const [aberto, setAberto] = useState(false);
  const [tipo, setTipo] = useState<"dtc" | "ctc">(tipos[0]);
  const [d, setD] = useState<Record<string, string>>({});
  const [res, setRes] = useState<{ pid: string; texto: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");
  const gerar = async () => {
    setBusy(true); setMsg(""); setRes(null);
    try { setRes(await api<any>("/pedidos-orgao", { method: "POST", body: JSON.stringify({ tipo, ...d }) })); }
    catch (e: any) { setMsg(String(e?.message || "") === "muitos_pedidos" ? "Muitos pedidos seguidos. Espere um pouco e tente de novo." : "Não foi possível gerar agora. Confira os campos e tente de novo."); }
    finally { setBusy(false); }
  };
  const word = async () => res && Linking.openURL(`${API_URL}/api/pedidos-orgao/${res.pid}/docx?token=${encodeURIComponent((await getToken()) || "")}`);
  const copiar = async () => { if (res) { await Clipboard.setStringAsync(res.texto); setMsg("Texto copiado."); } };
  return (
    <View style={s.card} testID={testID}>
      <Pressable onPress={() => setAberto(!aberto)} style={s.head} accessibilityRole="button" accessibilityState={{ expanded: aberto }} testID={`${testID}-toggle`}>
        <MaterialCommunityIcons name="file-document-edit-outline" size={24} color={colors.brandPrimary} />
        <Text style={s.h}>Pedido pronto para entregar ao órgão</Text>
        <MaterialCommunityIcons name={aberto ? "chevron-up" : "chevron-down"} size={24} color={colors.brandPrimary} />
      </Pressable>
      {aberto ? (<>
        <Text style={s.p}>Preencha o que souber. O app monta o pedido com o seu nome e CPF; é só imprimir, assinar e entregar.</Text>
        {tipos.length > 1 ? (
          <View style={s.row}>
            {tipos.map((t) => (
              <Pressable key={t} testID={`${testID}-tipo-${t}`} onPress={() => { setTipo(t); setRes(null); setMsg(""); }} accessibilityRole="radio" accessibilityState={{ selected: tipo === t }} style={[s.tg, tipo === t && s.tgOn]}>
                <Text style={[s.tgT, tipo === t && { color: colors.onBrandPrimary }]}>{t === "dtc" ? "DTC e DTS (RH do órgão)" : "CTC (servidor concursado)"}</Text>
              </Pressable>
            ))}
          </View>
        ) : null}
        {CAMPOS.filter((c) => !c.so || c.so === tipo).map((c) => (
          <View key={c.id} style={{ gap: 4 }}>
            <Text style={s.lbl}>{c.rotulo}</Text>
            <TextInput testID={`${testID}-${c.id}`} value={d[c.id] || ""} onChangeText={(x) => setD((o) => ({ ...o, [c.id]: c.id === "parte_anos" ? x.replace(/\D/g, "").slice(0, 2) : x }))} keyboardType={c.id === "parte_anos" ? "number-pad" : "default"} accessibilityLabel={c.rotulo} style={s.input} placeholderTextColor={colors.muted} />
          </View>
        ))}
        <Pressable testID={`${testID}-gerar`} onPress={gerar} disabled={busy} style={[s.btn, busy && { opacity: 0.6 }]} accessibilityRole="button">
          {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnT}>Gerar o pedido</Text>}
        </Pressable>
        {res ? (<>
          <View style={s.doc} testID={`${testID}-texto`}><Text style={s.p}>{res.texto}</Text></View>
          <View style={s.row}>
            <Pressable testID={`${testID}-word`} onPress={word} style={s.btn2} accessibilityRole="button"><MaterialCommunityIcons name="file-word-box" size={22} color={colors.brandPrimary} /><Text style={s.btn2T}>Baixar em Word</Text></Pressable>
            <Pressable testID={`${testID}-copiar`} onPress={copiar} style={s.btn2} accessibilityRole="button"><MaterialCommunityIcons name="content-copy" size={22} color={colors.brandPrimary} /><Text style={s.btn2T}>Copiar texto</Text></Pressable>
          </View>
        </>) : null}
        {msg ? <Text style={s.p}>{msg}</Text> : null}
      </>) : null}
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface, marginTop: spacing.md },
  head: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 44 },
  h: { flex: 1, fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: 16, color: colors.onSurface, lineHeight: 24 },
  lbl: { fontSize: 15, fontWeight: "700", color: colors.onSurface },
  input: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.md, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surfaceSecondary },
  row: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  tg: { minHeight: 44, paddingHorizontal: spacing.md, justifyContent: "center", borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandPrimary },
  tgOn: { backgroundColor: colors.brandPrimary },
  tgT: { fontSize: 15, fontWeight: "700", color: colors.brandPrimary },
  btn: { minHeight: 52, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onBrandPrimary },
  btn2: { flexDirection: "row", gap: 6, alignItems: "center", minHeight: 48, paddingHorizontal: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary },
  btn2T: { fontSize: 15, fontWeight: "800", color: colors.brandPrimary },
  doc: { padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary },
});
