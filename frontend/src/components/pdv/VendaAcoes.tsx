import { useEffect, useState } from "react";
import { Linking, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { imprimirCupom, lerLargura, salvarLargura, Largura } from "@/src/utils/cupom";

/** Ações de uma venda do PDV: imprimir cupom (58/80 mm), emitir NFC-e, mandar ao cliente pelo WhatsApp e desfazer a venda. */
export function VendaAcoes({ venda, comprovante, onMudou }: { venda: any; comprovante: string; onMudou?: () => void }) {
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [modo, setModo] = useState<"" | "nfce" | "zap" | "cancelar">("");
  const [campo, setCampo] = useState("");
  const [larg, setLarg] = useState<Largura | null>(null);
  const [nfce, setNfce] = useState<any>(venda.nfce || null);
  const [cancelada, setCancelada] = useState(!!venda.cancelada);
  const comNota = !!nfce?.id && !nfce?.cancelada; // nota válida: o cancelamento vai para a SEFAZ antes
  const minimo = modo === "cancelar" && comNota ? 15 : 3;
  useEffect(() => { lerLargura().then(setLarg).catch(() => {}); }, []);
  const run = async (f: () => Promise<string>) => {
    setBusy(true); setMsg(null);
    try { setMsg({ ok: true, t: await f() }); setModo(""); setCampo(""); onMudou?.(); } catch (e) { setMsg({ ok: false, t: msgErro(e) }); } finally { setBusy(false); }
  };
  const imprimir = () => run(async () => {
    const ls = comprovante.split("\n");
    await imprimirCupom(ls[0] || "Comprovante", [...ls.slice(1), ...(nfce?.numero ? [`NFC-e nº ${nfce.numero}`] : [])], "Obrigado pela preferência!");
    return "Cupom enviado para a impressora.";
  });
  if (cancelada || venda.cancelada) return <View style={{ gap: 4 }}><Text style={[s.p, { color: colors.error, fontWeight: "800" }]} testID="venda-cancelada">Venda cancelada{venda.motivo_cancel ? `: ${venda.motivo_cancel}` : ""}</Text>{msg ? <Text style={s.ok} testID="venda-msg">{msg.t}</Text> : null}</View>;
  return (
    <View style={{ gap: spacing.xs }} testID={`venda-acoes-${venda.venda_id}`}>
      <View style={s.row}>
        <Pressable testID="venda-imprimir" disabled={busy} onPress={imprimir} style={s.chip}><Text style={s.chipT}>Imprimir cupom</Text></Pressable>
        <Pressable testID="venda-largura" onPress={async () => { const n: Largura = (larg || (await lerLargura())) === "58" ? "80" : "58"; await salvarLargura(n); setLarg(n); }} style={s.chip}>
          <Text style={s.chipT}>Papel {larg || "58/80"} mm</Text>
        </Pressable>
        {nfce?.id ? (
          <Text style={[s.p, { color: colors.success, fontWeight: "800" }]} testID="venda-nfce-ok">NFC-e nº {nfce.numero || ""} emitida</Text>
        ) : <Pressable testID="venda-nfce" onPress={() => setModo(modo === "nfce" ? "" : "nfce")} style={s.chip}><Text style={s.chipT}>Emitir NFC-e</Text></Pressable>}
        <Pressable testID="venda-zap" onPress={() => setModo(modo === "zap" ? "" : "zap")} style={s.chip}><Text style={s.chipT}>WhatsApp do cliente</Text></Pressable>
        <Pressable testID="venda-cancelar" onPress={() => setModo(modo === "cancelar" ? "" : "cancelar")} style={s.chip}><Text style={[s.chipT, { color: colors.error }]}>{comNota ? "Cancelar NFC-e e venda" : "Desfazer venda"}</Text></Pressable>
      </View>
      {modo ? (
        <View style={{ gap: spacing.xs }}>
          <TextInput testID={`venda-campo-${modo}`} style={s.in} value={campo} onChangeText={setCampo} placeholderTextColor={colors.muted} keyboardType={modo === "cancelar" ? "default" : "phone-pad"}
            placeholder={modo === "nfce" ? "CPF ou CNPJ na nota (opcional)" : modo === "zap" ? "WhatsApp do cliente com DDD" : (comNota ? "Motivo (mínimo 15 letras, vai para a SEFAZ)" : "Motivo do cancelamento")} />
          {modo === "cancelar" ? <Text style={s.p}>{comNota ? "Cancela a NFC-e na SEFAZ (até 30 minutos depois da emissão) e já desfaz a venda: " : ""}Devolve os produtos ao estoque, tira do caixa e do Financeiro e volta a OS para cobrar.</Text> : null}
          <Pressable testID={`venda-confirmar-${modo}`} disabled={busy || (modo !== "nfce" && campo.trim().length < minimo)} style={[s.btnOn, (busy || (modo !== "nfce" && campo.trim().length < minimo)) && { opacity: 0.5 }]}
            onPress={() => run(async () => {
              if (modo === "nfce") { const r = await api<any>(`/office/pdv/vendas/${venda.venda_id}/nfce`, { method: "POST", body: JSON.stringify({ cpf: campo }) }); setNfce(r.nfce); return `NFC-e enviada (${r.nfce.status || "processando"}).`; }
              if (modo === "zap") { await api(`/office/pdv/vendas/${venda.venda_id}/whatsapp`, { method: "POST", body: JSON.stringify({ telefone: campo }) }); return "Comprovante enviado ao cliente pelo WhatsApp."; }
              const r = await api<any>(`/office/pdv/vendas/${venda.venda_id}/${comNota ? "nfce/cancelar" : "cancelar"}`, { method: "POST", body: JSON.stringify({ motivo: campo }) });
              setCancelada(true);
              if (r.nfce_cancelada) return r.caixa_ajustado ? "NFC-e cancelada na SEFAZ e venda desfeita: estoque, caixa e Financeiro ajustados." : "NFC-e cancelada na SEFAZ e venda desfeita (o caixa daquele turno já estava fechado).";
              return r.caixa_ajustado ? "Venda desfeita: estoque, caixa e Financeiro ajustados." : "Venda desfeita: estoque e Financeiro ajustados (o caixa daquele turno já estava fechado).";
            })}>
            <Text style={s.btnOnT}>{modo === "nfce" ? "Emitir NFC-e" : modo === "zap" ? "Enviar" : "Confirmar cancelamento"}</Text>
          </Pressable>
        </View>
      ) : null}
      {nfce?.id ? <Text style={s.p}>DANFE para o cliente vai junto no WhatsApp.</Text> : null}
      {msg ? <Text style={msg.ok ? s.ok : s.err} testID="venda-msg">{msg.t}</Text> : null}
      {msg && !msg.ok && /PD-18|NCM/.test(msg.t) ? <Pressable onPress={() => Linking.openURL("https://www.gov.br/receitafederal/pt-br/assuntos/aduana-e-comercio-exterior/classificacao-fiscal-de-mercadorias")}><Text style={[s.p, { textDecorationLine: "underline" }]}>Como achar o NCM do produto</Text></Pressable> : null}
    </View>
  );
}

const s = StyleSheet.create({
  row: { flexDirection: "row", gap: spacing.xs, flexWrap: "wrap", alignItems: "center" },
  chip: { minHeight: 44, paddingHorizontal: spacing.sm, borderRadius: radius.pill, borderWidth: 1, borderColor: colors.brandPrimary, justifyContent: "center" },
  chipT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.brandPrimary },
  in: { minHeight: 48, borderWidth: 1, borderColor: colors.divider, borderRadius: radius.sm, paddingHorizontal: spacing.sm, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surface },
  btnOn: { minHeight: 48, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnOnT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onBrandPrimary },
  p: { fontSize: fontSize.sm, color: colors.muted },
  ok: { fontSize: fontSize.sm, color: colors.success, fontWeight: "700" },
  err: { fontSize: fontSize.sm, color: colors.error, fontWeight: "700" },
});
