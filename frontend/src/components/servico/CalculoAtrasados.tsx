import { useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { abrirRelatorio } from "@/src/utils/abrirRelatorio";
import { EnviarDoc } from "./EnviarDoc";

const brl = (v: number) => Number(v || 0).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
const mask = (t: string) => { const d = t.replace(/\D/g, "").slice(0, 8); return d.length > 4 ? `${d.slice(0, 2)}/${d.slice(2, 4)}/${d.slice(4)}` : d.length > 2 ? `${d.slice(0, 2)}/${d.slice(2)}` : d; };
const iso = (b: string) => (/^\d{2}\/\d{2}\/\d{4}$/.test(b) ? b.split("/").reverse().join("-") : "");

/** Atrasados para ação judicial: DER (quando pediu ou deveria ter pedido) até uma data futura, com reajuste, 13º, correção e prescrição. */
export function CalculoAtrasados({ casoId }: { casoId: string }) {
  const [f, setF] = useState({ der: "", ate: "", rmi: "", aju: "", cit: "", sen: "", hon: "10" });
  const [hiscre, setHiscre] = useState(0);
  const [r, setR] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [erro, setErro] = useState("");
  const [ver, setVer] = useState(false);
  const [pdf, setPdf] = useState(false);
  const num = (t: string) => (t ? Number(t.replace(/\./g, "").replace(",", ".")) : null);
  const corpo = () => ({ der: iso(f.der), ate: iso(f.ate), rmi: num(f.rmi), ajuizamento: iso(f.aju) || null, citacao: iso(f.cit) || null, sentenca: iso(f.sen) || null, honorarios_pct: num(f.hon) });
  const calcular = async () => {
    setBusy(true); setErro("");
    try {
      setR(await api<any>(`/casos/${encodeURIComponent(casoId)}/atrasados`, { method: "POST", body: JSON.stringify(corpo()) }));
    } catch (e) { setErro(msgErro(e)); setR(null); } finally { setBusy(false); }
  };
  const gerarPdf = async () => {
    setPdf(true); setErro(await abrirRelatorio(`/casos/${encodeURIComponent(casoId)}/atrasados/relatorio-link`, r?.pedido || corpo())); setPdf(false);
  };
  const campo = (k: keyof typeof f, ph: string, data = true) => (
    <TextInput style={s.in} placeholder={ph} placeholderTextColor={colors.muted} value={f[k]} keyboardType={data ? "number-pad" : "decimal-pad"} testID={`atr-${k}`}
      onChangeText={(t) => setF({ ...f, [k]: data ? mask(t) : t.replace(/[^\d.,]/g, "") })} />
  );
  return (
    <View style={{ gap: spacing.sm }} testID="atrasados">
      <Text style={s.p}>Para pedido negado: informe a DER (quando a pessoa pediu ou deveria ter pedido) e até quando calcular. O app soma as parcelas com reajuste anual, 13º e correção (INPC até 11/2021 e SELIC depois).</Text>
      <View style={s.grade}>
        <View style={s.col}><Text style={s.lab}>DER</Text>{campo("der", "DD/MM/AAAA")}</View>
        <View style={s.col}><Text style={s.lab}>Calcular até</Text>{campo("ate", "DD/MM/AAAA")}</View>
        <View style={s.col}><Text style={s.lab}>Valor inicial (RMI)</Text>{campo("rmi", "Vazio = calcula na DER", false)}</View>
        <View style={s.col}><Text style={s.lab}>Data da ação (opcional)</Text>{campo("aju", "Prescrição")}</View>
        <View style={s.col}><Text style={s.lab}>Data da citação (opcional)</Text>{campo("cit", "Juros")}</View>
        <View style={s.col}><Text style={s.lab}>Data da sentença (opcional)</Text>{campo("sen", "Honorários")}</View>
        <View style={s.col}><Text style={s.lab}>Honorários (%)</Text>{campo("hon", "Ex.: 10", false)}</View>
      </View>
      <View style={s.res} testID="atr-hiscre">
        <Text style={[s.lab, { color: colors.onSurface }]}>Benefícios já recebidos no período</Text>
        <Text style={s.p}>Envie o Histórico de Créditos (HISCRE) emitido pelo INSS: no Meu INSS, “Extrato de pagamento de benefício” &gt; “Histórico de créditos”, ou peça na agência. O app desconta mês a mês o que já foi pago (1 crédito de leitura por extrato novo).</Text>
        <EnviarDoc kind="extrato_pagamento" caso={casoId} testID="atr-hiscre-env" onSent={() => setHiscre((n) => n + 1)} />
        {hiscre ? <Text style={[s.p, { color: colors.success }]}>Extrato enviado. Toque em Calcular para descontar.</Text> : null}
      </View>
      <Pressable disabled={busy || !iso(f.der) || !iso(f.ate)} onPress={calcular} style={[s.bt, (busy || !iso(f.der) || !iso(f.ate)) && { opacity: 0.5 }]} testID="atr-calcular" accessibilityRole="button">
        {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btT}>Calcular atrasados</Text>}
      </Pressable>
      {erro ? <Text style={[s.p, { color: colors.error }]} testID="atr-erro">{erro}</Text> : null}
      {r ? (
        <View style={s.res} testID="atr-resultado">
          <View style={s.grade}>
            <View style={s.kpi}><Text style={s.lab}>Total da condenação</Text><Text style={[s.kv, { color: colors.success }]} testID="atr-total-geral">{brl(r.total_geral)}</Text></View>
            <View style={s.kpi}><Text style={s.lab}>Valor da causa</Text><Text style={s.kv} testID="atr-valor-causa">{brl(r.valor_causa)}</Text></View>
            <View style={s.kpi}><Text style={s.lab}>Corrigido · juros · honorários</Text><Text style={s.kv} testID="atr-total">{brl(r.total_corrigido)} · {brl(r.total_juros)} · {brl(r.honorarios)}</Text></View>
            <View style={s.kpi}><Text style={s.lab}>Já pago (HISCRE)</Text><Text style={s.kv} testID="atr-descontado">{brl(r.total_descontado)}</Text></View>
            <View style={s.kpi}><Text style={s.lab}>RMI · valor hoje</Text><Text style={s.kv}>{brl(r.rmi)} · {brl(r.valor_atual_mensal)}</Text></View>
          </View>
          {r.rmi_origem ? <Text style={s.p} testID="atr-rmi-origem">RMI calculada na DER pela regra {r.rmi_origem.regra}{r.rmi_origem.coeficiente && r.rmi_origem.media ? ` (${r.rmi_origem.coeficiente}% da média de ${brl(r.rmi_origem.media)})` : ""}, com o tempo e os salários até a DER.</Text> : null}
          {r.sem_salarios ? <Text style={[s.p, { color: colors.warning }]} testID="atr-sem-salarios">Sem salários antes da DER na Média: a RMI ficou no salário mínimo. Lance os salários do CNIS para um valor mais fiel.</Text> : null}
          {(r.evolucao || []).some((a: any) => a.piso) ? <Text style={s.p} testID="atr-piso">Em {(r.evolucao || []).filter((a: any) => a.piso).map((a: any) => a.ano).filter((v: number, i: number, l: number[]) => l.indexOf(v) === i).join(", ")} o valor ficou no salário mínimo (piso).</Text> : null}
          <Pressable onPress={gerarPdf} disabled={pdf} style={[s.bt, pdf && { opacity: 0.5 }]} testID="atr-pdf" accessibilityRole="button">
            {pdf ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btT}>Gerar PDF para a petição</Text>}
          </Pressable>
          {r.prescritas ? <Text style={[s.p, { color: colors.warning }]}>{r.prescritas} parcela(s) com mais de 5 anos antes da ação ficaram fora (prescrição).</Text> : null}
          <Text style={s.p}>{r.nota}</Text>
          <Pressable onPress={() => setVer(!ver)} style={s.lnk} testID="atr-ver" accessibilityRole="button"><Text style={s.lnkT}>{ver ? "Esconder as parcelas" : `Ver as ${r.parcelas.length} parcelas`}</Text></Pressable>
          {ver ? r.parcelas.map((x: any, i: number) => (
            <View key={i} style={s.lin}>
              <Text style={[s.p, { flex: 1, minWidth: 120 }, x.prescrito && { textDecorationLine: "line-through" }]}>{x.competencia} · {x.tipo}</Text>
              <Text style={s.p}>{brl(x.valor)}{x.descontado ? ` − ${brl(x.descontado)}` : ""} → {brl(x.corrigido)}{x.juros ? ` + juros ${brl(x.juros)}` : ""}</Text>
            </View>
          )) : null}
        </View>
      ) : null}
    </View>
  );
}

const s = StyleSheet.create({
  p: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  lab: { fontSize: 12, fontWeight: "700", color: colors.muted },
  grade: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  col: { flexGrow: 1, flexBasis: 150, gap: 4 },
  in: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.sm, color: colors.onSurface, backgroundColor: colors.surface, fontSize: fontSize.base },
  bt: { minHeight: 48, justifyContent: "center", alignItems: "center", borderRadius: radius.md, backgroundColor: colors.brandPrimary },
  btT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onBrandPrimary },
  res: { gap: spacing.sm, padding: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  kpi: { flexGrow: 1, flexBasis: 150, gap: 2, padding: spacing.sm, borderRadius: radius.sm, backgroundColor: colors.surfaceSecondary },
  kv: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  lnk: { minHeight: 44, justifyContent: "center" },
  lnkT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary },
  lin: { flexDirection: "row", flexWrap: "wrap", gap: spacing.xs, paddingVertical: 2, borderBottomWidth: 1, borderBottomColor: colors.divider },
});
