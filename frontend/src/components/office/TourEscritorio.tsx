import AsyncStorage from "@react-native-async-storage/async-storage";
import { useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";

type Passo = { aba?: string; t: string; d: string; icone: string; fiscal?: string; alvo?: string };
const PASSOS_ADV: Passo[] = [
  { aba: "Clientes", icone: "account-plus-outline", t: "1. Cadastre o cliente", d: "Aqui em Clientes você cadastra a pessoa ou empresa atendida e pode convidá-la para o app." },
  { aba: "Serviços", icone: "toolbox-outline", t: "2. Escolha o serviço", d: "Em Serviços, escolha o cliente e depois o serviço. Os do seu perfil aparecem primeiro." },
  { aba: "Clientes", icone: "file-upload-outline", t: "3. Siga a trilha e envie os documentos", d: "Em Clientes, abra o cliente: cada caso dele guarda a trilha e os documentos. Toque na lâmpada para ver como emitir cada documento." },
  { aba: "Clientes", icone: "file-check-outline", t: "4. Confira e gere o resultado", d: "Revise os dados lidos e gere o resultado, o relatório ou a peça (peças e pareceres exigem OAB)." },
  { aba: "Agenda", icone: "calendar-month-outline", t: "5. Acompanhe os prazos", d: "No Calendário ficam os prazos e compromissos; no CRM, o funil de atendimentos." },
  { aba: "__adicionais", icone: "cart-plus", t: "6. Créditos e adicionais", d: "Quando precisar de mais usos ou de um serviço extra, toque em Adicionais no menu." },
];
// Contabilidade: o tour usa um serviço contábil de verdade (gerar o DAS do Simples pelo Integra Contador)
const PASSOS_CONT: Passo[] = [
  { aba: "Clientes", icone: "domain", t: "1. Cadastre a empresa cliente", d: "Em Clientes, cadastre a empresa com o CNPJ. Ela pode ser convidada para enviar documentos pelo app." },
  { aba: "Fiscal", fiscal: "integra", icone: "file-sign", t: "2. Procuração no Integra Contador", d: "Em Fiscal > Integra Contador, inclua o CNPJ do cliente e toque em “Verificar procuração”: o cliente precisa ter dado procuração ao escritório no e-CAC." },
  { aba: "Fiscal", fiscal: "integra", alvo: "ic-pgdasd_das", icone: "barcode", t: "3. Gere o DAS do Simples", d: "Abra o cliente e escolha “Gerar DAS”: informe o período (AAAAMM), confira e emita. A guia fica salva e 1 crédito vale 15 emissões." },
  { aba: "Agenda", icone: "calendar-clock", t: "4. Vencimentos no Calendário", d: "O DAS e as demais guias entram no Calendário, com aviso ao cliente 5 dias antes do vencimento." },
  { aba: "CRM", icone: "view-column-outline", t: "5. Acompanhe a carteira", d: "No CRM ficam as empresas e as obrigações de cada mês, por etapa." },
  { aba: "__adicionais", icone: "cart-plus", t: "6. Créditos e adicionais", d: "Quando precisar de mais consultas, guias ou notas, toque em Adicionais no menu." },
];
// Empresa: o tour usa um serviço da empresa (emitir nota fiscal de serviço)
const PASSOS_EMP: Passo[] = [
  { aba: "Fiscal", fiscal: "nfse", icone: "domain", t: "1. Cadastre a empresa emitente", d: "Em Fiscal > NFS-e, cadastre o CNPJ da empresa e o certificado digital A1 para emitir as notas." },
  { aba: "Clientes", icone: "account-plus-outline", t: "2. Cadastre quem vai receber a nota", d: "Em Clientes, cadastre o tomador do serviço (pessoa ou empresa) com CPF ou CNPJ e e-mail." },
  { aba: "Fiscal", fiscal: "nfse", icone: "file-document-edit-outline", t: "3. Emita a nota de serviço", d: "Em Fiscal > NFS-e, escolha o tomador, descreva o serviço e o valor, confira e emita. Na próxima, use “Preencher igual” à última nota." },
  { aba: "Gestão", icone: "cash-multiple", t: "4. Acompanhe o financeiro", d: "Em Financeiro ficam os recebimentos e cobranças da conta Asaas da empresa." },
  { aba: "Agenda", icone: "calendar-month-outline", t: "5. Prazos e impostos", d: "No Calendário ficam os vencimentos do DAS e os compromissos da empresa." },
  { aba: "__adicionais", icone: "cart-plus", t: "6. Créditos e adicionais", d: "Quando precisar de mais notas ou de um serviço extra, toque em Adicionais no menu." },
];
const PASSOS_KIND: Record<string, Passo[]> = { escritorio: PASSOS_ADV, contabil: PASSOS_CONT, empresa: PASSOS_EMP };

/** Tour da primeira vez no escritório, um por perfil: Advocacia (trilha do caso), Contabilidade (DAS pelo Integra Contador) e Empresa (NFS-e). */
export function TourEscritorio({ uid, forcar, onAba, kind = "escritorio" }: { uid?: string; forcar?: boolean; kind?: string; onAba: (aba: string, fiscal?: string, alvo?: string) => void }) {
  const PASSOS = PASSOS_KIND[kind] || PASSOS_ADV;
  const chave = `tour_escritorio:${kind}:${uid || "visitante"}`;
  const [i, setI] = useState<number | null>(forcar ? 0 : null);
  useEffect(() => {
    if (forcar) return;
    AsyncStorage.getItem(chave).then((v) => { if (!v) setI(0); }).catch(() => {});
  }, [chave, forcar]);
  useEffect(() => { if (i !== null && PASSOS[i]?.aba) onAba(PASSOS[i].aba!, PASSOS[i].fiscal, PASSOS[i].alvo); }, [i]);  // eslint-disable-line react-hooks/exhaustive-deps
  if (i === null) return null;
  const fim = () => { setI(null); AsyncStorage.setItem(chave, "1").catch(() => {}); onAba("Carteira"); };
  const p = PASSOS[i];
  return (
    <View style={s.box} testID="tour-escritorio" accessibilityLiveRegion="polite">
      <View style={s.row}>
        <MaterialCommunityIcons name={p.icone as any} size={26} color={colors.onBrandPrimary} />
        <Text style={s.t} testID="tour-titulo">{p.t}</Text>
        <Text style={s.n}>{i + 1}/{PASSOS.length}</Text>
      </View>
      <Text style={s.d}>{p.d}</Text>
      <View style={s.row}>
        <Pressable testID="tour-pular" onPress={fim} style={s.btnO} accessibilityRole="button"><Text style={s.btnOT}>Pular</Text></Pressable>
        {i > 0 ? <Pressable testID="tour-voltar" onPress={() => setI(i - 1)} style={s.btnO} accessibilityRole="button"><Text style={s.btnOT}>Voltar</Text></Pressable> : null}
        <Pressable testID="tour-proximo" onPress={() => (i + 1 < PASSOS.length ? setI(i + 1) : fim())} style={s.btn} accessibilityRole="button"><Text style={s.btnT}>{i + 1 < PASSOS.length ? "Próximo" : "Concluir"}</Text></Pressable>
      </View>
    </View>
  );
}

const s = StyleSheet.create({
  box: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.brandPrimary, borderWidth: 3, borderColor: colors.warning },
  row: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  t: { flex: 1, fontSize: fontSize.lg, fontWeight: "800", color: colors.onBrandPrimary },
  n: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onBrandPrimary },
  d: { fontSize: fontSize.base, color: colors.onBrandPrimary, lineHeight: 24 },
  btn: { flex: 1, minHeight: 48, borderRadius: radius.sm, backgroundColor: colors.surface, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "800", color: colors.brandPrimary },
  btnO: { minHeight: 48, paddingHorizontal: spacing.md, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.onBrandPrimary, alignItems: "center", justifyContent: "center" },
  btnOT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
});
