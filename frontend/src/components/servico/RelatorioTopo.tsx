import { useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { LogoMark } from "@/src/components/LogoMark";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { useAuth } from "@/src/utils/auth";

// Relatório no padrão de documento técnico: faixa escura com marca e selo, ficha de identificação e resumo em grade com ícones.
const ICONES: [RegExp, string][] = [
  [/valor|r\$|benef|restitu|economia|custo|imposto|total/i, "cash-multiple"], [/data|quando|aposenta|prazo|cumpre/i, "calendar-check"],
  [/tempo|anos|meses|carência/i, "clock-outline"], [/%|percent|al[ií]quota|fator/i, "percent"], [/regime|regra|enquadr/i, "scale-balance"],
];
const icone = (r: string) => (ICONES.find(([rx]) => rx.test(r)) || [null, "chart-box-outline"])[1];
const hoje = () => new Date().toLocaleDateString("pt-BR");
const mascara = (cpf?: string) => { const d = (cpf || "").replace(/\D/g, ""); return d.length === 11 ? `***.${d.slice(3, 6)}.${d.slice(6, 9)}-**` : ""; };

export function RelatorioTopo({ titulo, rid, cliente, emitido, resumo, pendencias, testID }: { titulo: string; rid?: string; cliente?: string; emitido?: string; resumo: { rotulo: string; valor: string }[]; pendencias: number; testID: string }) {
  const { user } = useAuth() as any;
  const nome = cliente || user?.name;  // o mesmo nome do PDF: o cliente informado no formulário, senão quem está logado
  const cpf = !cliente ? mascara(user?.cpf) : "";
  const data = emitido ? new Date(emitido).toLocaleDateString("pt-BR", { timeZone: "America/Sao_Paulo" }) : hoje();
  const meta = [cpf ? `CPF: ${cpf}` : "", `Data da análise: ${data}`, rid ? `Documento #${rid.slice(-8).toUpperCase()}` : ""].filter(Boolean).join("  •  ");
  return (
    <View style={{ gap: spacing.md }} testID={`${testID}-topo`}>
      <View style={s.faixa}>
        <View style={s.marca}>
          <LogoMark size={36} />
          <Text style={s.marcaT}>Aposent<Text style={{ color: colors.reportAccent }}>ei!</Text></Text>
        </View>
        <Text style={s.faixaT}>RELATÓRIO PARA O CLIENTE</Text>
      </View>
      <Text style={s.h1} accessibilityRole="header">{titulo}</Text>
      <View style={s.ficha} testID={`${testID}-ficha`}>
        <View style={{ flex: 1, minWidth: 200, gap: 4 }}>
          <Text style={s.cli}><Text style={s.cliR}>CLIENTE: </Text>{nome || "—"}</Text>
          <Text style={s.meta}>{meta}</Text>
        </View>
        <View style={[s.status, { backgroundColor: pendencias ? colors.reportAccent : colors.reportOk }]}>
          <MaterialCommunityIcons name={pendencias ? "alert-outline" : "check"} size={16} color={pendencias ? colors.onReportAccent : colors.onReportOk} />
          <Text style={[s.statusT, { color: pendencias ? colors.onReportAccent : colors.onReportOk }]}>
            {pendencias ? `${pendencias} ${pendencias === 1 ? "ponto de atenção" : "pontos de atenção"}` : "Status: Concluído"}
          </Text>
        </View>
      </View>
      {resumo.length ? (
        <View style={s.grade} testID={`${testID}-resumo`}>
          {resumo.map((x, i) => (
            <View key={x.rotulo} style={[s.kpi, i < 2 ? s.kpiG : s.kpiP]}>
              <View style={s.ic}><MaterialCommunityIcons name={icone(`${x.rotulo} ${x.valor}`) as any} size={i < 2 ? 22 : 18} color={colors.reportValue} /></View>
              <View style={{ flex: 1, minWidth: 0 }}>
                <Text style={i < 2 ? s.kpiR : s.kpiRP}>{x.rotulo}</Text>
                <Text style={[i < 2 ? s.kpiV : s.kpiVP, i === 0 && { color: colors.reportValue }, i === 1 && { color: colors.reportDate }]}>{x.valor}</Text>
              </View>
            </View>
          ))}
        </View>
      ) : null}
    </View>
  );
}

/** Cartão de seção do relatório: cabeçalho em faixa clara e pares rótulo/valor. */
export function SecaoCard({ titulo, itens, testID }: { titulo: string; itens: { rotulo: string; valor: string }[]; testID?: string }) {
  const [aberto, setAberto] = useState(false);
  return (
    <View style={s.secao} testID={testID}>
      <Pressable onPress={() => setAberto(!aberto)} style={[s.secaoH, { flexDirection: "row", alignItems: "center", minHeight: 48 }]} accessibilityRole="button" accessibilityState={{ expanded: aberto }} testID={testID ? `${testID}-toggle` : undefined}>
        <Text style={[s.secaoT, { flex: 1 }]}>{titulo}</Text>
        <MaterialCommunityIcons name={aberto ? "chevron-up" : "chevron-down"} size={24} color={colors.muted} />
      </Pressable>
      {aberto ? <View style={{ padding: spacing.md, gap: spacing.sm }}>
        {itens.map((x, j) => (
          <View key={j} style={{ gap: 2 }}>
            <Text style={s.par}>{x.rotulo}</Text>
            <Text selectable style={s.val}>{x.valor}</Text>
          </View>
        ))}
      </View> : null}
    </View>
  );
}

const s = StyleSheet.create({
  faixa: { backgroundColor: colors.reportHeader, borderRadius: radius.md, paddingHorizontal: spacing.md, paddingVertical: spacing.md, gap: spacing.sm, flexDirection: "row", flexWrap: "wrap", alignItems: "center", justifyContent: "space-between" },
  marca: { flexDirection: "row", alignItems: "center", gap: spacing.sm, flexShrink: 1 },
  marcaT: { fontSize: 24, fontWeight: "800", color: colors.onReportHeader },
  faixaT: { fontSize: 13, fontWeight: "800", color: colors.onReportHeader, letterSpacing: 0.5 },
  h1: { fontSize: fontSize.xl, fontWeight: "800", color: colors.onSurface, lineHeight: 34 },
  ficha: { flexDirection: "row", flexWrap: "wrap", alignItems: "flex-start", gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  cli: { fontSize: 20, fontWeight: "800", color: colors.onSurface },
  cliR: { fontSize: 14, fontWeight: "800" },
  meta: { fontSize: 15, color: colors.muted, lineHeight: 22 },
  status: { flexDirection: "row", alignItems: "center", gap: 6, paddingHorizontal: spacing.sm, minHeight: 36, borderRadius: radius.sm },
  statusT: { fontSize: 15, fontWeight: "800" },
  grade: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  kpi: { flexGrow: 1, minWidth: 0, flexDirection: "row", gap: spacing.sm, alignItems: "center", padding: spacing.md, borderRadius: radius.md, borderWidth: 1, backgroundColor: colors.surface },
  kpiG: { flexBasis: 280, borderColor: colors.border },
  kpiP: { flexBasis: 180, borderColor: colors.reportValue, padding: spacing.sm },
  ic: { width: 40, height: 40, borderRadius: radius.sm, backgroundColor: colors.reportBg, alignItems: "center", justifyContent: "center" },
  kpiR: { fontSize: 16, fontWeight: "800", color: colors.onSurface },
  kpiV: { fontSize: 24, fontWeight: "800", color: colors.onSurface },
  kpiRP: { fontSize: 14, color: colors.muted },
  kpiVP: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  secao: { borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface, overflow: "hidden" },
  secaoH: { backgroundColor: colors.surfaceTertiary, paddingHorizontal: spacing.md, paddingVertical: spacing.sm, borderBottomWidth: 1, borderBottomColor: colors.border },
  secaoT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  par: { fontSize: 16, fontWeight: "800", color: colors.onSurface },
  val: { fontSize: fontSize.base, lineHeight: 26, color: colors.onSurface },
});
