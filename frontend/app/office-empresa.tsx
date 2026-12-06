import { compartilhar } from "@/src/utils/compartilhar";
import { useEffect, useState } from "react";
import { ActivityIndicator, Platform, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { useLocalSearchParams } from "expo-router";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { CaseSaveBar } from "@/src/components/office/CaseSaveBar";
import { SoProfissional } from "@/src/components/office/SoProfissional";

/** Etapa 16: guia de orientação da empresa (uma pergunta por tela, com "não sei") e entrega com aviso antes do download. */
function OfficeEmpresa() {
  const insets = useSafeAreaInsets();
  const { office } = useLocalSearchParams<{ office: string }>();
  const h = { headers: { "X-Office-Id": String(office || "") } };
  const [telas, setTelas] = useState<any[] | null>(null);
  const [i, setI] = useState(0);
  const [resp, setResp] = useState<Record<string, string>>({});
  const [txt, setTxt] = useState("");
  const [docu, setDocu] = useState<any>(null);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api<any>("/office/empresa/guia", h).then((r) => setTelas(r.telas)).catch(() => { setErr("O guia é do perfil empresa. Cadastre uma empresa em Meu escritório."); setTelas([]); });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [office]);

  const CPF = /\d{3}\.?\d{3}\.?\d{3}-?\d{2}/;
  const responder = async (valor: string) => {
    const t = telas![i];
    if (CPF.test(valor)) { setErr("Tire CPF, nome ou diagnóstico de trabalhador desta resposta."); return; }
    setErr(null);
    const novo: Record<string, string> = { ...resp, [t.id]: valor };
    setResp(novo);
    if (i + 1 < telas!.length) { setTxt(novo[telas![i + 1].id] && novo[telas![i + 1].id] !== "nao_sei" ? novo[telas![i + 1].id] : ""); setI(i + 1); return; }
    setBusy(true); setErr(null);
    try { setDocu(await api<any>("/office/empresa/guia", { method: "POST", body: JSON.stringify({ respostas: novo }), ...h })); }
    catch (e: any) { setErr(String(e?.message || "").includes("trabalhador") ? "Tire nome, CPF ou diagnóstico de trabalhador das respostas." : "Não foi possível gerar agora."); }
    finally { setBusy(false); }
  };
  const baixar = async () => {
    const texto = `${docu.entrega.aviso}\n\n` + docu.itens.map((x: any) => `${x.pergunta}\n${x.resposta === "nao_sei" ? "Não sei" : x.resposta}`).join("\n\n");
    try {
      if (Platform.OS === "web") {  // navegador sem compartilhamento: baixa um arquivo de texto
        const g: any = globalThis as any;
        const url = g.URL.createObjectURL(new g.Blob([texto], { type: "text/plain;charset=utf-8" }));
        const a = g.document.createElement("a");
        a.href = url; a.download = "guia-de-orientacao.txt"; a.click(); g.URL.revokeObjectURL(url);
        return;
      }
      if (await compartilhar(texto, "Guia de orientação") === "falhou") setErr("Não foi possível compartilhar agora. Tente de novo.");
    } catch { setErr("Não foi possível compartilhar agora. Tente de novo."); }
  };

  if (!telas) return <View style={[s.root, s.center]}><ActivityIndicator size="large" color={colors.brandPrimary} /></View>;
  const t = telas[i];
  return (
    <View style={s.root}>
      <ScreenHeader title="Guia de orientação" />
      <ScrollView testID="empresa-screen" keyboardShouldPersistTaps="handled" contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }}>
        {err ? <Text testID="empresa-error" style={[s.small, { color: colors.error, fontWeight: "700" }]}>{err}</Text> : null}
        {docu ? (
          <View style={s.card} testID="empresa-entrega">
            <Text style={s.h}>Documento pronto</Text>
            {docu.itens.map((x: any) => <Text key={x.id} style={s.small}>{x.pergunta} {x.resposta === "nao_sei" ? "Não sei (não encontrado)" : x.resposta}</Text>)}
            <View style={s.aviso} testID="empresa-aviso"><Text style={s.avisoT}>{docu.entrega.aviso}</Text></View>
            <Pressable testID="empresa-download" accessibilityRole="button" style={s.btn} onPress={baixar}><Text style={s.btnT}>Baixar documento</Text></Pressable>
            {office ? <CaseSaveBar office={String(office)} ferramenta="guia_empresa" entrada={{ respostas: resp }} /> : null}
            <Pressable testID="empresa-restart" style={s.outline} onPress={() => { setDocu(null); setResp({}); setI(0); setTxt(""); setErr(null); }}><Text style={s.outlineT}>Responder de novo</Text></Pressable>
          </View>
        ) : t ? (
          <View style={s.card} testID={`empresa-q-${t.id}`}>
            <Text style={s.small}>Bloco {t.bloco} de 6 · {t.titulo} · pergunta {i + 1} de {telas.length}</Text>
            <Text style={s.h}>{t.pergunta}</Text>
            <TextInput testID="empresa-answer" style={[s.input, { minHeight: 80 }]} multiline value={txt} onChangeText={setTxt} placeholder="Sua resposta" placeholderTextColor={colors.muted} />
            <Pressable testID="empresa-next" style={[s.btn, !txt.trim() && { opacity: 0.5 }]} disabled={!txt.trim() || busy} onPress={() => responder(txt.trim())}>
              {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnT}>{i + 1 < telas.length ? "Próxima" : "Gerar documento"}</Text>}
            </Pressable>
            <Pressable testID="empresa-nao-sei" style={s.outline} disabled={busy} onPress={() => responder("nao_sei")}><Text style={s.outlineT}>Não sei</Text></Pressable>
            {i > 0 ? <Pressable testID="empresa-back" style={s.link} onPress={() => { const p = telas[i - 1].id; setErr(null); setTxt(resp[p] && resp[p] !== "nao_sei" ? resp[p] : ""); setI(i - 1); }}><Text style={s.small}>Voltar</Text></Pressable> : null}
          </View>
        ) : null}
      </ScrollView>
    </View>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  center: { alignItems: "center", justifyContent: "center" },
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  small: { fontSize: fontSize.sm, color: colors.muted },
  input: { borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, padding: spacing.sm, fontSize: fontSize.base, color: colors.onSurface, textAlignVertical: "top" },
  aviso: { padding: spacing.sm, borderRadius: radius.md, borderWidth: 2, borderColor: colors.warning },
  avisoT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  btn: { minHeight: 48, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
  outline: { minHeight: 44, borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  outlineT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.brandPrimary },
  link: { minHeight: 44, alignItems: "center", justifyContent: "center" },
});

export default function Tela() {
  return <SoProfissional><OfficeEmpresa /></SoProfissional>;
}
