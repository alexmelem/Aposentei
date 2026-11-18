import React from "react";
import { View, Text, StyleSheet } from "react-native";
import { colors } from "@/src/theme";
import { LogoMark } from "./LogoMark";

/** Logo "Aposentei!": marca amarela com check + "Aposentei" em preto e "!" em azul. */
export function Logo({ size = 72, showText = true, horizontal = false }: { size?: number; showText?: boolean; horizontal?: boolean }) {
  const fs = horizontal ? size * 0.5 : Math.min(32, size * 0.4);
  return (
    <View style={[styles.wrap, horizontal && styles.wrapRow]} testID="app-logo">
      <LogoMark size={size} />
      {showText && (
        <View style={horizontal ? styles.textRow : styles.textCol}>
          <Text style={[styles.title, { fontSize: fs }]}>
            Aposentei<Text style={styles.accent}>!</Text>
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
  title: { color: colors.onSurface, fontWeight: "900", letterSpacing: -0.5 },
  accent: { color: colors.brandPrimary },
  subtitle: { color: colors.muted, fontSize: 14, marginTop: 2 },
});
