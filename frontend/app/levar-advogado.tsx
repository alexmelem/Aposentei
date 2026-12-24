import { useCallback, useState } from "react";
import { MarcaEscritorio } from "@/src/components/office/MarcaEscritorio";
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useFocusEffect } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

const ITENS: [string, string][] = [["relatorio", "Relatório do caso"], ["documentos", "Documentos enviados"], ["mapa_prova", "Mapa de prova"]];
const ESTADO: Record<string, string> = { aguardando: "Aguardando o advogado", vinculada: "Advogado com acesso", revogada: "Acesso cancelado", expirado: "Código expirado" };

/** Levar meu caso a um advogado: o titular escolhe o que compartilhar, gera um código de 6 dígitos e pode cancelar depois. */
export default function LevarAdvogado() {
  const [sel, setSel] = useState<string[]>(["relatorio"]);
  const [ok, setOk] = useState(false);
  const [cod, setCod] = useState<string | null>(null);
  const [lista, setLista] = useState<any[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => { api<any[]>("/app/casos/meu/transferencias").then(setLista).catch(() => setLista([])); }, []);
  useFocusEffect(load);
  const tog = (k: string) => setSel((x) => (x.includes(k) ? x.filter((y) => y !== k) : [...x, k]));
  const gerar = async () => {
    setBusy(true); setErr(null);
    try { const r = await api<any>("/app/casos/meu/transferencia", { method: "POST", body: JSON.stringify({ itens: sel, consentimento: ok }) }); setCod(r.codigo); setOk(false); load(); }
    catch (e: any) { setErr(String(e?.message) === "limite_codigos" ? "Você já tem 5 códigos ativos. Cancele um antes de gerar outro." : "Não foi possível gerar o código agora."); }
    finally { setBusy(false); }
  };
  const [conf, setConf] = useState<string | null>(null);
  const revogar = async (id: string) => {
    if (conf !== id) { setConf(id); return; }
    setConf(null);
    try { await api(`/app/casos/meu/transferencia/${id}`, { method: "DELETE" }); } catch { setErr("Não foi possível cancelar o acesso agora. Tente de novo."); }
    load();
  };
  return (
    <View style={s.root}>
      <ScreenHeader title="Levar meu caso a um advogado" />
      <ScrollView contentContainerStyle={s.scroll}>
        <Text style={s.lead}>Você escolhe o que o advogado vai ver. Nada é compartilhado sem a sua confirmação.</Text>
        {ITENS.map(([k, t]) => (
          <Pressable key={k} testID={`levar-item-${k}`} onPress={() => tog(k)} accessibilityRole="checkbox" accessibilityState={{ checked: sel.includes(k) }} style={[s.row, sel.includes(k) && s.rowOn]}>
            <MaterialCommunityIcons name={sel.includes(k) ? "checkbox-marked" : "checkbox-blank-outline"} size={26} color={sel.includes(k) ? colors.brandPrimary : colors.muted} />
            <Text style={s.t}>{t}</Text>
          </Pressable>
        ))}
        <Text style={s.lead}>O advogado recebe um código para abrir este caso. Você pode cancelar o acesso depois.</Text>
        <Pressable testID="levar-consentimento" onPress={() => setOk(!ok)} accessibilityRole="checkbox" accessibilityState={{ checked: ok }} style={s.row}>
          <MaterialCommunityIcons name={ok ? "checkbox-marked" : "checkbox-blank-outline"} size={26} color={ok ? colors.brandPrimary : colors.muted} />
          <Text style={[s.t, { flex: 1 }]}>Confirmo que quero compartilhar só o que marquei acima.</Text>
        </Pressable>
        <Pressable testID="levar-gerar" disabled={!ok || !sel.length || busy} onPress={gerar} style={[s.btn, (!ok || !sel.length || busy) && { opacity: 0.5 }]} accessibilityRole="button">
          <Text style={s.btnT}>Gerar código de compartilhamento</Text>
        </Pressable>
        {err ? <Text style={[s.lead, { color: colors.error }]} testID="levar-erro">{err}</Text> : null}
        {cod ? (
          <View style={s.codeBox} testID="levar-codigo">
            <Text style={s.small}>Passe este código ao advogado. Ele vale 7 dias e abre uma única vez.</Text>
            <Text style={s.code} selectable>{cod.slice(0, 3)} {cod.slice(3)}</Text>
          </View>
        ) : null}
        <Text style={s.h2}>Compartilhamentos</Text>
        {lista === null ? <ActivityIndicator color={colors.brandPrimary} /> : !lista.length ? <Text style={s.small}>Nenhum compartilhamento ainda.</Text> : lista.map((t) => (
          <View key={t.transf_id} style={s.card} testID={`levar-transf-${t.transf_id}`}>
            <MarcaEscritorio marca={t.marca} legenda="Escritório que cuida do seu caso" testID={`levar-marca-${t.transf_id}`} />
            <Text style={s.t}>{ESTADO[t.status] || t.status}{t.escritorio ? ` · ${t.escritorio}` : ""}</Text>
            <Text style={s.small}>{t.itens_nomes.join(", ")}</Text>
            {(t.devolutivas || []).map((d: any) => (
              <View key={d.id} style={s.dev}><Text style={s.t}>{d.titulo}</Text><Text style={s.small}>{d.texto}</Text></View>
            ))}
            {["aguardando", "vinculada"].includes(t.status) ? (
              <Pressable testID={`levar-revogar-${t.transf_id}`} onPress={() => revogar(t.transf_id)} style={s.link} accessibilityRole="button"><Text style={s.linkT}>{conf === t.transf_id ? "Toque de novo para confirmar" : "Cancelar acesso"}</Text></Pressable>
            ) : null}
          </View>
        ))}
      </ScrollView>
    </View>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  scroll: { padding: spacing.lg, gap: spacing.md, width: "100%", maxWidth: "100%", alignSelf: "center" },
  lead: { fontSize: fontSize.base, lineHeight: 24, color: colors.muted },
  small: { fontSize: fontSize.sm, color: colors.muted },
  h2: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface, marginTop: spacing.sm },
  t: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  row: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 60, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary },
  rowOn: { borderColor: colors.brandPrimary },
  card: { padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary, gap: spacing.xs },
  dev: { padding: spacing.sm, borderRadius: radius.sm, backgroundColor: colors.surface, gap: 2 },
  codeBox: { padding: spacing.lg, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary, borderWidth: 2, borderColor: colors.brandPrimary, alignItems: "center", gap: spacing.sm },
  code: { fontSize: 40, fontWeight: "900", letterSpacing: 6, color: colors.onSurface },
  btn: { minHeight: 56, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.md },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
  link: { minHeight: 44, justifyContent: "center" },
  linkT: { fontSize: fontSize.base, fontWeight: "700", color: colors.brandPrimary, textDecorationLine: "underline" },
});
