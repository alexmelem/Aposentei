import { useState } from "react";
import { Linking, Pressable, Text, TextInput, View } from "react-native";
import { colors, spacing } from "@/src/theme";
import { api, API_URL, getToken } from "@/src/utils/api";
import { s } from "@/app/folha/index";
import { Afastamentos } from "./Afastamentos";

const brl = (v: number) => `R$ ${Number(v || 0).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
const iso = (v: string) => (/^\d{2}\/\d{2}\/\d{4}$/.test(v) ? v.split("/").reverse().join("-") : v);
const MOTIVOS: [string, string][] = [["sem_justa_causa", "Sem justa causa"], ["pedido", "Pedido de demissão"], ["acordo", "Acordo"], ["justa_causa", "Justa causa"]];

/** Férias, 13º e rescisão de um funcionário: prévia dos valores e o documento em PDF. */
export function FuncDocs({ eid, f, onChange }: { eid: string; f: any; onChange: () => void }) {
  const [tipo, setTipo] = useState<"ferias" | "decimo" | "rescisao" | "informe" | "afast" | null>(null);
  const [p, setP] = useState<any>({ inicio: "", dias: "30", abono: false, ano: String(new Date().getFullYear()), parcela: "1", data: "", motivo: "sem_justa_causa", aviso: true, saldo: "", vencidas: false });
  const [prev, setPrev] = useState<any>(null);
  const [err, setErr] = useState<string | null>(null);
  const qs = () => {
    if (tipo === "ferias") return `ferias?inicio=${iso(p.inicio)}&dias=${p.dias}&abono=${p.abono}`;
    if (tipo === "decimo") return `decimo?ano=${p.ano}&parcela=${p.parcela}`;
    if (tipo === "informe") return `informe?ano=${p.ano}`;
    return `rescisao?data=${iso(p.data)}&motivo=${p.motivo}&aviso_indenizado=${p.aviso}&saldo_fgts=${Number(String(p.saldo || 0).replace(/\./g, "").replace(",", ".")) || 0}&ferias_vencidas=${p.vencidas}&adiantamento_13=${Number(String(p.adiant || 0).replace(/\./g, "").replace(",", ".")) || 0}`;
  };
  const base = `/folha/empresas/${eid}/funcionarios/${f.func_id}/`;
  const ERR: Record<string, string> = { abono_so_com_30_dias: "O abono (vender 10 dias) só vale para férias de 30 dias.", data_antes_admissao: "A data de saída é anterior à admissão." };
  const calcular = async () => {
    setErr(null); setPrev(null);
    try { setPrev(await api<any>(base + qs())); } catch (e: any) { setErr(ERR[String(e?.message || "")] || "Confira as datas (dd/mm/aaaa) e tente de novo."); }
  };
  const pdf = async () => { await Linking.openURL(`${API_URL}/api${base}${qs()}&pdf=true&token=${encodeURIComponent((await getToken()) || "")}`); if (tipo === "rescisao") setTimeout(onChange, 1500); };
  // funções de render (não componentes): o campo não perde o foco a cada tecla
  const Chip = ({ on, t, onPress, id }: any) => (
    <Pressable key={id} testID={id} onPress={onPress} style={[s.chip, on && s.chipOn]} accessibilityRole="radio" accessibilityState={{ checked: !!on }}><Text style={[s.chipT, on && { color: colors.onBrandPrimary }]}>{t}</Text></Pressable>
  );
  const Campo = ({ k, t }: { k: string; t: string }) => (
    <View key={k} style={{ minWidth: 150, flexGrow: 1 }}><Text style={s.small}>{t}</Text><TextInput testID={`fdoc-${k}`} value={p[k]} onChangeText={(v) => setP((x: any) => ({ ...x, [k]: v }))} style={s.input} /></View>
  );
  return (
    <View style={{ gap: spacing.sm }} testID={`fdoc-${f.func_id}`}>
      <View style={s.row}>
        {[["ferias", "Férias"], ["decimo", "13º salário"], ["rescisao", "Rescisão"], ["informe", "Informe de rendimentos"], ["afast", `Afastamento INSS${f.afastamentos?.length ? ` (${f.afastamentos.length})` : ""}`]].map(([k, t]) => Chip({ id: `fdoc-tipo-${k}`, on: tipo === k, t, onPress: () => { setTipo(k as any); setPrev(null); } }))}
      </View>
      {tipo === "ferias" ? (<>
        <View style={s.row}>{Campo({ k: "inicio", t: "Início (dd/mm/aaaa)" })}{Campo({ k: "dias", t: "Dias" })}</View>
        {Chip({ id: "fdoc-abono", on: p.abono, t: "Vender 10 dias (abono)", onPress: () => setP({ ...p, abono: !p.abono }) })}
      </>) : tipo === "decimo" ? (
        <View style={s.row}>{Campo({ k: "ano", t: "Ano" })}{["1", "2"].map((x) => Chip({ id: `fdoc-parcela-${x}`, on: p.parcela === x, t: `${x}ª parcela`, onPress: () => setP({ ...p, parcela: x }) }))}</View>
      ) : tipo === "informe" ? (
        <View style={s.row}>{Campo({ k: "ano", t: "Ano-calendário" })}</View>
      ) : tipo === "afast" ? (
        <Afastamentos eid={eid} f={f} onChange={onChange} />
      ) : tipo === "rescisao" ? (<>
        <View style={s.row}>{Campo({ k: "data", t: "Último dia (dd/mm/aaaa)" })}{Campo({ k: "saldo", t: "Saldo do FGTS (R$)" })}{Campo({ k: "adiant", t: "1ª parcela do 13º já paga (R$)" })}</View>
        <View style={s.row}>{MOTIVOS.map(([k, t]) => Chip({ id: `fdoc-motivo-${k}`, on: p.motivo === k, t, onPress: () => setP({ ...p, motivo: k }) }))}</View>
        <View style={s.row}>
          {Chip({ id: "fdoc-aviso", on: p.aviso, t: "Aviso prévio indenizado", onPress: () => setP({ ...p, aviso: !p.aviso }) })}
          {Chip({ id: "fdoc-vencidas", on: p.vencidas, t: "Tem férias vencidas", onPress: () => setP({ ...p, vencidas: !p.vencidas }) })}
        </View>
      </>) : null}
      {tipo && tipo !== "afast" ? (
        <View style={s.row}>
          <Pressable testID="fdoc-calcular" onPress={calcular} style={s.ghost}><Text style={s.ghostT}>Ver valores</Text></Pressable>
          <Pressable testID="fdoc-pdf" onPress={pdf} style={s.cta}><Text style={s.ctaT}>{tipo === "rescisao" ? "Emitir termo (registra a saída)" : tipo === "informe" ? "Emitir informe em PDF" : "Emitir recibo em PDF"}</Text></Pressable>
        </View>
      ) : null}
      {err ? <Text style={[s.small, { color: colors.error }]}>{err}</Text> : null}
      {prev && tipo === "informe" ? (
        <View style={s.card} testID="fdoc-previa">
          <Text style={s.small}>Rendimentos tributáveis: {brl(prev.tributaveis)} · INSS: {brl(prev.previdencia)} · IRRF: {brl(prev.irrf)}</Text>
          <Text style={s.small}>Isentos: {brl(prev.isentos)} · 13º líquido: {brl(prev.decimo_liquido)} · IRRF do 13º: {brl(prev.decimo_irrf)}</Text>
          {prev.meses_sem_folha?.length ? <Text style={[s.small, { color: colors.warning }]}>Meses sem folha fechada: {prev.meses_sem_folha.join(", ")}</Text> : null}
        </View>
      ) : prev ? (
        <View style={s.card} testID="fdoc-previa">
          {prev.proventos.map(([k, v]: any) => <Text key={k} style={s.small}>+ {k}: {brl(v)}</Text>)}
          {prev.descontos.map(([k, v]: any) => <Text key={k} style={s.small}>− {k}: {brl(v)}</Text>)}
          <Text style={s.t}>Líquido: {brl(prev.liquido)}</Text>
          {prev.multa_fgts != null ? <Text style={s.small}>Multa do FGTS: {brl(prev.multa_fgts)} · pagar até {prev.prazo_pagamento.split("-").reverse().join("/")} · saque: {prev.saque_fgts}</Text> : null}
          {prev.pagar_ate ? <Text style={s.small}>Aviso até {prev.aviso_ate.split("-").reverse().join("/")} · pagar até {prev.pagar_ate.split("-").reverse().join("/")}</Text> : null}
          {prev.prazo ? <Text style={s.small}>Pagar até {prev.prazo.split("-").reverse().join("/")}</Text> : null}
        </View>
      ) : null}
    </View>
  );
}
