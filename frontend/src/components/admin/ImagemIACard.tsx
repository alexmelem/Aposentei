import { useCallback, useEffect, useState } from "react";
import { Image, Linking, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { API_URL, api, getToken } from "@/src/utils/api";
import { PrimaryButton } from "../PrimaryButton";

type Img = { imagem_id: string; prompt: string; origem: string; em: string };
const LOCAIS: [string, string][] = [["hero", "Topo do site"], ["consumidor", "Família"], ["escritorio", "Advogados"], ["contabil", "Contadores"], ["empresa", "Empresas"]];

/** Criar imagens de divulgação com o Gemini (Nano Banana). Chave própria do Gemini primeiro; se falhar, a chave da Emergent (reserva). */
export function ImagemIACard() {
  const [prompt, setPrompt] = useState("");
  const [lista, setLista] = useState<Img[]>([]);
  const [tok, setTok] = useState("");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const [locais, setLocais] = useState<Record<string, string>>({});
  const load = useCallback(() => {
    api<Img[]>("/admin/ai/imagens").then(setLista).catch(() => {});
    api<any>("/admin/ai/imagens-site").then((r) => { setLocais(r.locais || {}); setGal((r.galeria || []).map((x: any) => x.id)); setLeg(Object.fromEntries((r.galeria || []).map((x: any) => [x.id, x.legenda || ""]))); }).catch(() => {});
  }, []);
  const [gal, setGal] = useState<string[]>([]);
  const [leg, setLeg] = useState<Record<string, string>>({});
  const galeria = async (id: string, on: boolean, legenda = "") => {
    setMsg(null);
    try { const r = await api<any>(`/admin/ai/imagens/${id}/galeria`, { method: "POST", body: JSON.stringify({ galeria: on, legenda: on ? legenda.trim() : "" }) }); setGal((r.galeria || []).map((x: any) => x.id)); setMsg({ ok: true, t: on ? "Galeria atualizada na página web." : "Imagem retirada da galeria." }); }
    catch { setMsg({ ok: false, t: "Não foi possível mudar agora." }); }
  };
  const usar = async (id: string, local: string, on: boolean) => {
    setMsg(null);
    try { const r = await api<any>(`/admin/ai/imagens/${id}/usar`, { method: "POST", body: JSON.stringify({ local, usar: on }) }); setLocais(r.locais || {}); setMsg({ ok: true, t: on ? "Imagem publicada no lugar escolhido." : "Imagem retirada." }); }
    catch { setMsg({ ok: false, t: "Não foi possível mudar agora." }); }
  };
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
      <Text style={s.muted}>Toque em um lugar embaixo da imagem para usá-la no topo da página web ou no cartão do perfil (página e app). Toque de novo para tirar.</Text>
      <View style={s.grid}>
        {tok ? lista.map((i) => (
          <View key={i.imagem_id} style={s.item} testID={`imagem-ia-${i.imagem_id}`}>
            <Pressable onPress={() => Linking.openURL(url(i.imagem_id))} accessibilityRole="imagebutton" accessibilityLabel={i.prompt}>
              <Image source={{ uri: url(i.imagem_id) }} style={s.img} resizeMode="cover" />
            </Pressable>
            <Text style={s.small} numberOfLines={2}>{i.prompt}</Text>
            <View style={s.locais}>
              <Pressable testID={`imagem-ia-${i.imagem_id}-galeria`} onPress={() => galeria(i.imagem_id, !gal.includes(i.imagem_id))} style={[s.chip, gal.includes(i.imagem_id) && s.chipOn]} accessibilityRole="button" accessibilityState={{ selected: gal.includes(i.imagem_id) }}>
                <Text style={[s.chipT, gal.includes(i.imagem_id) && { color: colors.onBrandPrimary }]}>{gal.includes(i.imagem_id) ? "✓ " : ""}Galeria</Text>
              </Pressable>
              {LOCAIS.map(([k, t]) => {
                const on = locais[k] === i.imagem_id;
                return (
                  <Pressable key={k} testID={`imagem-ia-${i.imagem_id}-usar-${k}`} onPress={() => usar(i.imagem_id, k, !on)} style={[s.chip, on && s.chipOn]} accessibilityRole="button" accessibilityState={{ selected: on }}>
                    <Text style={[s.chipT, on && { color: colors.onBrandPrimary }]}>{on ? "✓ " : ""}{t}</Text>
                  </Pressable>
                );
              })}
            </View>
            {gal.includes(i.imagem_id) ? (
              <TextInput testID={`imagem-ia-${i.imagem_id}-legenda`} value={leg[i.imagem_id] ?? ""} onChangeText={(v) => setLeg({ ...leg, [i.imagem_id]: v })} maxLength={140}
                onBlur={() => galeria(i.imagem_id, true, leg[i.imagem_id] ?? "")} placeholder="Legenda na galeria (opcional)" placeholderTextColor={colors.muted} style={s.input} />
            ) : null}
          </View>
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
  item: { width: 220, gap: 4 },
  img: { width: 220, height: 160, borderRadius: radius.sm, backgroundColor: colors.surfaceSecondary },
  locais: { flexDirection: "row", flexWrap: "wrap", gap: 6 },
  chip: { borderWidth: 1, borderColor: colors.border, borderRadius: radius.pill, paddingHorizontal: 10, minHeight: 44, justifyContent: "center" },
  chipOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  chipT: { fontSize: 13, color: colors.onSurface, fontWeight: "600" },
});
