import { useCallback, useState } from "react";
import { ActivityIndicator, Linking, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useFocusEffect } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { API_URL, api, getToken } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";

const brl = (v: number) => (v || 0).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
const br = (i?: string) => (i ? `${i.slice(8, 10)}/${i.slice(5, 7)}/${i.slice(0, 4)}` : "—");
const MES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];
const comp = (c: string) => `${MES[Number(c.slice(5, 7)) - 1]}/${c.slice(0, 4)}`;

/** Portal do Funcionário: quem entrou com CPF e PIN vê os próprios contracheques, férias e informes de cada empresa onde está na folha. */
export default function PortalFuncionario() {
  const [d, setD] = useState<any>(null);
  useFocusEffect(useCallback(() => { api<any>("/portal-funcionario").then(setD).catch((e) => setD({ erro: msgErro(e) })); }, []));
  const abrir = async (path: string) => Linking.openURL(`${API_URL}/api${path}?token=${encodeURIComponent((await getToken()) || "")}`);
  return (
    <View style={s.root}>
      <ScreenHeader title="Portal do funcionário" />
      <ScrollView contentContainerStyle={s.scroll} testID="portal-funcionario">
        {d?.aguardando ? <Text style={[s.p, { color: colors.warning, fontWeight: "700" }]} testID="portal-aguardando">Encontramos seu CPF em {d.aguardando} empresa(s), mas os dados não conferem com o cadastro. A empresa foi avisada para corrigir ou liberar seu acesso.</Text> : null}
        {!d ? <ActivityIndicator color={colors.brandPrimary} /> : d.erro ? <Text style={s.err}>{d.erro}</Text> : !d.vinculos.length ? (d.aguardando ? null : 
          <View style={s.card} testID="portal-vazio">
            <MaterialCommunityIcons name="account-hard-hat-outline" size={32} color={colors.brandPrimary} />
            <Text style={s.h}>Nenhuma empresa encontrada</Text>
            <Text style={s.p}>Os documentos aparecem aqui quando a empresa onde você trabalha fecha a folha no Aposentei! com o seu CPF. Confira se o CPF da sua conta está certo em Conta &gt; Dados pessoais.</Text>
          </View>
        ) : d.vinculos.map((v: any) => (
          <View key={v.func_id} style={{ gap: spacing.md }} testID={`portal-vinculo-${v.func_id}`}>
            <View style={s.card}>
              <Text style={s.h}>{v.empresa}</Text>
              <Text style={s.p}>{v.cargo || "Funcionário"} · admissão {br(v.admissao)}{v.ativo ? "" : " · desligado"}</Text>
            </View>
            <View style={s.card}>
              <Text style={s.h}>Contracheques</Text>
              {!v.contracheques.length ? <Text style={s.p}>Nenhuma folha fechada ainda.</Text> : v.contracheques.map((c: any) => (
                <Pressable key={c.competencia} testID={`portal-cc-${c.competencia}`} onPress={() => abrir(`/portal-funcionario/${v.func_id}/contracheque/${c.competencia}`)} style={s.item} accessibilityRole="button">
                  <View style={{ flex: 1 }}><Text style={s.t}>{comp(c.competencia)}</Text><Text style={s.p}>Bruto {brl(c.bruto)} · líquido {brl(c.liquido)}{c.pago_pix ? " · pago por Pix" : ""}</Text></View>
                  <MaterialCommunityIcons name="file-pdf-box" size={24} color={colors.brandPrimary} />
                </Pressable>
              ))}
            </View>
            {v.ferias ? <View style={s.card} testID={`portal-ferias-${v.func_id}`}>
              <Text style={s.h}>Férias</Text>
              <Text style={s.p}>Período aquisitivo em aberto: {br(v.ferias.periodo_inicio)} a {br(v.ferias.periodo_fim)}</Text>
              <Text style={s.p}>A empresa deve conceder até {br(v.ferias.limite)}{v.ferias.dias_para_limite >= 0 ? ` (faltam ${v.ferias.dias_para_limite} dias)` : " (prazo vencido)"}.</Text>
              {v.ferias.emitidas.length ? <Text style={s.p}>Férias já marcadas a partir de: {v.ferias.emitidas.map(br).join(", ")}</Text> : null}
            </View> : null}
            <View style={s.card}>
              <Text style={s.h}>Informes de rendimentos</Text>
              {!v.informes.length ? <Text style={s.p}>Sem informe por enquanto.</Text> : v.informes.map((a: number) => (
                <Pressable key={a} testID={`portal-informe-${a}`} onPress={() => abrir(`/portal-funcionario/${v.func_id}/informe/${a}`)} style={s.item} accessibilityRole="button">
                  <Text style={[s.t, { flex: 1 }]}>Ano-calendário {a}</Text>
                  <MaterialCommunityIcons name="file-pdf-box" size={24} color={colors.brandPrimary} />
                </Pressable>
              ))}
            </View>
          </View>
        ))}
      </ScrollView>
    </View>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surfaceSecondary },
  scroll: { padding: spacing.md, gap: spacing.md, paddingBottom: spacing.xl },
  card: { gap: spacing.xs, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  item: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 52, borderTopWidth: 1, borderTopColor: colors.divider },
  h: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  err: { color: colors.error, fontWeight: "700" },
});
