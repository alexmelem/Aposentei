import { StyleSheet, Text, View } from "react-native";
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
  const status = pendencias ? `${pendencias} ${pendencias === 1 ? "ponto pede" : "pontos pedem"} atenção` : "Pronto para seguir";
  return (
    <View style={{ gap: spacing.md }} testID={`${testID}-topo`}>
      <View style={s.faixa}>
        <View style={s.marca}>
          <LogoMark size={36} />
          <View style={{ flexShrink: 1 }}>
            <Text style={s.marcaT}>Aposentei!</Text>
            <Text style={s.marcaS}>Relatório para o cliente</Text>
          </View>
        </View>
        <View style={s.selo}><MaterialCommunityIcons name={pendencias ? "alert-circle-outline" : "check"} size={16} color={colors.onSurfaceInverse} /><Text style={s.seloT}>{pendencias ? `${pendencias} ${pendencias === 1 ? "ponto de atenção" : "pontos de atenção"}` : "Análise concluída"}</Text></View>
      </View>
      <Text style={s.h1} accessibilityRole="header">{titulo}</Text>
      <View style={s.ficha} testID={`${testID}-ficha`}>
        {nome ? <Linha icon="account-outline" r="Cliente" v={nome} /> : null}
        {!cliente && mascara(user?.cpf) ? <Linha icon="card-account-details-outline" r="CPF" v={mascara(user?.cpf)} /> : null}
        <Linha icon="calendar-outline" r="Emissão" v={emitido ? new Date(emitido).toLocaleDateString("pt-BR", { timeZone: "America/Sao_Paulo" }) : hoje()} />
        {rid ? <Linha icon="file-document-outline" r="Documento" v={`#${rid.slice(-8).toUpperCase()}`} /> : null}
        <Linha icon={pendencias ? "alert-circle-outline" : "check-circle-outline"} r="Situação" v={status} cor={pendencias ? colors.warning : colors.success} />
      </View>
      {resumo.length ? (
        <View style={s.resumo} testID={`${testID}-resumo`}>
          <Text style={s.resumoT}>RESUMO DO RESULTADO</Text>
          <View style={s.grade}>
            {resumo.map((x) => (
              <View key={x.rotulo} style={s.kpi}>
                <View style={s.ic}><MaterialCommunityIcons name={icone(`${x.rotulo} ${x.valor}`) as any} size={24} color={colors.onBrandTertiary} /></View>
                <View style={{ flex: 1, minWidth: 0 }}>
                  <Text style={s.kpiR}>{x.rotulo}</Text>
                  <Text style={s.kpiV} numberOfLines={3}>{x.valor}</Text>
                </View>
              </View>
            ))}
          </View>
        </View>
      ) : null}
    </View>
  );
}

function Linha({ icon, r, v, cor }: { icon: string; r: string; v: string; cor?: string }) {
  return (
    <View style={s.linha}>
      <MaterialCommunityIcons name={icon as any} size={20} color={cor || colors.onSurface} />
      <Text style={s.linhaT}>{r}: <Text style={{ fontWeight: "800", color: cor || colors.onSurface }}>{v}</Text></Text>
    </View>
  );
}

/** Cartão de seção do relatório: cabeçalho em faixa clara e pares rótulo/valor. */
export function SecaoCard({ titulo, itens, testID }: { titulo: string; itens: { rotulo: string; valor: string }[]; testID?: string }) {
  return (
    <View style={s.secao} testID={testID}>
      <View style={s.secaoH}><Text style={s.secaoT}>{titulo}</Text></View>
      <View style={{ padding: spacing.md, gap: spacing.sm }}>
        {itens.map((x, j) => (
          <View key={j} style={{ gap: 2 }}>
            <Text style={s.par}>{x.rotulo}</Text>
            <Text selectable style={s.val}>{x.valor}</Text>
          </View>
        ))}
      </View>
    </View>
  );
}

const s = StyleSheet.create({
  faixa: { backgroundColor: colors.surfaceInverse, borderRadius: radius.md, padding: spacing.md, gap: spacing.sm, flexDirection: "row", flexWrap: "wrap", alignItems: "center", justifyContent: "space-between" },
  marca: { flexDirection: "row", alignItems: "center", gap: spacing.sm, flexShrink: 1 },
  marcaT: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurfaceInverse },
  marcaS: { fontSize: 15, color: colors.onSurfaceInverse, opacity: 0.85 },
  selo: { flexDirection: "row", alignItems: "center", gap: 6, paddingHorizontal: spacing.sm, minHeight: 36, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.onSurfaceInverse },
  seloT: { fontSize: 15, fontWeight: "700", color: colors.onSurfaceInverse },
  h1: { fontSize: fontSize.xl, fontWeight: "800", color: colors.onSurface, lineHeight: 34 },
  ficha: { gap: spacing.xs, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  linha: { flexDirection: "row", alignItems: "center", gap: spacing.xs },
  linhaT: { flex: 1, fontSize: 16, color: colors.onSurface },
  resumo: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.lg, borderWidth: 2, borderColor: colors.brandPrimary, backgroundColor: colors.surface },
  resumoT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface, letterSpacing: 0.5 },
  grade: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  kpi: { flexGrow: 1, flexBasis: 260, minWidth: 0, flexDirection: "row", gap: spacing.sm, alignItems: "center", padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  ic: { width: 44, height: 44, borderRadius: radius.sm, backgroundColor: colors.brandTertiary, alignItems: "center", justifyContent: "center" },
  kpiR: { fontSize: 16, color: colors.onSurface },
  kpiV: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  secao: { borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface, overflow: "hidden" },
  secaoH: { backgroundColor: colors.surfaceTertiary, paddingHorizontal: spacing.md, paddingVertical: spacing.sm, borderBottomWidth: 1, borderBottomColor: colors.border },
  secaoT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  par: { fontSize: 16, fontWeight: "800", color: colors.onSurface },
  val: { fontSize: fontSize.base, lineHeight: 26, color: colors.onSurface },
});
