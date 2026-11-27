import { useEffect, useState } from "react";
import { Linking, ScrollView, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { ListenButton } from "@/src/components/ListenButton";
import { HelpButton } from "@/src/components/HelpButton";
import { DiyHelpReminder } from "@/src/components/DiyHelpReminder";
import { LegalOfferBubble } from "@/src/components/LegalOfferBubble";
import { useRouter } from "expo-router";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { useConfig } from "@/src/utils/config";

const DEFAULT_STEPS = [
  { icon: "cellphone-arrow-down", title: "Baixe o app Meu INSS", text: "Procure 'Meu INSS' na loja do seu celular (Play Store ou App Store) e instale. É grátis." },
  { icon: "account-key", title: "Entre com a conta gov.br", text: "Toque em 'Entrar com gov.br'. Digite seu CPF e toque em 'Continuar'." },
  { icon: "lock-reset", title: "Não tem senha? Crie uma", text: "Toque em 'Criar conta gov.br'. Responda as perguntas ou use o reconhecimento do rosto (selfie)." },
  { icon: "shield-star", title: "Aumente o nível da conta", text: "Para pedir benefícios, sua conta precisa ser Prata ou Ouro. Use o app gov.br e faça a validação facial." },
  { icon: "file-plus", title: "Faça o pedido", text: "No Meu INSS, toque em 'Pedir benefício', procure o nome do benefício e siga as perguntas." },
  { icon: "paperclip", title: "Anexe os documentos", text: "Envie fotos dos documentos que separamos para você aqui no app (laudos, RG, CPF, etc.)." },
  { icon: "bell-ring", title: "Acompanhe o pedido", text: "Em 'Consultar pedidos' você vê se foi aprovado ou se o INSS pediu mais documentos." },
];

const ICONS = ["cellphone-arrow-down", "account-key", "lock-reset", "shield-star", "file-plus", "paperclip", "bell-ring"];

export default function GovBr() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const cfg = useConfig();
  const STEPS = (cfg?.govbr_steps?.length ? cfg.govbr_steps : DEFAULT_STEPS).map((s, i) => ({ ...s, icon: ICONS[i] || "check-circle" }));
  const [docs, setDocs] = useState<{ benefit_name: string; documents: string[] } | null>(null);
  useEffect(() => { api<any>("/benefit-docs").then(setDocs).catch(() => {}); }, []);
  const all = STEPS.map((s, i) => `Passo ${i + 1}. ${s.title}. ${s.text}`).join(" ");
  return (
    <View style={styles.root}>
      <ScreenHeader title="Como usar o gov.br e Meu INSS" />
      <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }}>
        <DiyHelpReminder />
        <PrimaryButton testID="govbr-go-protocolo" title="Prefere o pedido automatizado? Veja aqui" variant="outline" onPress={() => router.push("/protocolo" as any)} />
        <View style={styles.intro}>
          <Text style={styles.introText}>Siga os passos abaixo com calma. Se precisar, peça ajuda a um familiar ou fale com um advogado.</Text>
          <ListenButton text={all} testID="govbr-listen" />
        </View>
        {docs?.documents?.length ? (
          <View style={styles.step} testID="govbr-docs">
            <View style={{ flex: 1, gap: 8 }}>
              <Text style={styles.stepTitle}>Documentos que você vai precisar{docs.benefit_name ? ` (${docs.benefit_name})` : ""}</Text>
              {docs.documents.map((d, i) => (
                <View key={i} style={{ flexDirection: "row", gap: 8, alignItems: "center" }}>
                  <MaterialCommunityIcons name="file-document-outline" size={24} color={colors.brandPrimary} />
                  <Text style={[styles.stepText, { flex: 1 }]}>{d}</Text>
                </View>
              ))}
              <PrimaryButton testID="govbr-send-docs" title="Enviar documentos" variant="outline" onPress={() => router.push("/documents")} />
            </View>
          </View>
        ) : null}
        <PrimaryButton testID="govbr-go-account" title="Cadastrar minha conta gov.br no app" variant="secondary" onPress={() => router.push("/govbr-account")}
          icon={<MaterialCommunityIcons name="account-lock" size={24} color={colors.onBrandSecondary} />} />
        {STEPS.map((s, i) => (
          <View key={i} style={styles.step} testID={`govbr-step-${i + 1}`}>
            <View style={styles.num}><Text style={styles.numText}>{i + 1}</Text></View>
            <View style={{ flex: 1, gap: 8 }}>
              <View style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
                <MaterialCommunityIcons name={s.icon as any} size={26} color={colors.brandPrimary} />
                <Text style={styles.stepTitle}>{s.title}</Text>
              </View>
              <Text style={styles.stepText}>{s.text}</Text>
            </View>
          </View>
        ))}
        <HelpButton step="Como entrar no Meu INSS" testID="govbr-help" />
        <PrimaryButton testID="govbr-open-meuinss" title="Abrir Meu INSS" onPress={() => Linking.openURL("https://meu.inss.gov.br")}
          icon={<MaterialCommunityIcons name="open-in-new" size={24} color="#FFFFFF" />} />
        <PrimaryButton testID="govbr-open-govbr" title="Abrir gov.br" variant="outline" onPress={() => Linking.openURL("https://sso.acesso.gov.br")} />
        <View style={styles.changeBox} testID="govbr-change-box">
          <Text style={styles.changeTitle}>Mudou de ideia? Deixe com a gente!</Text>
          {[
            ["account-tie", "Atendimento especializado em INSS"],
            ["folder-check", "Seus arquivos organizados num só lugar"],
            ["format-list-checks", "Checklist dos documentos, item por item"],
            ["trophy", "Pedido mais completo, com maior chance de sucesso"],
          ].map(([ic, t]) => (
            <View key={t} style={styles.changeRow}>
              <MaterialCommunityIcons name={ic as any} size={28} color={colors.onAccent} />
              <Text style={styles.changeT}>{t}</Text>
            </View>
          ))}
          <PrimaryButton testID="govbr-want-app" title="Mudei de ideia: quero a Equipe de Suporte Administrativo" onPress={() => { api("/path-choice", { method: "POST", body: JSON.stringify({ path: "app" }) }).catch(() => {}); router.push("/plans"); }}
            icon={<MaterialCommunityIcons name="hand-heart" size={26} color={colors.onBrandPrimary} />} />
          <Text style={styles.changeT}>Você só paga se o benefício sair.</Text>
        </View>
      </ScrollView>
      <LegalOfferBubble />
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  intro: { backgroundColor: colors.brandTertiary, padding: spacing.md, borderRadius: radius.md, gap: spacing.sm, alignItems: "flex-start" },
  introText: { fontSize: fontSize.base, color: colors.onBrandTertiary, lineHeight: 28, fontWeight: "600" },
  step: { flexDirection: "row", gap: spacing.md, padding: spacing.md, borderWidth: 2, borderColor: colors.border, borderRadius: radius.md },
  num: { width: 44, height: 44, borderRadius: 22, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  numText: { color: colors.onBrandPrimary, fontSize: fontSize.lg, fontWeight: "800" },
  stepTitle: { flex: 1, fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  stepText: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 28 },
  changeBox: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.lg, backgroundColor: colors.accent, borderWidth: 3, borderColor: colors.onAccent },
  changeTitle: { fontSize: fontSize.xl, fontWeight: "800", color: colors.onAccent },
  changeRow: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  changeT: { flex: 1, fontSize: fontSize.base, fontWeight: "700", color: colors.onAccent, lineHeight: 24 },
});
