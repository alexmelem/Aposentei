import { useCallback, useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";

const isoDe = (br: string) => { const m = br.match(/^(\d{2})\/(\d{2})\/(\d{4})$/); return m ? `${m[3]}-${m[2]}-${m[1]}` : ""; };
const br = (iso?: string) => (iso ? `${iso.slice(8, 10)}/${iso.slice(5, 7)}/${iso.slice(0, 4)}` : "");

/** Balão previdenciário: documentos próprios do benefício (com pedido ao cliente), ressalvas da EC 143/2026 e prazo do INSS (Tema 1066) no Calendário. */
export function PrevDocs({ caso, especie, via }: { caso: string; especie: string; via: "adm" | "jud" | "rec" }) {
  const [d, setD] = useState<any>(null);
  const [sel, setSel] = useState<string[]>([]);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const [busy, setBusy] = useState("");
  const [data, setData] = useState("");
  const [num, setNum] = useState("");
  const load = useCallback(() => api<any>(`/office/cases/${caso}/prev-docs?especie=${especie}&via=${via}`).then((r) => { setD(r); setSel(r.docs.filter((x: any) => x.proprio).map((x: any) => x.kind)); }).catch(() => setD(null)), [caso, especie, via]);
  useEffect(() => { load(); }, [load]);
  if (!d) return null;
  const pedir = async () => {
    if (!d.client_id) return setMsg({ ok: false, t: "Este caso não tem cliente vinculado. Vincule na aba Clientes." });
    setBusy("pedir"); setMsg(null);
    try { await api(`/office/clients/${d.client_id}/pedido-docs`, { method: "POST", body: JSON.stringify({ kinds: sel, email: true }) }); setMsg({ ok: true, t: "Pedido enviado ao cliente com o passo a passo de cada documento." }); }
    catch (e) { setMsg({ ok: false, t: msgErro(e, "Não foi possível pedir os documentos agora.") }); } finally { setBusy(""); }
  };
  const protocolar = async () => {
    const iso = isoDe(data);
    if (!iso) return setMsg({ ok: false, t: "Informe a data do pedido no formato dd/mm/aaaa." });
    setBusy("prot"); setMsg(null);
    try { await api(`/office/cases/${caso}/protocolo-inss`, { method: "PUT", body: JSON.stringify({ data: iso, especie, numero: num }) }); setMsg({ ok: true, t: "Prazo marcado no Calendário." }); load(); }
    catch (e) { setMsg({ ok: false, t: msgErro(e, "Não foi possível salvar a data agora.") }); } finally { setBusy(""); }
  };
  const decidido = async () => {
    setBusy("dec"); setMsg(null);
    try { await api(`/office/cases/${caso}/protocolo-inss/decidido`, { method: "POST" }); setMsg({ ok: true, t: "Prazo encerrado: o INSS já decidiu." }); load(); }
    catch (e) { setMsg({ ok: false, t: msgErro(e, "Não foi possível salvar agora.") }); } finally { setBusy(""); }
  };
  const p = d.protocolo && !d.protocolo.decidido ? d.protocolo : null;
  const agora = new Date();
  const hojeLocal = `${agora.getFullYear()}-${String(agora.getMonth() + 1).padStart(2, "0")}-${String(agora.getDate()).padStart(2, "0")}`;
  const venceu = p && p.vence <= hojeLocal;
  return (
    <View style={{ gap: spacing.md }} testID="prev-docs">
      {d.ressalvas.length ? (
        <View style={[s.card, { borderColor: colors.warning, borderWidth: 2 }]} testID="prev-ressalvas">
          <Text style={s.h}>Atenção: Emenda Constitucional 143/2026</Text>
          {d.ressalvas.map((r: string, i: number) => <Text key={i} style={s.p}>• {r}</Text>)}
        </View>
      ) : null}
      <View style={s.card}>
        <Text style={s.h}>Documentos deste pedido</Text>
        <Text style={s.p}>Os próprios do benefício já vêm marcados. Toque para incluir ou tirar e peça ao cliente: ele recebe o passo a passo de cada um.</Text>
        <View style={s.wrap}>
          {d.docs.map((x: any) => { const on = sel.includes(x.kind); return (
            <Pressable key={x.kind} testID={`prev-doc-${x.kind}`} onPress={() => setSel((v) => (on ? v.filter((k) => k !== x.kind) : [...v, x.kind]))} accessibilityRole="checkbox" accessibilityState={{ checked: on }} aria-checked={on}
              style={[s.chip, on && s.chipOn]}><Text style={[s.chipT, on && s.chipTOn]}>{on ? "✓ " : ""}{x.nome}{x.proprio ? " ★" : ""}</Text></Pressable>); })}
        </View>
        <Pressable testID="prev-docs-pedir" disabled={!sel.length || !!busy} onPress={pedir} style={[s.bt, !sel.length && { opacity: 0.5 }]} accessibilityRole="button">
          <Text style={s.btT}>{busy === "pedir" ? "Enviando…" : `Pedir ${sel.length} documento(s) ao cliente`}</Text>
        </Pressable>
      </View>
      {via === "adm" && d.prazo_inss_dias ? (
        <View style={s.card} testID="prev-prazo">
          <Text style={s.h}>Prazo do INSS</Text>
          {p ? (<>
            <Text style={[s.p, venceu && { color: colors.error, fontWeight: "800" }]} testID="prev-prazo-status">Pedido em {br(p.data)} · o INSS tem {p.prazo_dias} dias (Tema 1066 do STF) · vence em {br(p.vence)}.{venceu ? " O prazo passou: cabe mandado de segurança pela demora." : " Está marcado no Calendário."}</Text>
            <Pressable testID="prev-prazo-decidido" onPress={decidido} disabled={!!busy} style={s.link} accessibilityRole="button"><Text style={s.linkT}>O INSS já decidiu</Text></Pressable>
          </>) : <Text style={s.p}>Depois de protocolar, informe a data: o app conta os {d.prazo_inss_dias} dias do acordo no STF (Tema 1066) e avisa no Calendário se o INSS passar do prazo.</Text>}
          <TextInput testID="prev-prazo-data" value={data} onChangeText={setData} placeholder="Data do pedido (dd/mm/aaaa)" keyboardType="number-pad" style={s.input} placeholderTextColor={colors.muted} />
          <TextInput testID="prev-prazo-num" value={num} onChangeText={setNum} placeholder="Número do protocolo (opcional)" style={s.input} placeholderTextColor={colors.muted} />
          <Pressable testID="prev-prazo-salvar" onPress={protocolar} disabled={!!busy} style={s.bt} accessibilityRole="button"><Text style={s.btT}>{busy === "prot" ? "Salvando…" : p ? "Trocar a data" : "Marcar o prazo"}</Text></Pressable>
        </View>
      ) : null}
      {msg ? <Text style={[s.p, { color: msg.ok ? colors.success : colors.error, fontWeight: "700" }]} testID="prev-docs-msg">{msg.t}</Text> : null}
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  h: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  wrap: { flexDirection: "row", flexWrap: "wrap", gap: spacing.xs },
  chip: { minHeight: 44, justifyContent: "center", paddingHorizontal: spacing.sm, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary },
  chipOn: { borderColor: colors.brandPrimary, backgroundColor: colors.brandPrimary },
  chipT: { fontSize: fontSize.sm, color: colors.onSurface, fontWeight: "600" },
  chipTOn: { color: colors.onBrandPrimary },
  bt: { minHeight: 48, justifyContent: "center", alignItems: "center", borderRadius: radius.sm, backgroundColor: colors.brandPrimary, paddingHorizontal: spacing.md },
  btT: { color: colors.onBrandPrimary, fontWeight: "800", fontSize: fontSize.sm },
  input: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, paddingHorizontal: spacing.sm, color: colors.onSurface, fontSize: fontSize.base },
  link: { minHeight: 44, justifyContent: "center" },
  linkT: { color: colors.brandPrimary, fontWeight: "800", fontSize: fontSize.sm },
});
