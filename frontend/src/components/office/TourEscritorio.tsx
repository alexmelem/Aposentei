import AsyncStorage from "@react-native-async-storage/async-storage";
import { useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";

type Passo = { aba?: string; t: string; d: string; icone: string; fiscal?: string; alvo?: string };
const PASSOS_ADV: Passo[] = [
  { aba: "Carteira", icone: "account-search-outline", t: "1. Escolha o cliente", d: "No Início, toque em “Escolher cliente”. O cliente e o caso escolhidos valem para todos os serviços e ficam guardados: ao voltar, está tudo como você deixou." },
  { aba: "Clientes", icone: "account-plus-outline", t: "2. Cadastre o cliente", d: "Em Clientes você cadastra a pessoa atendida, abre os casos dela e pode convidá-la para o app." },
  { aba: "Serviços", icone: "toolbox-outline", t: "3. Escolha o serviço", d: "Em Serviços ficam todos os serviços. Os formulários já abrem no cliente e no caso escolhidos." },
  { aba: "Pecas", icone: "file-document-edit-outline", t: "4. Peças e análises", d: "Em Peças e análises ficam, um por cartão, as peças administrativas e judiciais, recursos, pareceres e análises (peças e pareceres exigem OAB)." },
  { aba: "Acompanhamento", icone: "timeline-clock-outline", t: "5. Acompanhe o cliente", d: "Em Acompanhamento você vê a linha do tempo do cliente: documentos, serviços, peças, relatórios, prazos, mensagens e publicações." },
  { aba: "Relatorios", icone: "file-chart-outline", t: "6. Relatórios do cliente", d: "Em Relatórios ficam os resultados, as peças e os relatórios de todos os casos do cliente, prontos para abrir em PDF." },
  { aba: "Agenda", icone: "calendar-month-outline", t: "7. Prazos e CRM", d: "No Calendário ficam os prazos e compromissos; no CRM, o funil de atendimentos." },
  { aba: "Gestão", icone: "shield-account-outline", t: "8. Administrador", d: "Em Administrador ficam o fluxo de caixa e a gestão do seu escritório, a Equipe e as Publicações do diário (DJEN) pela OAB. Os relatórios do escritório abrem pelo botão do Início." },
  { aba: "__adicionais", icone: "cart-plus", t: "9. Créditos e adicionais", d: "Quando precisar de mais usos ou de um serviço extra, toque em Adicionais (em dourado) no menu." },
];
// Contabilidade: o tour usa um serviço contábil de verdade (gerar o DAS do Simples pelo Integra Contador)
const PASSOS_CONT: Passo[] = [
  { aba: "Carteira", icone: "account-search-outline", t: "1. Escolha a empresa cliente", d: "No Início, toque em “Escolher cliente”. A empresa escolhida vale para todos os serviços e fica guardada." },
  { aba: "Clientes", icone: "domain", t: "2. Cadastre a empresa cliente", d: "Em Clientes, cadastre a empresa com o CNPJ. Ela pode ser convidada para enviar documentos pelo app." },
  { aba: "Fiscal", fiscal: "integra", icone: "file-sign", t: "3. Procuração no Integra Contador", d: "Em Fiscal > Integra Contador, inclua o CNPJ do cliente e toque em “Verificar procuração”: o cliente precisa ter dado procuração ao escritório no e-CAC." },
  { aba: "Fiscal", fiscal: "integra", alvo: "ic-pgdasd_das", icone: "barcode", t: "4. Gere o DAS do Simples", d: "Abra o cliente e escolha “Gerar DAS”: informe o período (AAAAMM), confira e emita. A guia fica salva e 1 crédito vale 15 emissões." },
  { aba: "Acompanhamento", icone: "timeline-clock-outline", t: "5. Acompanhe o cliente", d: "Em Acompanhamento fica a linha do tempo da empresa cliente: documentos, guias, serviços, prazos e mensagens." },
  { aba: "Relatorios", icone: "file-chart-outline", t: "6. Relatórios do cliente", d: "Em Relatórios ficam os resultados e relatórios de cada empresa cliente, em PDF." },
  { aba: "Agenda", icone: "calendar-clock", t: "7. Vencimentos e CRM", d: "O DAS e as demais guias entram no Calendário, com aviso ao cliente 5 dias antes. No CRM ficam as obrigações de cada mês, por etapa." },
  { aba: "Gestão", icone: "shield-account-outline", t: "8. Administrador", d: "Em Administrador ficam o fluxo de caixa e a gestão da sua contabilidade, a Equipe e as Publicações do diário (DJEN) por nome." },
  { aba: "__adicionais", icone: "cart-plus", t: "9. Créditos e adicionais", d: "Quando precisar de mais consultas, guias ou notas, toque em Adicionais (em dourado) no menu." },
];
// Empresa: o tour usa um serviço da empresa (emitir nota fiscal de serviço)
const PASSOS_EMP: Passo[] = [
  { aba: "Carteira", icone: "domain", t: "1. Sua empresa e o grupo", d: "No Início fica a empresa ativa. Inclua filiais ou empresas do grupo e troque a ativa com um toque; a visão somada mostra o grupo todo." },
  { aba: "Fiscal", fiscal: "nfse", icone: "domain", t: "2. Cadastre a empresa emitente", d: "Em Fiscal > NFS-e, cadastre o CNPJ da empresa ativa e o certificado digital A1 para emitir as notas." },
  { aba: "Clientes", icone: "account-plus-outline", t: "3. Cadastre quem vai receber a nota", d: "Em Clientes, cadastre o tomador do serviço (pessoa ou empresa) com CPF ou CNPJ e e-mail." },
  { aba: "Fiscal", fiscal: "nfse", icone: "file-document-edit-outline", t: "4. Emita a nota de serviço", d: "Em Fiscal > NFS-e, escolha o tomador, descreva o serviço e o valor, confira e emita. Na próxima, use “Preencher igual” à última nota." },
  { aba: "Relatorios", icone: "file-chart-outline", t: "5. Relatórios", d: "Em Relatórios ficam os relatórios de cada cliente. O relatório do grupo e o panorama abrem pelo botão “Relatórios do escritório” no Início." },
  { aba: "Agenda", icone: "calendar-month-outline", t: "6. Prazos, impostos e CRM", d: "No Calendário ficam os vencimentos do DAS e os compromissos; no CRM, os atendimentos." },
  { aba: "Gestão", icone: "shield-account-outline", t: "7. Administrador", d: "Em Administrador ficam o fluxo de caixa e a gestão da empresa ativa, a Equipe e as Publicações do diário (DJEN) por nome." },
  { aba: "__adicionais", icone: "cart-plus", t: "8. Créditos e adicionais", d: "Quando precisar de mais notas ou de um serviço extra, toque em Adicionais (em dourado) no menu." },
];
const PASSOS_KIND: Record<string, Passo[]> = { escritorio: PASSOS_ADV, contabil: PASSOS_CONT, empresa: PASSOS_EMP };

/** Tour da primeira vez no escritório, um por perfil: Advocacia (trilha do caso), Contabilidade (DAS pelo Integra Contador) e Empresa (NFS-e). */
export function TourEscritorio({ uid, forcar, onAba, kind = "escritorio" }: { uid?: string; forcar?: boolean; kind?: string; onAba: (aba: string, fiscal?: string, alvo?: string) => void }) {
  const PASSOS = PASSOS_KIND[kind] || PASSOS_ADV;
  const chave = `tour_escritorio:v2:${kind}:${uid || "visitante"}`;  // dez/2026: menu novo, o tour aparece de novo uma vez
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
