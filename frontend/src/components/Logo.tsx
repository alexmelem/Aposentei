import React from "react";
import { View, Text, StyleSheet } from "react-native";
import { colors } from "@/src/theme";
import { LogoMark, BRAND_INK } from "./LogoMark";
import { SUFIXO_PERFIL } from "@/src/utils/nomePerfil";

export const BRAND_BLUE = "#1F5FD6";

/** Logo "Aposentei!": marca amarela com check + "Aposent" em preto e "ei!" em azul. */
/** perfil: escritorio, contabil ou empresa — escreve só a diferença depois do logo (Jurídico, Contador ou Empresa). */
export function Logo({ size = 72, showText = true, horizontal = false, perfil }: { size?: number; showText?: boolean; horizontal?: boolean; perfil?: string | null }) {
  const suf = perfil ? SUFIXO_PERFIL[perfil] : undefined;
  const fs = horizontal ? size * 0.5 : Math.min(32, size * 0.4);
  return (
    <View style={[styles.wrap, horizontal && styles.wrapRow]} testID="app-logo">
      <LogoMark size={size} />
      {showText && (
        <View style={horizontal ? styles.textRow : styles.textCol}>
          <Text style={[styles.title, { fontSize: fs }]}>
            Aposent<Text style={styles.accent}>ei!</Text>{suf ? <Text style={styles.suf} testID="app-logo-perfil"> {suf}</Text> : null}
          </Text>
          {!horizontal && <Text style={styles.subtitle}>Seu direito, simples</Text>}
        </View>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { alignItems: "center", justifyContent: "center", gap: 10 },
  wrapRow: { flexDirection: "row", gap: 12 },
  textCol: { alignItems: "center" },
  textRow: { justifyContent: "center" },
  // Cores fixas da marca: não mudam com a paleta do app
  title: { color: BRAND_INK, fontWeight: "900", letterSpacing: -0.5 },
  accent: { color: BRAND_BLUE },
  suf: { color: BRAND_INK, fontWeight: "600" },
  subtitle: { color: colors.muted, fontSize: 14, marginTop: 2 },
});
