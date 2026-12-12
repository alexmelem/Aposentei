import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from "react-native";
import * as DocumentPicker from "expo-document-picker";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api, API_URL, getToken } from "@/src/utils/api";
import { uploadForm } from "@/src/utils/upload";
import { ApontarDocumento } from "./ApontarDocumento";

const ABAS = [{ k: "03_protocolo_cnis", doc: "CNIS", t: "CNIS (48 pontos)" }, { k: "04_protocolo_ppp", doc: "PPP_FORMAL+PPP_CONTEUDO", t: "PPP (58 pontos)" }];

/** Calibração automática: a IA propõe descrição e rótulo de cada ponto a partir de documento real anonimizado; a equipe aprova. */
export function CalibracaoPanel() {
  const [d, setD] = useState<any>(null);
  const [aba, setAba] = useState(ABAS[0]);
  const [busy, setBusy] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [ver, setVer] = useState(8);
  const load = useCallback(() => api<any>("/admin/calibracao").then(setD).catch(() => setD({})), []);
  useEffect(() => { load(); }, [load]);

  const propor = async () => {
    const r = await DocumentPicker.getDocumentAsync({ type: ["application/pdf", "image/*"], copyToCacheDirectory: true });
    if (r.canceled || !r.assets?.[0]) return;
    const a = r.assets[0];
    setBusy("propor"); setMsg(null);
    try {
      const res = await uploadForm(`${API_URL}/api/admin/calibracao/propor`, { fields: { documento: aba.doc },
        files: { file: { uri: a.uri, name: a.name, mimeType: a.mimeType || "application/pdf" } }, headers: { Authorization: `Bearer ${await getToken()}` } });
      const j = await res.json().catch(() => null);
      setMsg(res.ok ? `Documento lido: ${j.propostos} de ${j.pontos} pontos com rótulo encontrado.` : "Não foi possível ler este arquivo.");
      load();
    } catch { setMsg("Não foi possível ler este arquivo."); } finally { setBusy(null); }
  };
  const aprovar = async (codigos: string[]) => {
    setBusy("aprovar");
    try { const r = await api<any>("/admin/calibracao/aprovar", { method: "POST", body: JSON.stringify({ aba: aba.k, codigos }) }); setMsg(`${r.aprovados} ponto(s) liberados para a leitura.`); load(); }
    catch { setMsg("Não foi possível aprovar."); } finally { setBusy(null); }
  };

  const rejeitar = async (codigos: string[]) => {
    setBusy("rejeitar");
    try { const r = await api<any>("/admin/calibracao/rejeitar", { method: "POST", body: JSON.stringify({ aba: aba.k, codigos }) }); setMsg(`${r.rejeitados} ponto(s) rejeitados. Aguardam nova amostra.`); load(); }
    catch { setMsg("Não foi possível rejeitar."); } finally { setBusy(null); }
  };

  if (!d) return <ActivityIndicator color={colors.brandPrimary} />;
  const cur = d[aba.k] || { propostas: [], amostras: 0, sem_casar_3_docs: [] };
  const fila = cur.propostas.filter((p: any) => p.status === "quarentena");
  const ok = cur.propostas.filter((p: any) => p.status === "aprovado").length;
  return (
    <View style={s.card} testID="calib-panel">
      <Text style={s.t}>Calibração da leitura por IA</Text>
      <Text style={s.small}>Envie um documento real sem dados pessoais (nome, CPF e número de benefício apagados). A IA propõe o que conferir e onde procurar; você aprova.</Text>
      <View style={s.wrap}>{ABAS.map((x) => (
        <Pressable key={x.k} testID={`calib-aba-${x.doc}`} onPress={() => setAba(x)} style={[s.chip, aba.k === x.k && s.chipOn]}>
          <Text style={[s.chipT, aba.k === x.k && { color: colors.onBrandPrimary }]}>{x.t}</Text>
        </Pressable>
      ))}</View>
      <Text style={s.small}>{cur.amostras} documento(s) lidos · {ok} ponto(s) liberados · {fila.length} aguardando aprovação</Text>
      <Pressable testID="calib-propor" style={s.btn} disabled={!!busy} onPress={propor}>
        {busy === "propor" ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnT}>Enviar documento para calibrar</Text>}
      </Pressable>
      {fila.slice(0, ver).map((p: any) => (
        <View key={p.codigo} style={s.ponto} testID={`calib-ponto-${p.codigo}`}>
          <Text style={[s.small, { flexGrow: 1, flexShrink: 1, flexBasis: 200 }]}>{p.codigo} · {p.descricao || "sem descrição (preencha em Apontar onde ler)"}{p.rotulo_ancora ? ` · procura “${p.rotulo_ancora}”` : ""}{p.local ? ` · pág. ${p.local.pagina}, marcado na imagem` : ""}{p.ancora_conferida === false ? " (foto: rótulo não conferido no texto)" : ""}</Text>
          <View style={s.wrap}>
            <Pressable testID={`calib-ok-${p.codigo}`} accessibilityRole="button" disabled={!!busy} onPress={() => aprovar([p.codigo])} style={s.mini}><Text style={s.outlineT}>Aprovar</Text></Pressable>
            <Pressable testID={`calib-no-${p.codigo}`} accessibilityRole="button" disabled={!!busy} onPress={() => rejeitar([p.codigo])} style={[s.mini, { borderColor: colors.error }]}><Text style={[s.outlineT, { color: colors.error }]}>Rejeitar</Text></Pressable>
          </View>
        </View>
      ))}
      {fila.length > ver ? <Pressable testID="calib-ver-mais" onPress={() => setVer(ver + 10)} style={s.mini}><Text style={s.outlineT}>Ver mais {Math.min(10, fila.length - ver)} de {fila.length - ver}</Text></Pressable> : null}
      {fila.length ? <Pressable testID="calib-aprovar" style={s.outline} disabled={!!busy} onPress={() => aprovar(fila.map((p: any) => p.codigo).slice(0, 60))}>
        {busy === "aprovar" ? <ActivityIndicator color={colors.brandPrimary} /> : <Text style={s.outlineT}>Aprovar os {fila.length} pontos propostos</Text>}
      </Pressable> : null}
      {cur.sem_casar_3_docs.length ? <Text style={[s.small, { color: colors.warning }]}>Sem rótulo em 3 documentos (revisar o ponto): {cur.sem_casar_3_docs.join(", ")}</Text> : null}
      {msg ? <Text testID="calib-msg" style={s.small}>{msg}</Text> : null}
      <ApontarDocumento aba={aba.k} linhas={cur.linhas || []} propostas={cur.propostas} onSalvo={load} />
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.lg, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  t: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  small: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  wrap: { flexDirection: "row", flexWrap: "wrap", gap: spacing.xs },
  chip: { minHeight: 44, paddingHorizontal: spacing.md, borderRadius: radius.lg, borderWidth: 1, borderColor: colors.border, justifyContent: "center" },
  chipOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  chipT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  btn: { minHeight: 48, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
  outline: { minHeight: 44, borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  ponto: { flexDirection: "row", flexWrap: "wrap", alignItems: "center", gap: spacing.xs, padding: spacing.sm, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary },
  mini: { minHeight: 44, paddingHorizontal: spacing.sm, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  outlineT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.brandPrimary },
});
