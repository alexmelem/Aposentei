import { useState } from "react";
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import * as DocumentPicker from "expo-document-picker";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { Arquivo, ehPdf, paginaPdf } from "@/src/utils/paginaPdf";
import { PaginaMarcada } from "@/src/components/PaginaMarcada";

type Ponto = { codigo: string; bloco?: string };

/** A equipe abre uma página do documento (foto, print ou PDF) e toca onde fica cada ponto; a leitura passa a procurar ali. */
export function ApontarDocumento({ aba, linhas, propostas, onSalvo }: { aba: string; linhas: Ponto[]; propostas: any[]; onSalvo: () => void }) {
  const [arq, setArq] = useState<Arquivo | null>(null);
  const [img, setImg] = useState<string | null>(null);
  const [paginas, setPaginas] = useState(1);
  const [pagina, setPagina] = useState(1);
  const [pagTxt, setPagTxt] = useState("1");
  const [cod, setCod] = useState<string | null>(null);
  const [mark, setMark] = useState<{ x: number; y: number } | null>(null);
  const [rotulo, setRotulo] = useState("");
  const [descricao, setDescricao] = useState("");
  const [busy, setBusy] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  const desenhar = async (a: Arquivo, n: number) => {
    setBusy("pagina"); setMsg(null);
    try { const r = await paginaPdf("/admin/calibracao/pagina", a, n); setImg(r.imagem); setPaginas(r.paginas); setPagina(r.pagina); }
    catch { setMsg("Não foi possível abrir este PDF."); } finally { setBusy(null); }
  };
  const abrir = async () => {
    const r = await DocumentPicker.getDocumentAsync({ type: ["application/pdf", "image/*"], copyToCacheDirectory: true });
    if (r.canceled || !r.assets?.[0]) return;
    const a = r.assets[0];
    setArq(a); setMark(null); setMsg(null); setPagina(1); setPagTxt("1"); setPaginas(1);
    if (ehPdf(a)) { setImg(null); desenhar(a, 1); } else setImg(a.uri);
  };
  const irPara = (n: number) => {
    const p = cod ? propostas.find((x) => x.codigo === cod) : null;
    setMark(p?.local && p.local.pagina === n ? { x: p.local.x, y: p.local.y } : null);
    if (arq && ehPdf(arq)) desenhar(arq, n); else setPagina(n);
  };
  const escolher = (c: string) => {
    setCod(c); setMsg(null);
    const p = propostas.find((x) => x.codigo === c);
    setRotulo(p?.rotulo_ancora || ""); setDescricao(p?.descricao || "");
    setMark(p?.local && p.local.pagina === pagina ? { x: p.local.x, y: p.local.y } : null);
  };
  const salvar = async () => {
    if (!cod || !mark) return;
    setBusy("salvar"); setMsg(null);
    try {
      await api("/admin/calibracao/apontar", { method: "POST", body: JSON.stringify({ aba, codigo: cod, pagina, x: mark.x, y: mark.y, rotulo_ancora: rotulo, descricao }) });
      setMsg(`Lugar do ponto ${cod} salvo. Aprove o ponto para a leitura usar.`); onSalvo();
    } catch { setMsg("Não foi possível salvar o lugar."); } finally { setBusy(null); }
  };

  const pdf = !!arq && ehPdf(arq);
  const marcas = [
    ...propostas.filter((p) => p.local && p.local.pagina === pagina && p.codigo !== cod).map((p) => ({ id: p.codigo, x: p.local.x, y: p.local.y })),
    ...(mark ? [{ id: "atual", x: mark.x, y: mark.y, forte: true }] : []),
  ];
  return (
    <View style={s.box} testID="calib-apontar">
      <Text style={s.t}>Apontar onde ler</Text>
      <Text style={s.small}>Abra o PDF, a foto ou o print do documento (sem dados pessoais), escolha o ponto e toque no lugar onde ele aparece. A leitura procura o ponto em qualquer lugar do documento (a versão, a ordem e o tamanho podem mudar); o lugar marcado é só um lembrete de atenção especial.</Text>
      <Pressable testID="calib-apontar-abrir" onPress={abrir} style={s.outline} accessibilityRole="button">
        <Text style={s.outlineT}>{arq ? "Trocar o documento" : "Abrir PDF ou imagem"}</Text>
      </Pressable>
      {arq ? <>
        <View style={s.linha}>
          {pdf ? <>
            <Pressable testID="calib-apontar-ant" accessibilityRole="button" disabled={pagina <= 1 || !!busy} onPress={() => irPara(pagina - 1)} style={[s.mini, pagina <= 1 && s.off]}><Text style={s.outlineT}>‹ Anterior</Text></Pressable>
            <Text testID="calib-apontar-pag" style={[s.label, { flex: 1, textAlign: "center" }]}>Página {pagina} de {paginas}</Text>
            <Pressable testID="calib-apontar-prox" accessibilityRole="button" disabled={pagina >= paginas || !!busy} onPress={() => irPara(pagina + 1)} style={[s.mini, pagina >= paginas && s.off]}><Text style={s.outlineT}>Próxima ›</Text></Pressable>
          </> : <>
            <Text style={s.label}>Esta imagem é a página</Text>
            <TextInput testID="calib-apontar-pagina" style={[s.input, { width: 64 }]} value={pagTxt} keyboardType="number-pad"
              onChangeText={(v) => { const t = v.replace(/\D/g, "").slice(0, 2); setPagTxt(t); const n = parseInt(t, 10); if (n >= 1 && n <= 40) irPara(n); }} />
          </>}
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
        <Text style={s.small}>{cod ? `${linhas.find((l) => l.codigo === cod)?.bloco || cod} · toque na página onde está este ponto.` : "Escolha um ponto acima."}</Text>
        {busy === "pagina" ? <View style={s.carregando}><ActivityIndicator color={colors.brandPrimary} /><Text style={s.small}>Abrindo a página…</Text></View>
          : img ? <PaginaMarcada testID="calib-apontar-imagem" uri={img} marcas={marcas} onToque={cod ? (x, y) => setMark({ x, y }) : undefined} /> : null}
        {cod ? <View style={s.form}>
          <Text style={s.label}>Rótulo como aparece no documento</Text>
          <TextInput testID="calib-apontar-rotulo" style={s.input} value={rotulo} onChangeText={setRotulo} maxLength={120} placeholder="Ex.: NIT:" placeholderTextColor={colors.muted} />
          <Text style={s.label}>O que conferir</Text>
          <TextInput testID="calib-apontar-descricao" style={s.input} value={descricao} onChangeText={setDescricao} maxLength={160} placeholder="Ex.: número e formato do NIT" placeholderTextColor={colors.muted} />
          <Pressable testID="calib-apontar-salvar" disabled={!mark || !!busy} onPress={salvar} style={[s.btn, (!mark || !!busy) && s.off]} accessibilityRole="button">
            {busy === "salvar" ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnT}>{mark ? "Salvar o lugar do ponto" : "Toque na página para marcar"}</Text>}
          </Pressable>
        </View> : null}
      </> : null}
      {msg ? <Text testID="calib-apontar-msg" style={[s.small, { color: colors.onSurface }]}>{msg}</Text> : null}
    </View>
  );
}

const s = StyleSheet.create({
  box: { gap: spacing.sm, paddingTop: spacing.md, borderTopWidth: 1, borderTopColor: colors.divider },
  t: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  label: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  small: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  linha: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  form: { gap: spacing.xs, padding: spacing.sm, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary, borderWidth: 1, borderColor: colors.divider },
  input: { minHeight: 44, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, paddingHorizontal: spacing.sm, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surface },
  chip: { minHeight: 44, paddingHorizontal: spacing.md, borderRadius: radius.lg, borderWidth: 1, borderColor: colors.border, justifyContent: "center" },
  chipOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  chipT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  carregando: { minHeight: 160, alignItems: "center", justifyContent: "center", gap: spacing.xs, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border },
  btn: { minHeight: 48, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
  outline: { minHeight: 48, borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  outlineT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.brandPrimary },
  mini: { minHeight: 44, paddingHorizontal: spacing.sm, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  off: { opacity: 0.4 },
});
