import { useCallback, useEffect, useState } from "react";
import { Image, Linking, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { API_URL, api, getToken } from "@/src/utils/api";
import { PrimaryButton } from "../PrimaryButton";

type Img = { imagem_id: string; prompt: string; origem: string; em: string };

/** Criar imagens de divulgação com o Gemini (Nano Banana). Chave própria primeiro; se falhar, a da Emergent. */
export function ImagemIACard() {
  const [prompt, setPrompt] = useState("");
  const [lista, setLista] = useState<Img[]>([]);
  const [tok, setTok] = useState("");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const load = useCallback(() => { api<Img[]>("/admin/ai/imagens").then(setLista).catch(() => {}); }, []);
  useEffect(() => { load(); getToken().then((t) => setTok(t || "")); }, [load]);
  const criar = async () => {
    setBusy(true); setMsg(null);
    try { const r = await api<Img>("/admin/ai/imagens", { method: "POST", body: JSON.stringify({ prompt: prompt.trim() }) }); setMsg({ ok: true, t: r.origem === "gemini_proprio" ? "Imagem criada com o seu Gemini." : "Imagem criada com a IA da Emergent." }); setPrompt(""); load(); }
    catch { setMsg({ ok: false, t: "Não foi possível criar a imagem agora. Tente outra descrição." }); } finally { setBusy(false); }
  };
  const url = (id: string) => `${API_URL}/api/admin/ai/imagens/${id}?token=${encodeURIComponent(tok)}`;
  return (
    <View style={s.card} testID="imagem-ia-card">
      <Text style={s.h}>Criar imagens com IA</Text>
      <Text style={s.muted}>Descreva a imagem para divulgação ou para a página web. Leva de 20 a 60 segundos.</Text>
      <TextInput testID="imagem-ia-prompt" style={[s.input, { minHeight: 80, textAlignVertical: "top" }]} value={prompt} onChangeText={setPrompt} multiline maxLength={2000}
        placeholder="Ex.: casal de aposentados sorrindo na varanda, luz do fim de tarde" placeholderTextColor={colors.muted} />
      <PrimaryButton testID="imagem-ia-criar" title="Criar imagem" loading={busy} disabled={prompt.trim().length < 5} onPress={criar} />
      {msg ? <Text style={[s.muted, { color: msg.ok ? colors.success : colors.error, fontWeight: "700" }]} testID="imagem-ia-msg">{msg.t}</Text> : null}
      <View style={s.grid}>
        {tok ? lista.map((i) => (
          <Pressable key={i.imagem_id} testID={`imagem-ia-${i.imagem_id}`} onPress={() => Linking.openURL(url(i.imagem_id))} style={s.item} accessibilityRole="imagebutton" accessibilityLabel={i.prompt}>
            <Image source={{ uri: url(i.imagem_id) }} style={s.img} resizeMode="cover" />
            <Text style={s.small} numberOfLines={2}>{i.prompt}</Text>
          </Pressable>
        )) : null}
      </View>
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  muted: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 21 },
  small: { fontSize: 13, color: colors.muted },
  input: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, padding: spacing.sm, color: colors.onSurface, fontSize: fontSize.base },
  grid: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  item: { width: 150, gap: 4 },
  img: { width: 150, height: 150, borderRadius: radius.sm, backgroundColor: colors.surfaceSecondary },
});
