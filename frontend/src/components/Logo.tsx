import React from "react";
import { View, Text, StyleSheet } from "react-native";
import { colors } from "@/src/theme";
import { Image } from "expo-image";

/**
 * Logo "INSS Fácil" — identidade visual inspirada no Meu INSS (verde/azul
 * institucional), com triângulo/montanha estilizada representando apoio e
 * proteção social.
 */
export function Logo({ size = 72, showText = true, horizontal = false }: { size?: number; showText?: boolean; horizontal?: boolean }) {
  const s = size;
  return (
    <View style={[styles.wrap, horizontal && styles.wrapRow]} testID="app-logo">
      <Image source={require("@/assets/images/logo-mark.png")} style={{ width: s, height: s, borderRadius: s * 0.22 }} contentFit="cover" />

      {showText && (
        <View style={[horizontal ? styles.textRow : styles.textCol]}>
          <Text style={[styles.title, { fontSize: horizontal ? s * 0.42 : Math.min(28, s * 0.38) }]}>INSS Fácil</Text>
          {!horizontal && <Text style={styles.subtitle}>Seu direito, simples</Text>}
        </View>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { alignItems: "center", justifyContent: "center", gap: 10 },
  wrapRow: { flexDirection: "row", gap: 12 },
  iconBox: { overflow: "hidden", position: "relative", alignItems: "center", justifyContent: "flex-end" },
  triLarge: {
    position: "absolute",
    width: 0, height: 0,
    borderStyle: "solid",
    borderLeftColor: "transparent",
    borderRightColor: "transparent",
    borderBottomColor: "#FFFFFF",
  },
  triSmall: {
    position: "absolute",
    width: 0, height: 0,
    borderStyle: "solid",
    borderLeftColor: "transparent",
    borderRightColor: "transparent",
    borderBottomColor: "#8ED1A3",
    opacity: 0.95,
  },
  base: {
    position: "absolute",
    backgroundColor: "#FFFFFF",
    borderRadius: 4,
    opacity: 0.9,
  },
  textCol: { alignItems: "center" },
  textRow: { justifyContent: "center" },
  title: { color: colors.brandPrimary, fontWeight: "800", letterSpacing: -0.5 },
  subtitle: { color: colors.muted, fontSize: 14, marginTop: 2 },
});
