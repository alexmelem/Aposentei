import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Linking, Platform, Pressable, StyleSheet, Text, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { API_URL, api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { Recolhivel } from "@/src/components/servico/Recolhivel";
import { CobrarCliente } from "@/src/components/office/crm/CobrarCliente";
import { NfseCard } from "@/src/components/office/NfseCard";

const brl = (v: number) => Number(v || 0).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
const br = (i?: string) => (i ? i.slice(0, 10).split("-").reverse().join("/") : "");
const FORMAS: [string, string][] = [["pix", "Pix"], ["dinheiro", "Dinheiro"], ["credito", "Crédito"], ["debito", "Débito"], ["boleto", "Boleto"], ["transferencia", "Transferência"]];
const abrir = (u: string) => { const url = `${API_URL}${u}`; if (Platform.OS === "web") (globalThis as any).open(url, "_blank"); else Linking.openURL(url); };

/** Aba financeira do cliente: pendências, quitação com recibo, emissão de cobrança e de nota fiscal. */
export function FinanceiroCliente({ cid }: { cid: string }) {
  const [d, setD] = useState<any>(null);
  const [sel, setSel] = useState<string[]>([]);
  const [busy, setBusy] = useState("");
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const [forma, setForma] = useState("");
  const [recibo, setRecibo] = useState("");
  const load = useCallback(() => api<any>(`/office/clients/${cid}/financeiro`).then(setD).catch((e) => setD({ erro: msgErro(e) })), [cid]);
  useEffect(() => { load(); }, [load]);
  const quitar = async (todas: boolean) => {
    setBusy(todas ? "todas" : "sel"); setMsg(null);
    try {
      const r = await api<any>(`/office/clients/${cid}/quitacao`, { method: "POST", body: JSON.stringify({ todas, lanc_ids: todas ? [] : sel, forma }) });
      setMsg({ ok: true, t: `${r.quitadas} conta(s) quitada(s).` }); setSel([]); setRecibo(r.recibo_url); load();
    } catch (e) { setMsg({ ok: false, t: msgErro(e) }); } finally { setBusy(""); }
  };
  const gerarRecibo = async () => {
    setBusy("recibo"); setMsg(null);
    try { abrir((await api<any>(`/office/clients/${cid}/quitacao/recibo-link`, { method: "POST", body: JSON.stringify({}) })).recibo_url); }
    catch (e) { setMsg({ ok: false, t: msgErro(e) }); } finally { setBusy(""); }
  };
  if (!d) return <ActivityIndicator color={colors.brandPrimary} />;
  if (d.erro) return <Text style={s.p} testID="cli-fin-erro">{d.erro}</Text>;  // ex.: função da equipe sem acesso ao Financeiro
  const abertas = d.lancamentos.filter((l: any) => !l.pago_em);
  const pagas = d.lancamentos.filter((l: any) => l.pago_em);
  return (
    <View style={s.card} testID="cli-fin">
      <Text style={s.h}>Financeiro do cliente</Text>
      <View style={s.grade}>
        <View style={s.kpi}><Text style={s.kL}>Em aberto</Text><Text style={s.kV} testID="cli-fin-aberto">{brl(d.em_aberto)}</Text></View>
        <View style={s.kpi}><Text style={s.kL}>Vencido</Text><Text style={[s.kV, d.vencido ? { color: colors.error } : null]}>{brl(d.vencido)}</Text></View>
        <View style={s.kpi}><Text style={s.kL}>Pago em 12 meses</Text><Text style={[s.kV, { color: colors.success }]}>{brl(d.pago_12m)}</Text></View>
      </View>
      <Recolhivel titulo={`Pendências financeiras (${d.pendencias})`} resumo={d.pendencias ? "Toque para ver, marcar e dar quitação" : "Nada em aberto"} testID="cli-fin-pend">
        <View style={{ gap: spacing.xs }}>
          {!abertas.length ? <Text style={s.p}>Nenhuma conta em aberto.</Text> : abertas.map((l: any) => { const on = sel.includes(l.lanc_id); return (
            <Pressable key={l.lanc_id} onPress={() => setSel(on ? sel.filter((x) => x !== l.lanc_id) : [...sel, l.lanc_id])} style={[s.lin, on && s.linOn]} testID={`cli-fin-lanc-${l.lanc_id}`} accessibilityRole="checkbox" accessibilityState={{ checked: on }} aria-checked={on}>
              <Text style={s.chk}>{on ? "☑" : "☐"}</Text>
              <View style={{ flex: 1 }}>
                <Text style={s.t}>{l.descricao}</Text>
                <Text style={[s.p, l.situacao === "atrasado" && { color: colors.error }]}>vence {br(l.vencimento)} · {l.situacao === "atrasado" ? "vencida" : "em aberto"}{l.cobranca?.link ? " · cobrança enviada" : ""}</Text>
              </View>
              <Text style={s.t}>{brl(l.valor)}</Text>
            </Pressable>); })}
          {abertas.length ? <>
            <Text style={s.p}>Forma do pagamento recebido</Text>
            <View style={s.row}>
              {FORMAS.map(([k, l]) => <Pressable key={k} onPress={() => setForma(forma === k ? "" : k)} style={[s.chip, forma === k && s.linOn]} testID={`cli-fin-forma-${k}`} accessibilityRole="radio" accessibilityState={{ checked: forma === k }}><Text style={s.t}>{l}</Text></Pressable>)}
            </View>
            <View style={s.row}>
              <Pressable disabled={!sel.length || !!busy} onPress={() => quitar(false)} style={[s.bt, (!sel.length || !!busy) && { opacity: 0.5 }]} testID="cli-fin-quitar-sel" accessibilityRole="button">
                {busy === "sel" ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btT}>Dar quitação ({sel.length})</Text>}
              </Pressable>
              <Pressable disabled={!!busy} onPress={() => quitar(true)} style={[s.bt2, !!busy && { opacity: 0.5 }]} testID="cli-fin-quitar-todas" accessibilityRole="button">
                {busy === "todas" ? <ActivityIndicator color={colors.brandPrimary} /> : <Text style={s.bt2T}>Quitar tudo em aberto</Text>}
              </Pressable>
            </View>
          </> : null}
          {recibo ? <Pressable onPress={() => abrir(recibo)} style={[s.bt, { alignSelf: "flex-start" }]} testID="cli-fin-abrir-recibo" accessibilityRole="button"><Text style={s.btT}>Abrir recibo de quitação</Text></Pressable> : null}
          {pagas.length ? <>
            <Text style={[s.t, { marginTop: spacing.sm }]}>Recebidas (12 meses)</Text>
            {pagas.slice(-8).map((l: any) => <Text key={l.lanc_id} style={s.p}>✓ {l.descricao} · {brl(l.valor)} · pago em {br(l.pago_em)}</Text>)}
            <Pressable disabled={!!busy} onPress={gerarRecibo} style={[s.bt2, { alignSelf: "flex-start" }]} testID="cli-fin-recibo" accessibilityRole="button"><Text style={s.bt2T}>Recibo de quitação</Text></Pressable>
          </> : null}
          {msg ? <Text style={[s.p, { color: msg.ok ? colors.success : colors.error }]} testID="cli-fin-msg">{msg.t}</Text> : null}
        </View>
      </Recolhivel>
      <Recolhivel titulo="Emitir cobrança" resumo="Pix, boleto ou cartão pela Conta Digital, avulsa ou recorrente" testID="cli-fin-cobrar">
        <CobrarCliente clientId={cid} />
      </Recolhivel>
      <Recolhivel titulo="Emitir nota fiscal (NFS-e)" resumo="Nota de serviço com os dados do cliente já preenchidos" testID="cli-fin-nf">
        <NfseCard tomador={{ doc: d.cliente.doc, nome: d.cliente.nome, email: d.cliente.email }} />
      </Recolhivel>
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.lg, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  grade: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  kpi: { flexGrow: 1, flexBasis: 120, padding: spacing.sm, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary, gap: 2 },
  kL: { fontSize: 12, color: colors.muted, fontWeight: "700" },
  kV: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  lin: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 48, padding: spacing.sm, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border },
  linOn: { borderColor: colors.brandPrimary, backgroundColor: colors.brandTertiary },
  chk: { fontSize: 20, color: colors.brandPrimary },
  chip: { minHeight: 40, paddingHorizontal: spacing.sm, justifyContent: "center", borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border },
  row: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  bt: { minHeight: 48, paddingHorizontal: spacing.md, justifyContent: "center", alignItems: "center", borderRadius: radius.md, backgroundColor: colors.brandPrimary },
  btT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onBrandPrimary },
  bt2: { minHeight: 48, paddingHorizontal: spacing.md, justifyContent: "center", alignItems: "center", borderRadius: radius.md, borderWidth: 1.5, borderColor: colors.brandPrimary },
  bt2T: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary },
});
