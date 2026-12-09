import { Linking, Platform, Pressable, StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, radius, spacing } from "@/src/theme";

// Links oficiais das lojas (iOS / Android) e site, para o cliente baixar ou abrir o app do governo.
const APPS = {
  meuinss: { nome: "Meu INSS", ios: "https://apps.apple.com/br/app/meu-inss/id1243048358", android: "https://play.google.com/store/apps/details?id=br.gov.dataprev.meuinss", web: "https://meu.inss.gov.br" },
  ctps: { nome: "Carteira de Trabalho Digital", ios: "https://apps.apple.com/br/app/carteira-de-trabalho-digital/id1295257499", android: "https://play.google.com/store/apps/details?id=br.gov.dataprev.carteiradigital", web: "https://servicos.mte.gov.br" },
} as const;
export type AppId = keyof typeof APPS;

/** Qual app oficial ajuda a conseguir cada documento. */
export const APP_DO_DOC: Record<string, AppId[]> = { cnis: ["meuinss"], ppp: ["meuinss"], ctps: ["ctps"], carta_inss: ["meuinss"], extrato_pagamento: ["meuinss"] };

export function AppLinks({ apps, testID = "app-links" }: { apps: AppId[]; testID?: string }) {
  if (!apps.length) return null;
  return (
    <View style={s.row} testID={testID}>
      {apps.map((id) => {
        const a = APPS[id];
        const url = Platform.OS === "ios" ? a.ios : Platform.OS === "android" ? a.android : a.web;
        return (
          <Pressable key={id} testID={`${testID}-${id}`} onPress={() => Linking.openURL(url)} style={s.btn} accessibilityRole="link" accessibilityLabel={`Baixar ou abrir o app ${a.nome}`}>
            <MaterialCommunityIcons name={Platform.OS === "web" ? "open-in-new" : "download"} size={20} color={colors.brandPrimary} />
            <Text style={s.t}>{Platform.OS === "web" ? `Abrir ${a.nome}` : `Baixar ou abrir ${a.nome}`}</Text>
          </Pressable>
        );
      })}
    </View>
  );
}

const s = StyleSheet.create({
  row: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm, marginTop: spacing.xs },
  btn: { flexDirection: "row", alignItems: "center", gap: 6, minHeight: 44, maxWidth: "100%", flexShrink: 1, paddingHorizontal: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary, backgroundColor: colors.surface },
  t: { flexShrink: 1, fontSize: 15, fontWeight: "800", color: colors.brandPrimary },
});
