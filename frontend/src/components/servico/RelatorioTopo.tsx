import { useState } from "react";
import { Platform, Pressable, StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { LogoMark } from "@/src/components/LogoMark";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { useAuth } from "@/src/utils/auth";

// Relatório no padrão de documento técnico: faixa escura com marca e selo, ficha de identificação e resumo em grade com ícones.
const hoje = () => new Date().toLocaleDateString("pt-BR");
const mascara = (cpf?: string) => { const d = (cpf || "").replace(/\D/g, ""); return d.length === 11 ? `***.${d.slice(3, 6)}.${d.slice(6, 9)}-**` : ""; };

// Visual do dossiê com a paleta do app (a mesma do PDF)
const D = { marinho: colors.reportHeader, ouro: colors.reportAccent, ouroE: colors.reportDate, claro: colors.onReportHeader, filetes: [colors.success, colors.reportAccent, colors.reportValue, colors.error], tempo: [colors.success, colors.reportDate, colors.reportHeader, colors.reportValue, colors.error] };
const SERIF = Platform.select({ ios: "Georgia", android: "serif", default: "Georgia, 'Times New Roman', serif" });

export function RelatorioTopo({ titulo, subtitulo, rid, cliente, emitido, resumo, pendencias, linhaTempo, testID }: {
  titulo: string; subtitulo?: string; rid?: string; cliente?: string; emitido?: string; resumo: { rotulo: string; valor: string; nota?: string }[]; pendencias: number;
  linhaTempo?: { periodo: string; titulo?: string; nota?: string }[]; testID: string;
}) {
  const { user } = useAuth() as any;
  const nome = cliente || user?.name;  // o mesmo nome do PDF: o cliente informado no formulário, senão quem está logado
  const cpf = !cliente ? mascara(user?.cpf) : "";
  const data = emitido ? new Date(emitido).toLocaleDateString("pt-BR", { timeZone: "America/Sao_Paulo" }) : hoje();
  const ficha = [["Titular / segurado", nome || "—"], ["Identificação civil", cpf ? `CPF ${cpf}` : "—"], ["Situação", pendencias ? `${pendencias} ${pendencias === 1 ? "ponto de atenção" : "pontos de atenção"}` : "Concluído"]];
  return (
    <View style={{ gap: spacing.md }} testID={`${testID}-topo`}>
      <View style={s.dossie}>
        <View style={s.marca}>
          <LogoMark size={28} />
          <Text style={s.marcaT}>APOSENTEI! • LEGAL DESIGN & INTELIGÊNCIA PREVIDENCIÁRIA</Text>
        </View>
        <Text style={s.ref}>DOSSIÊ VISUAL{rid ? ` • REF. #${rid.slice(-8).toUpperCase()}` : ""} • {data}</Text>
        <Text style={s.h1} accessibilityRole="header">{titulo}</Text>
        {subtitulo ? <Text style={s.sub}>{subtitulo}</Text> : null}
        <View style={s.div} />
        <View style={s.ficha} testID={`${testID}-ficha`}>
          {ficha.map(([r, v], i) => (
            <View key={r} style={s.fcol}>
              <Text style={s.fl}>{r.toUpperCase()}</Text>
              <Text style={[s.fv, i === 2 && { color: pendencias ? D.ouro : colors.reportOk, fontWeight: "800" }]}>{v}</Text>
            </View>
          ))}
        </View>
      </View>
      {resumo.length ? (
        <View style={{ gap: spacing.sm }}>
          <View style={s.secCab}><Text style={s.secT}>Painel executivo</Text><Text style={s.secR}>VISÃO PANORÂMICA</Text></View>
          <View style={s.grade} testID={`${testID}-resumo`}>
            {resumo.map((x, i) => (
              <View key={x.rotulo} style={[s.kpi, { borderTopColor: D.filetes[i % 4] }]}>
                <Text style={s.kl}>{x.rotulo.toUpperCase()}</Text>
                <Text style={s.kv} selectable>{x.valor}</Text>
                {x.nota ? <Text style={s.kn}>{x.nota}</Text> : null}
              </View>
            ))}
          </View>
          {linhaTempo?.length ? (
            <View style={{ gap: 6 }} testID={`${testID}-linha-tempo`}>
              <Text style={s.ltH}>LINHA DO TEMPO DOS VÍNCULOS</Text>
              <View style={s.grade}>
                {linhaTempo.map((x, i) => (
                  <View key={i} style={s.ltCol}>
                    <View style={[s.ltB, { backgroundColor: D.tempo[i % 5] }]}><Text style={s.ltT}>{x.periodo}</Text>{x.titulo ? <Text style={s.ltD}>{x.titulo}</Text> : null}</View>
                    {x.nota ? <Text style={s.ltN}>{x.nota}</Text> : null}
                  </View>
                ))}
              </View>
            </View>
          ) : null}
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
  dossie: { backgroundColor: D.marinho, borderRadius: radius.md, padding: spacing.md, gap: 6 },
  marca: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  marcaT: { flex: 1, fontSize: 12, fontWeight: "800", color: D.ouro, letterSpacing: 1.2, lineHeight: 17 },
  ref: { fontSize: 12, color: D.claro, letterSpacing: 0.8 },
  h1: { fontSize: 26, lineHeight: 32, color: colors.onReportHeader, fontFamily: SERIF, marginTop: 4 },
  sub: { fontSize: 15, lineHeight: 21, color: D.claro },
  div: { height: 1, backgroundColor: colors.onReportHeader, opacity: 0.3, marginVertical: 6 },
  ficha: { flexDirection: "row", flexWrap: "wrap", gap: spacing.md },
  fcol: { flexGrow: 1, flexBasis: 140, gap: 2 },
  fl: { fontSize: 11, fontWeight: "800", color: D.ouro, letterSpacing: 1.2 },
  fv: { fontSize: 15, lineHeight: 21, color: colors.onReportHeader },
  secCab: { flexDirection: "row", alignItems: "flex-end", justifyContent: "space-between", gap: spacing.sm, borderBottomWidth: 1.5, borderBottomColor: colors.onSurface, paddingBottom: 4, flexWrap: "wrap" },
  secT: { fontSize: 20, color: colors.onSurface, fontFamily: SERIF },
  secR: { fontSize: 11, fontWeight: "800", color: D.ouroE, letterSpacing: 1.2 },
  grade: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  kpi: { flexGrow: 1, flexBasis: 150, minWidth: 0, backgroundColor: D.marinho, borderTopWidth: 4, borderRadius: radius.sm, padding: spacing.sm, gap: 2 },
  kl: { fontSize: 11, fontWeight: "800", color: D.ouro, letterSpacing: 0.8 },
  kv: { fontSize: 18, lineHeight: 23, fontWeight: "800", color: colors.onReportHeader },
  kn: { fontSize: 12, lineHeight: 16, color: D.claro },
  ltH: { fontSize: 12, fontWeight: "800", color: colors.onSurface, letterSpacing: 0.6 },
  ltCol: { flexGrow: 1, flexBasis: 120, gap: 3 },
  ltB: { borderRadius: 4, paddingVertical: 6, paddingHorizontal: 6, alignItems: "center" },
  ltT: { fontSize: 13, fontWeight: "800", color: colors.onReportHeader, textAlign: "center" },
  ltD: { fontSize: 12, color: colors.onReportHeader, textAlign: "center" },
  ltN: { fontSize: 12, color: colors.muted, textAlign: "center" },
  secao: { borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface, overflow: "hidden" },
  secaoH: { backgroundColor: colors.surfaceTertiary, paddingHorizontal: spacing.md, paddingVertical: spacing.sm, borderBottomWidth: 1, borderBottomColor: colors.border },
  secaoT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  par: { fontSize: 16, fontWeight: "800", color: colors.onSurface },
  val: { fontSize: fontSize.base, lineHeight: 26, color: colors.onSurface },
});
