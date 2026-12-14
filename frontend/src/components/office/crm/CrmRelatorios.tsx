import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Pressable, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, spacing } from "@/src/theme";
import { API_URL, api, getToken } from "@/src/utils/api";
import { baixarPdf } from "@/src/utils/baixarPdf";
import { msgErro } from "@/src/utils/erro";
import { Opcoes } from "./Folha";
import { cs } from "./estilo";
import { ST } from "./CrmObrigacoes";
import { CrmAutomacoes } from "./CrmAutomacoes";

const periodo = (n: number) => {  // n = 0 mês atual, 1 mês passado...
  const h = new Date(); const a = new Date(h.getFullYear(), h.getMonth() - n, 1); const b = n === 0 ? h : new Date(h.getFullYear(), h.getMonth() - n + 1, 0);
  const iso = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  return { de: iso(a), ate: iso(b) };
};
const PER: [string, string][] = [["1", "Mês passado"], ["0", "Mês atual"], ["2", "Há 2 meses"], ["tri", "Últimos 3 meses"]];

/** Relatório de acompanhamento: atos realizados e pendências do cliente, na versão do cliente (para enviar) e na do escritório. */
export function CrmRelatorios({ clientId }: { clientId?: string }) {
  const [base, setBase] = useState<any>(null);
  const [cli, setCli] = useState<string | null>(clientId || null);
  const [per, setPer] = useState("1");
  const [r, setR] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const p = per === "tri" ? { de: periodo(2).de, ate: periodo(0).ate } : periodo(Number(per));
  useEffect(() => { api<any>("/office/crm/relatorios/mensais").then(setBase).catch((e) => setErr(msgErro(e))); }, []);
  const load = useCallback(() => {
    if (!cli) return;
    setR(null); setMsg(null);
    api<any>(`/office/crm/relatorio?client_id=${cli}&de=${p.de}&ate=${p.ate}`).then((x) => { setR(x); setErr(null); }).catch((e) => setErr(msgErro(e)));
  }, [cli, p.de, p.ate]);
  useEffect(() => { load(); }, [load]);
  const pdf = async (versao: string) => baixarPdf(`${API_URL}/api/office/crm/relatorio/pdf?client_id=${cli}&de=${p.de}&ate=${p.ate}&versao=${versao}&token=${encodeURIComponent((await getToken()) || "")}`, versao === "cliente" ? "Relatório do cliente" : "Relatório interno");
  const enviar = async () => {
    setBusy(true); setErr(null);
    try { const x = await api<any>("/office/crm/relatorio/enviar", { method: "POST", body: JSON.stringify({ client_id: cli, de: p.de, ate: p.ate }) }); setMsg(`Enviado para ${x.para}.`); }
    catch (e) { setErr(msgErro(e)); } finally { setBusy(false); }
  };
  const whats = async () => {
    setBusy(true); setErr(null);
    try { const x = await api<any>("/office/crm/relatorio/whatsapp", { method: "POST", body: JSON.stringify({ client_id: cli, de: p.de, ate: p.ate }) }); setMsg(`PDF enviado pelo WhatsApp do escritório (final ${x.para}).`); }
    catch (e) { setErr(msgErro(e)); } finally { setBusy(false); }
  };
  if (!base) return err ? <Text style={cs.err}>{err}</Text> : <ActivityIndicator color={colors.brandPrimary} />;
  return (
    <View style={{ gap: spacing.md }} testID="crm-rel">
      {!clientId ? <CrmAutomacoes /> : null}
      {!clientId && base.fechamentos.length ? <Text style={cs.p} testID="crm-rel-fech">Fechamento automático: {base.fechamentos.slice(0, 3).map((f: any) => `${f.mes.slice(5)}/${f.mes.slice(0, 4)} (${f.clientes} clientes)`).join(" · ")}. Todo dia 1 o mês anterior fecha sozinho e você recebe o aviso.</Text> : null}
      {!clientId ? (base.clientes.length ? <Opcoes itens={base.clientes.map((c: any) => [c.client_id, c.name])} valor={cli || ""} onMudar={setCli} prefixo="crm-rel-cli" />
        : <Text style={cs.p}>Nenhum cliente na carteira com regime definido.</Text>) : null}
      <Opcoes itens={PER} valor={per} onMudar={setPer} prefixo="crm-rel-per" />
      {err && !r ? <Text style={cs.err}>{err}</Text> : null}
      {cli && !r && !err ? <ActivityIndicator color={colors.brandPrimary} /> : null}
      {r ? <>
        <View style={cs.card} testID="crm-rel-resumo">
          <Text style={cs.nome}>{r.cliente.nome}</Text>
          <Text style={cs.p}>{[r.cliente.regime, r.cliente.porte, r.cliente.documento].filter(Boolean).join(" · ")} · {r.periodo.de} a {r.periodo.ate}</Text>
          <View style={[cs.row, { flexWrap: "wrap" }]}>
            <View style={[cs.badge, { backgroundColor: ST.feito.bg }]}><Text style={[cs.badgeT, { color: ST.feito.fg }]}>{r.resumo.feitos} ato(s) realizado(s)</Text></View>
            <View style={[cs.badge, { backgroundColor: ST.pendente.bg }]}><Text style={[cs.badgeT, { color: ST.pendente.fg }]}>{r.resumo.pendentes} pendência(s)</Text></View>
            {r.resumo.atrasadas ? <View style={[cs.badge, { backgroundColor: ST.atrasada.bg }]}><Text style={[cs.badgeT, { color: ST.atrasada.fg }]}>{r.resumo.atrasadas} em atraso</Text></View> : null}
            <View style={cs.badge}><Text style={cs.badgeT}>Obrigações {r.resumo.obrigacoes_ok}/{r.resumo.obrigacoes}</Text></View>
          </View>
        </View>
        <View style={cs.card} testID="crm-rel-atos">
          <Text style={cs.label}>Atos realizados</Text>
          {r.atos.length ? r.atos.slice(-40).reverse().map((a: any, i: number) => <Text key={i} style={[cs.p, { marginBottom: 6 }]}><Text style={cs.b}>{a.data_br}</Text> · {a.tipo}: {a.titulo}</Text>) : <Text style={cs.p}>Nenhum no período.</Text>}
        </View>
        <View style={cs.card} testID="crm-rel-pend">
          <Text style={cs.label}>Pendências</Text>
          {r.pendencias.length ? r.pendencias.map((x: any, i: number) => <Text key={i} style={[cs.p, { marginBottom: 6 }]}>• {x.texto}{x.cliente ? " (depende do cliente)" : ""}</Text>) : <Text style={cs.p}>Nenhuma.</Text>}
        </View>
        <View style={cs.chips}>
          <Pressable testID="crm-rel-pdf-cliente" onPress={() => pdf("cliente")} style={[cs.chip, cs.chipOn, cs.row]} accessibilityRole="button"><MaterialCommunityIcons name="file-pdf-box" size={20} color={colors.onSurfaceInverse} /><Text style={[cs.chipT, cs.chipTOn]}>PDF para o cliente</Text></Pressable>
          <Pressable testID="crm-rel-pdf-escritorio" onPress={() => pdf("escritorio")} style={[cs.chip, cs.row]} accessibilityRole="button"><MaterialCommunityIcons name="file-lock-outline" size={20} color={colors.onSurface} /><Text style={cs.chipT}>PDF interno</Text></Pressable>
          <Pressable testID="crm-rel-enviar" disabled={busy || !r.cliente.tem_email} onPress={enviar} style={[cs.chip, cs.row, (busy || !r.cliente.tem_email) && { opacity: 0.5 }]} accessibilityRole="button"><MaterialCommunityIcons name="email-fast-outline" size={20} color={colors.onSurface} /><Text style={cs.chipT}>{r.cliente.tem_email ? "Enviar por e-mail" : "Sem e-mail na ficha"}</Text></Pressable>
          <Pressable testID="crm-rel-whatsapp" disabled={busy || !r.cliente.tem_whatsapp} onPress={whats} style={[cs.chip, cs.row, (busy || !r.cliente.tem_whatsapp) && { opacity: 0.5 }]} accessibilityRole="button"><MaterialCommunityIcons name="whatsapp" size={20} color="#25D366" /><Text style={cs.chipT}>{r.cliente.tem_whatsapp ? "Enviar pelo WhatsApp" : "Sem WhatsApp na ficha"}</Text></Pressable>
        </View>
        {msg ? <Text style={[cs.p, { color: colors.success }]} testID="crm-rel-msg">{msg}</Text> : null}
        {err ? <Text style={cs.err} testID="crm-rel-erro">{err}</Text> : null}
        <Text style={cs.p}>A versão do cliente mostra o que foi feito e o que depende dele; a interna inclui responsáveis e observações.</Text>
      </> : null}
    </View>
  );
}
