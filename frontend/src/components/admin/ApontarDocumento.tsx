import { useState } from "react";
import { ActivityIndicator, Image, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import * as DocumentPicker from "expo-document-picker";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

type Ponto = { codigo: string; bloco?: string };

/** A equipe abre a imagem de uma página do documento e toca onde fica cada ponto; a leitura passa a procurar ali. */
export function ApontarDocumento({ aba, linhas, propostas, onSalvo }: { aba: string; linhas: Ponto[]; propostas: any[]; onSalvo: () => void }) {
  const [img, setImg] = useState<{ uri: string; ratio: number } | null>(null);
  const [larg, setLarg] = useState(0);
  const [cod, setCod] = useState<string | null>(null);
  const [mark, setMark] = useState<{ x: number; y: number } | null>(null);
  const [pagina, setPagina] = useState("1");
  const [rotulo, setRotulo] = useState("");
  const [descricao, setDescricao] = useState("");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);

  const abrir = async () => {
    const r = await DocumentPicker.getDocumentAsync({ type: ["image/*"], copyToCacheDirectory: true });
    if (r.canceled || !r.assets?.[0]) return;
    const uri = r.assets[0].uri;
    Image.getSize(uri, (w, h) => setImg({ uri, ratio: w / h }), () => setImg({ uri, ratio: 0.7 }));
    setMark(null); setMsg(null);
  };
  const escolher = (c: string) => {
    setCod(c); setMsg(null);
    const p = propostas.find((x) => x.codigo === c);
    setRotulo(p?.rotulo_ancora || ""); setDescricao(p?.descricao || "");
    setMark(p?.local && String(p.local.pagina) === pagina ? { x: p.local.x, y: p.local.y } : null);
  };
  const salvar = async () => {
    if (!cod || !mark) return;
    setBusy(true); setMsg(null);
    try {
      await api("/admin/calibracao/apontar", { method: "POST", body: JSON.stringify({ aba, codigo: cod, pagina: Math.max(1, parseInt(pagina, 10) || 1), x: mark.x, y: mark.y, rotulo_ancora: rotulo, descricao }) });
      setMsg(`Lugar do ponto ${cod} salvo. Aprove o ponto para a leitura usar.`); onSalvo();
    } catch { setMsg("Não foi possível salvar o lugar."); } finally { setBusy(false); }
  };

  const alt = larg && img ? larg / img.ratio : 0;
  const marcados = propostas.filter((p) => p.local && String(p.local.pagina) === pagina && p.codigo !== cod);
  return (
    <View style={s.box} testID="calib-apontar">
      <Text style={s.t}>Apontar onde ler</Text>
      <Text style={s.small}>Abra a foto ou o print de uma página do documento (sem dados pessoais), escolha o ponto e toque no lugar onde ele aparece.</Text>
      <Pressable testID="calib-apontar-abrir" onPress={abrir} style={s.outline} accessibilityRole="button">
        <Text style={s.outlineT}>{img ? "Trocar a imagem da página" : "Abrir imagem da página"}</Text>
      </Pressable>
      {img ? <>
        <View style={s.linha}>
          <Text style={s.small}>Página</Text>
          <TextInput testID="calib-apontar-pagina" style={[s.input, { width: 64 }]} value={pagina} onChangeText={(v) => { setPagina(v.replace(/\D/g, "").slice(0, 2)); setMark(null); }} keyboardType="number-pad" />
        </View>
        <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: spacing.xs }}>
          {linhas.map((l) => {
            const tem = propostas.some((p) => p.codigo === l.codigo && p.local);
            return (
              <Pressable key={l.codigo} testID={`calib-apontar-cod-${l.codigo}`} onPress={() => escolher(l.codigo)} style={[s.chip, cod === l.codigo && s.chipOn]}>
                <Text style={[s.chipT, cod === l.codigo && { color: colors.onBrandPrimary }]}>{l.codigo}{tem ? " ✓" : ""}</Text>
              </Pressable>
            );
          })}
        </ScrollView>
        {cod ? <Text style={s.small}>{linhas.find((l) => l.codigo === cod)?.bloco || ""} · toque na imagem onde está este ponto.</Text> : <Text style={s.small}>Escolha um ponto acima.</Text>}
        <View onLayout={(e) => setLarg(e.nativeEvent.layout.width)} style={{ width: "100%" }}>
          {alt ? (
            <Pressable testID="calib-apontar-imagem" disabled={!cod} onPress={(e) => {
              const ne: any = e.nativeEvent;  // web (react-native-web): evento do DOM sem locationX; usa offsetX/offsetY
              const lx = ne.locationX ?? ne.offsetX, ly = ne.locationY ?? ne.offsetY;
              if (!Number.isFinite(lx) || !Number.isFinite(ly)) return;
              setMark({ x: Math.min(1, Math.max(0, lx / larg)), y: Math.min(1, Math.max(0, ly / alt)) });
            }}>
              <Image source={{ uri: img.uri }} style={{ width: larg, height: alt, borderRadius: radius.sm }} resizeMode="contain" />
              {marcados.map((p) => (
                <View key={p.codigo} pointerEvents="none" style={[s.dot, s.dotOld, { left: p.local.x * larg - 8, top: p.local.y * alt - 8 }]} />
              ))}
              {mark ? <View pointerEvents="none" testID="calib-apontar-marca" style={[s.dot, { left: mark.x * larg - 12, top: mark.y * alt - 12 }]} /> : null}
            </Pressable>
          ) : null}
        </View>
        {cod ? <>
          <Text style={s.small}>Rótulo como aparece no documento</Text>
          <TextInput testID="calib-apontar-rotulo" style={s.input} value={rotulo} onChangeText={setRotulo} maxLength={120} />
          <Text style={s.small}>O que conferir</Text>
          <TextInput testID="calib-apontar-descricao" style={s.input} value={descricao} onChangeText={setDescricao} maxLength={160} />
          <Pressable testID="calib-apontar-salvar" disabled={!mark || busy} onPress={salvar} style={[s.btn, (!mark || busy) && { opacity: 0.5 }]} accessibilityRole="button">
            {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnT}>{mark ? "Salvar o lugar do ponto" : "Toque na imagem para marcar"}</Text>}
          </Pressable>
        </> : null}
      </> : null}
      {msg ? <Text testID="calib-apontar-msg" style={s.small}>{msg}</Text> : null}
    </View>
  );
}

const s = StyleSheet.create({
  box: { gap: spacing.xs, paddingTop: spacing.sm, borderTopWidth: 1, borderTopColor: colors.divider },
  t: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  small: { fontSize: fontSize.sm, color: colors.muted },
  linha: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  input: { minHeight: 44, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, paddingHorizontal: spacing.sm, fontSize: fontSize.base, color: colors.onSurface },
  chip: { minHeight: 44, paddingHorizontal: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, justifyContent: "center" },
  chipOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  chipT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  dot: { position: "absolute", width: 24, height: 24, borderRadius: 12, borderWidth: 3, borderColor: colors.error, backgroundColor: "transparent" },
  dotOld: { width: 16, height: 16, borderRadius: 8, borderWidth: 2, borderColor: colors.brandPrimary },
  btn: { minHeight: 48, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
  outline: { minHeight: 44, borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  outlineT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.brandPrimary },
});
