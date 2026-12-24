import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Linking, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import * as DocumentPicker from "expo-document-picker";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api, API_URL, getToken } from "@/src/utils/api";
import { uploadForm } from "@/src/utils/upload";

type Sig = { nome: string; email: string; link?: string | null };
type Reg = { assinatura_id: string; nome: string; status: string; signatarios: Sig[]; criado_em: string };
const STATUS: Record<string, string> = { enviado: "Aguardando assinatura", assinado: "Assinado" };

/** Assinatura eletrônica (Autentique) para escritório e contabilidade: cada documento enviado usa 1 crédito fiscal. */
export default function OfficeAssinaturas() {
  const insets = useSafeAreaInsets();
  const [lista, setLista] = useState<Reg[] | null>(null);
  const [disp, setDisp] = useState(true);
  const [arq, setArq] = useState<DocumentPicker.DocumentPickerAsset | null>(null);
  const [nome, setNome] = useState("");
  const [sig, setSig] = useState<Sig[]>([{ nome: "", email: "" }]);
  const [busy, setBusy] = useState(false);
  const [erro, setErro] = useState("");
  const [ok, setOk] = useState("");
  const hdr = useCallback(async () => ({ Authorization: `Bearer ${await getToken()}` }), []);
  const carregar = useCallback(() => {
    api<{ itens: Reg[]; disponivel: boolean }>("/office/assinaturas").then((r) => { setLista(r.itens); setDisp(r.disponivel); }).catch((e) => setErro(String(e?.message || e)));
  }, []);
  useEffect(carregar, [carregar]);
  const escolher = async () => {
    const r = await DocumentPicker.getDocumentAsync({ type: "application/pdf", copyToCacheDirectory: true });
    if (!r.canceled && r.assets?.[0]) { setArq(r.assets[0]); if (!nome) setNome((r.assets[0].name || "").replace(/\.pdf$/i, "")); }
  };
  const enviar = async () => {
    setErro(""); setOk("");
    if (!arq) { setErro("Escolha o PDF que será assinado."); return; }
    if (sig.some((x) => !/^[^@\s]+@[^@\s]+\.[a-z]{2,}$/i.test(x.email.trim()))) { setErro("Informe um e-mail válido para cada pessoa que vai assinar."); return; }
    setBusy(true);
    try {
      const resp = await uploadForm(`${API_URL}/api/office/assinaturas`, {
        fields: { nome, signatarios: JSON.stringify(sig) },
        files: { arquivo: { uri: arq.uri, name: arq.name || "documento.pdf", mimeType: "application/pdf" } }, headers: await hdr(),
      });
      const j = await resp.json().catch(() => null);
      if (!resp.ok) { setErro(j?.detail?.texto || "Não foi possível enviar. Nada foi cobrado."); return; }
      setOk("Documento enviado. Cada pessoa recebe o link de assinatura por e-mail; 1 crédito fiscal foi usado.");
      setArq(null); setNome(""); setSig([{ nome: "", email: "" }]); carregar();
    } finally { setBusy(false); }
  };
  return (
    <View style={[s.tela, { paddingBottom: insets.bottom }]}>
      <ScreenHeader title="Assinatura eletrônica" />
      <ScrollView contentContainerStyle={s.wrap} keyboardShouldPersistTaps="handled">
        <Text style={s.dica}>💡 Envie contratos, procurações ou declarações em PDF para assinatura eletrônica (Autentique). Cada documento enviado usa 1 crédito fiscal; se o envio falhar, nada é cobrado.</Text>
        {!disp ? <Text style={s.erro}>Assinatura eletrônica indisponível no momento.</Text> : null}
        <View style={s.card}>
          <Pressable onPress={escolher} style={s.bt} testID="as-escolher" accessibilityRole="button"><Text style={s.btT}>{arq ? `📄 ${arq.name}` : "Escolher PDF"}</Text></Pressable>
          <TextInput style={s.in} value={nome} onChangeText={setNome} placeholder="Nome do documento" placeholderTextColor={colors.muted} testID="as-nome" />
          <Text style={s.lab}>Quem vai assinar</Text>
          {sig.map((x, i) => (
            <View key={i} style={s.lin}>
              <TextInput style={[s.in, { flex: 1, minWidth: 0 }]} value={x.nome} onChangeText={(t) => setSig(sig.map((y, j) => (j === i ? { ...y, nome: t } : y)))} placeholder="Nome" placeholderTextColor={colors.muted} testID={`as-sig-nome-${i}`} />
              <TextInput style={[s.in, { flex: 1.4, minWidth: 0 }]} value={x.email} onChangeText={(t) => setSig(sig.map((y, j) => (j === i ? { ...y, email: t } : y)))} placeholder="E-mail" autoCapitalize="none" keyboardType="email-address" placeholderTextColor={colors.muted} testID={`as-sig-email-${i}`} />
              {sig.length > 1 ? <Pressable onPress={() => setSig(sig.filter((_, j) => j !== i))} style={[s.link, { minWidth: 44, alignItems: "center" }]} accessibilityLabel="Remover pessoa" testID={`as-sig-remover-${i}`}><Text style={[s.linkT, { color: colors.error }]}>✕</Text></Pressable> : null}
            </View>
          ))}
          {sig.length < 10 ? <Pressable onPress={() => setSig([...sig, { nome: "", email: "" }])} style={s.link} testID="as-mais"><Text style={s.linkT}>+ Outra pessoa</Text></Pressable> : null}
          <Pressable onPress={enviar} disabled={busy || !disp} style={[s.bt, s.btPrim, (busy || !disp) && { opacity: 0.6 }]} testID="as-enviar" accessibilityRole="button">
            {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={[s.btT, { color: colors.onBrandPrimary }]}>Enviar para assinatura (1 crédito)</Text>}
          </Pressable>
          {erro ? <Text style={s.erro} testID="as-erro">{erro}</Text> : null}
          {ok ? <Text style={s.ok} testID="as-ok">{ok}</Text> : null}
        </View>
        <Text style={s.lab}>Documentos enviados</Text>
        {lista === null ? <ActivityIndicator color={colors.brandPrimary} /> : lista.length === 0 ? <Text style={s.p}>Nenhum documento enviado ainda.</Text> : lista.map((r) => (
          <View key={r.assinatura_id} style={s.card} testID={`as-item-${r.assinatura_id}`}>
            <Text style={s.lab}>{r.nome}</Text>
            <Text style={[s.p, r.status === "assinado" && { color: colors.success, fontWeight: "800" }]}>{STATUS[r.status] || r.status} · {new Date(r.criado_em).toLocaleDateString("pt-BR")}</Text>
            {r.signatarios.map((x) => (
              <View key={x.email} style={s.lin}>
                <Text style={[s.p, { flex: 1 }]}>{x.nome || x.email}</Text>
                {x.link ? <Pressable onPress={() => Linking.openURL(String(x.link))} style={s.link}><Text style={s.linkT}>Abrir link</Text></Pressable> : null}
              </View>
            ))}
          </View>
        ))}
      </ScrollView>
    </View>
  );
}

const s = StyleSheet.create({
  tela: { flex: 1, backgroundColor: colors.surfaceSecondary },
  wrap: { padding: spacing.md, gap: spacing.md, width: "100%", maxWidth: "100%", alignSelf: "center" },
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  lab: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted },
  lin: { flexDirection: "row", gap: spacing.sm, alignItems: "center" },
  in: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.md, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surface },
  bt: { minHeight: 48, justifyContent: "center", alignItems: "center", borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, paddingHorizontal: spacing.md, backgroundColor: colors.surface },
  btPrim: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  btT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  link: { minHeight: 44, justifyContent: "center" },
  linkT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary },
  dica: { fontSize: fontSize.sm, color: colors.onSurface, backgroundColor: colors.warningContainer, padding: spacing.sm, borderRadius: radius.md, overflow: "hidden" },
  erro: { fontSize: fontSize.sm, fontWeight: "700", color: colors.error },
  ok: { fontSize: fontSize.sm, fontWeight: "700", color: colors.success },
});
