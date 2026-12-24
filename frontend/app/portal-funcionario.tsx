import AsyncStorage from "@react-native-async-storage/async-storage";
import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Linking, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useFocusEffect, useRouter } from "expo-router";
import { useAuth } from "@/src/utils/auth";
import { ServicosFuncionario } from "@/src/components/folha/ServicosFuncionario";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PontoFuncionario } from "@/src/components/folha/PontoFuncionario";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { API_URL, api, getToken } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";

const brl = (v: number) => (v || 0).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
const br = (i?: string) => (i ? `${i.slice(8, 10)}/${i.slice(5, 7)}/${i.slice(0, 4)}` : "—");
const MES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];
const comp = (c: string) => `${MES[Number(c.slice(5, 7)) - 1]}/${c.slice(0, 4)}`;
const ABAS: [string, string, string][] = [["ponto", "Ponto", "fingerprint"], ["contracheques", "Holerites", "cash-multiple"], ["ferias", "Férias", "beach"], ["docs", "Documentos", "file-document-outline"], ["servicos", "Serviços", "clipboard-check-outline"]];

/** Área do Funcionário: quem entrou com CPF e PIN bate o ponto e vê contracheques, férias, informes e PPP de cada empresa onde está na folha. */
export default function PortalFuncionario() {
  const router = useRouter();
  const { user } = useAuth() as any;
  const soFunc = user?.perfil_inicial === "funcionario";  // funcionário: esta é a página inicial, sem as abas dos outros perfis
  const [d, setD] = useState<any>(null);
  const [aba, setAba] = useState("ponto");
  const [vSel, setVSel] = useState<string | null>(null);
  const [escolhendo, setEscolhendo] = useState(false);  // mais de uma empresa: o funcionário escolhe qual acessar
  useEffect(() => { AsyncStorage.getItem("portal_empresa").then((x) => { if (x) setVSel(x); }).catch(() => {}); }, []);
  const escolher = (fid: string) => { setVSel(fid); setEscolhendo(false); setAba("ponto"); AsyncStorage.setItem("portal_empresa", fid).catch(() => {}); };
  useFocusEffect(useCallback(() => { api<any>("/portal-funcionario").then(setD).catch((e) => setD({ erro: msgErro(e) })); }, []));
  const abrir = async (path: string) => Linking.openURL(`${API_URL}/api${path}${path.includes("?") ? "&" : "?"}token=${encodeURIComponent((await getToken()) || "")}`);
  const vs = d?.vinculos || [];
  const v = vs.find((x: any) => x.func_id === vSel) || (vs.length === 1 ? vs[0] : null);
  const pedirEscolha = vs.length > 1 && (escolhendo || !v);
  return (
    <View style={s.root}>
      <ScreenHeader title="Área do Funcionário" noBack={soFunc} acao={soFunc ? { texto: "Conta", icone: "account-outline", testID: "portal-conta", onPress: () => router.push("/(tabs)/profile" as any) } : undefined} />
      <ScrollView contentContainerStyle={s.scroll} testID="portal-funcionario" keyboardShouldPersistTaps="handled">
        {d?.aguardando ? <Text style={[s.p, { color: colors.warning, fontWeight: "700" }]} testID="portal-aguardando">Encontramos seu CPF em {d.aguardando} empresa(s), mas os dados não conferem com o cadastro. A empresa foi avisada para corrigir ou liberar seu acesso.</Text> : null}
        {!d ? <ActivityIndicator color={colors.brandPrimary} /> : d.erro ? <Text style={s.err}>{d.erro}</Text> : !vs.length ? (d.aguardando ? null :
          <View style={s.card} testID="portal-vazio">
            <MaterialCommunityIcons name="account-hard-hat-outline" size={32} color={colors.brandPrimary} />
            <Text style={s.h}>Nenhuma empresa encontrada</Text>
            <Text style={s.p}>Seu ponto e seus documentos aparecem aqui quando a empresa onde você trabalha cadastra você no Aposentei! com o seu CPF. Confira se o CPF da sua conta está certo em Conta &gt; Dados pessoais.</Text>
          </View>
        ) : (<>
          {pedirEscolha ? (
            <View style={s.card} testID="portal-escolher-empresa">
              <Text style={s.h}>Em qual empresa você quer entrar?</Text>
              <Text style={s.p}>Encontramos o seu CPF em {vs.length} empresas. Escolha uma; você pode trocar depois.</Text>
              {vs.map((x: any) => (
                <Pressable key={x.func_id} testID={`portal-empresa-${x.func_id}`} onPress={() => escolher(x.func_id)} style={s.item} accessibilityRole="button">
                  <MaterialCommunityIcons name="office-building-outline" size={26} color={colors.brandPrimary} />
                  <View style={{ flex: 1 }}><Text style={s.t}>{x.empresa}</Text><Text style={s.p}>{x.cargo || "Funcionário"}{x.ativo ? "" : " · desligado"}</Text></View>
                  <MaterialCommunityIcons name="chevron-right" size={24} color={colors.muted} />
                </Pressable>
              ))}
            </View>
          ) : null}
          {!pedirEscolha && v ? (<>
          <View style={[s.card, s.cardEmp]} testID={`portal-vinculo-${v.func_id}`}>
            <View style={{ flex: 1 }}>
              <Text style={s.h}>{v.empresa}</Text>
              <Text style={s.p}>{v.cargo || "Funcionário"} · admissão {br(v.admissao)}{v.ativo ? "" : " · desligado"}</Text>
            </View>
            {vs.length > 1 ? <Pressable testID="portal-trocar-empresa" onPress={() => setEscolhendo(true)} style={s.trocar} accessibilityRole="button"><Text style={s.trocarT}>Trocar empresa</Text></Pressable> : null}
          </View>
          <View style={s.abas} accessibilityRole="tablist">
            {ABAS.filter(([k]) => k !== "ponto" || v.ativo).map(([k, t, ic]) => (
              <Pressable key={k} testID={`portal-aba-${k}`} onPress={() => setAba(k)} style={[s.aba, aba === k && s.abaOn]} accessibilityRole="tab" accessibilityState={{ selected: aba === k }}>
                <MaterialCommunityIcons name={ic as any} size={22} color={aba === k ? colors.onBrand : colors.brandPrimary} />
                <Text style={[s.abaT, aba === k && { color: colors.onBrand }]} numberOfLines={1}>{t}</Text>
              </Pressable>
            ))}
          </View>
          {aba === "ponto" && v.ativo ? <PontoFuncionario key={v.func_id} fid={v.func_id} abrir={abrir} /> : null}
          {aba === "contracheques" || (aba === "ponto" && !v.ativo) ? (
            <View style={s.card}>
              <Text style={s.h}>Contracheques</Text>
              {!v.contracheques.length ? <Text style={s.p}>Nenhuma folha fechada ainda.</Text> : v.contracheques.map((c: any) => (
                <Pressable key={c.competencia} testID={`portal-cc-${c.competencia}`} onPress={() => abrir(`/portal-funcionario/${v.func_id}/contracheque/${c.competencia}`)} style={s.item} accessibilityRole="button">
                  <View style={{ flex: 1 }}><Text style={s.t}>{comp(c.competencia)}</Text><Text style={s.p}>Bruto {brl(c.bruto)} · líquido {brl(c.liquido)}{c.pago_pix ? " · pago por Pix" : ""}</Text></View>
                  <MaterialCommunityIcons name="file-pdf-box" size={24} color={colors.brandPrimary} />
                </Pressable>
              ))}
            </View>
          ) : null}
          {aba === "ferias" ? (
            <View style={s.card} testID={`portal-ferias-${v.func_id}`}>
              <Text style={s.h}>Férias</Text>
              {v.ferias ? (<>
                <Text style={s.p}>Período aquisitivo em aberto: {br(v.ferias.periodo_inicio)} a {br(v.ferias.periodo_fim)}</Text>
                <Text style={s.p}>A empresa deve conceder até {br(v.ferias.limite)}{v.ferias.dias_para_limite >= 0 ? ` (faltam ${v.ferias.dias_para_limite} dias)` : " (prazo vencido)"}.</Text>
                {v.ferias.emitidas.length ? <Text style={s.p}>Férias já marcadas a partir de: {v.ferias.emitidas.map(br).join(", ")}</Text> : null}
              </>) : <Text style={s.p}>Sem informação de férias por enquanto.</Text>}
            </View>
          ) : null}
          {aba === "servicos" ? <ServicosFuncionario key={v.func_id} fid={v.func_id} /> : null}
          {aba === "docs" ? (
            <View style={s.card} testID="portal-docs">
              <Text style={s.h}>Documentos</Text>
              <Pressable testID="portal-ppp" onPress={() => (v.ppp ? abrir(`/portal-funcionario/${v.func_id}/ppp`) : null)} disabled={!v.ppp} style={s.item} accessibilityRole="button">
                <View style={{ flex: 1 }}><Text style={s.t}>PPP — Perfil Profissiográfico</Text><Text style={s.p}>{v.ppp ? "Seu histórico de exposição no trabalho, usado na aposentadoria especial." : "A empresa ainda não preencheu o seu PPP."}</Text></View>
                {v.ppp ? <MaterialCommunityIcons name="file-pdf-box" size={24} color={colors.brandPrimary} /> : null}
              </Pressable>
              {v.informes.map((a: number) => (
                <Pressable key={a} testID={`portal-informe-${a}`} onPress={() => abrir(`/portal-funcionario/${v.func_id}/informe/${a}`)} style={s.item} accessibilityRole="button">
                  <View style={{ flex: 1 }}><Text style={s.t}>Informe de rendimentos {a}</Text><Text style={s.p}>Para a declaração do Imposto de Renda.</Text></View>
                  <MaterialCommunityIcons name="file-pdf-box" size={24} color={colors.brandPrimary} />
                </Pressable>
              ))}
              {!v.informes.length ? <Text style={s.p}>Informe de rendimentos: aparece quando houver folha fechada no ano.</Text> : null}
            </View>
          ) : null}
          </>) : null}
        </>)}
      </ScrollView>
    </View>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surfaceSecondary },
  scroll: { padding: spacing.md, gap: spacing.md, paddingBottom: spacing.xl, maxWidth: "100%", width: "100%", alignSelf: "center" },
  card: { gap: spacing.xs, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  item: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 52, borderTopWidth: 1, borderTopColor: colors.divider },
  abas: { flexDirection: "row", gap: spacing.xs, flexWrap: "wrap" },
  aba: { flex: 1, minWidth: 72, minHeight: 60, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface, alignItems: "center", justifyContent: "center", gap: 2, paddingHorizontal: 4 },
  abaOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  abaT: { fontSize: 12, fontWeight: "800", color: colors.onSurface },
  cardEmp: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  trocar: { minHeight: 44, paddingHorizontal: spacing.sm, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.brandPrimary, justifyContent: "center" },
  trocarT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary },
  h: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  err: { color: colors.error, fontWeight: "700" },
});
