import { aoEspaco, noEspaco } from "@/src/utils/nomeEspaco";
import { Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { useAuth } from "@/src/utils/auth";
import { gravarGuia } from "@/src/utils/guia";

type Passo = { icone: string; t: string; d: string; acao: string; ir: any };
const PASSOS = (kind: string): Passo[] => [
  { icone: "account-plus-outline", t: kind === "empresa" ? "Cadastre o funcionário ou a filial" : "Cadastre o cliente", d: "Comece pela pessoa ou empresa atendida: nome e contato. No Início, “Escolher cliente” deixa ele ativo em todos os serviços, e tudo o que você preencher fica guardado no caso dele.", acao: "Abrir Clientes", ir: { pathname: "/escritorio", params: { aba: "Clientes" } } },
  { icone: "toolbox-outline", t: "Escolha o serviço", d: "Em Serviços, busque pela área. Os serviços do seu perfil aparecem primeiro. Escolha o cliente e o serviço.", acao: "Abrir Serviços", ir: { pathname: "/escritorio", params: { aba: "Serviços" } } },
  { icone: "file-upload-outline", t: "Siga a trilha e envie os documentos", d: "Cada etapa pede uma informação por vez. Toque na lâmpada para ver o que é cada documento e como emitir. O autopreenchimento lê os documentos por você.", acao: "Ver documentos do cliente", ir: { pathname: "/escritorio", params: { aba: "Clientes" } } },
  { icone: "file-check-outline", t: "Confira e gere o resultado", d: "Revise os dados lidos, conclua a conferência e gere o resultado, o relatório ou a peça (peças e pareceres exigem OAB).", acao: "Ver casos dos clientes", ir: { pathname: "/escritorio", params: { aba: "Clientes" } } },
  { icone: "timeline-clock-outline", t: "Acompanhe o cliente", d: "Em Acompanhamento fica a linha do tempo do cliente escolhido: documentos, serviços, relatórios, prazos e mensagens. Em Relatórios, os PDFs de cada caso.", acao: "Abrir Acompanhamento", ir: { pathname: "/escritorio", params: { aba: kind === "empresa" ? "Relatorios" : "Acompanhamento" } } },
  { icone: "calendar-month-outline", t: "Prazos, CRM e administração", d: "No Calendário ficam os prazos; no CRM, os atendimentos. Em Administrador, o fluxo de caixa e a gestão do seu escritório, a Equipe e as Publicações do diário.", acao: "Abrir Calendário", ir: { pathname: "/escritorio", params: { aba: "Agenda" } } },
  { icone: "cart-plus", t: "Créditos e serviços adicionais", d: "Quando precisar de mais usos ou de um serviço extra, compre em Adicionais.", acao: "Abrir Adicionais", ir: "/adicionais" },
];

/** "Estou começando": acesso guiado que mostra como iniciar as demandas, com atalho para cada passo. */
export default function Comecar() {
  const router = useRouter();
  const { user } = useAuth() as any;
  const pf = (user as any)?.perfil_inicial;
  const passos = PASSOS(String(user?.perfil_inicial || "escritorio"));
  return (
    <View style={s.root}>
      <ScreenHeader title="Estou começando" />
      <ScrollView contentContainerStyle={s.scroll} testID="comecar">
        <Pressable testID="comecar-guiado" onPress={async () => { await gravarGuia(1); router.push({ pathname: "/escritorio", params: { aba: "Clientes" } } as any); }} style={s.btn} accessibilityRole="button">
          <Text style={s.btnT}>Começar o passo a passo guiado</Text>
        </Pressable>
        <Text style={s.lead}>O guia leva você de uma etapa à outra: ao concluir uma, já abre a próxima. Abaixo está o caminho completo.</Text>
        {passos.map((p, i) => (
          <View key={p.t} style={s.card} testID={`comecar-passo-${i + 1}`}>
            <View style={s.row}>
              <View style={s.num}><Text style={s.numT}>{i + 1}</Text></View>
              <MaterialCommunityIcons name={p.icone as any} size={26} color={colors.brandPrimary} />
              <Text style={s.t}>{p.t}</Text>
            </View>
            <Text style={s.d}>{p.d}</Text>
            <Pressable testID={`comecar-ir-${i + 1}`} onPress={() => router.push(p.ir)} style={s.btnO} accessibilityRole="button"><Text style={s.btnOT}>{p.acao}</Text></Pressable>
          </View>
        ))}
        <Pressable testID="comecar-tour" onPress={() => router.push({ pathname: "/escritorio", params: { tour: "1" } } as any)} style={s.btnO} accessibilityRole="button"><Text style={s.btnOT}>Ver o tour {noEspaco(pf)}</Text></Pressable>
        <Pressable testID="comecar-escritorio" onPress={() => router.push("/escritorio" as any)} style={s.btn} accessibilityRole="button"><Text style={s.btnT}>Ir {aoEspaco(pf)}</Text></Pressable>
      </ScrollView>
    </View>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  scroll: { padding: spacing.lg, gap: spacing.md, width: "100%", maxWidth: "100%", alignSelf: "center", paddingBottom: spacing.xxl },
  lead: { fontSize: fontSize.base, color: colors.muted, lineHeight: 24 },
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary },
  row: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  num: { width: 32, height: 32, borderRadius: 16, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  numT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onBrandPrimary },
  t: { flex: 1, fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  d: { fontSize: fontSize.base, color: colors.muted, lineHeight: 24 },
  btn: { minHeight: 56, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onBrandPrimary },
  btnO: { minHeight: 48, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", alignSelf: "flex-start", paddingHorizontal: spacing.lg },
  btnOT: { fontSize: fontSize.base, fontWeight: "700", color: colors.brandPrimary },
});
