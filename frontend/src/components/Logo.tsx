import React from "react";
import { View, Text, StyleSheet } from "react-native";
import { LinearGradient } from "expo-linear-gradient";

/**
 * Logo "INSS Fácil" — identidade visual inspirada no Meu INSS (verde/azul
 * institucional), com triângulo/montanha estilizada representando apoio e
 * proteção social.
 */
export function Logo({ size = 72, showText = true, horizontal = false }: { size?: number; showText?: boolean; horizontal?: boolean }) {
  const s = size;
  return (
    <View style={[styles.wrap, horizontal && styles.wrapRow]} testID="app-logo">
      <View style={[styles.iconBox, { width: s, height: s, borderRadius: s * 0.22 }]}>
        <LinearGradient
          colors={["#0F4C25", "#0B3A5A"]}
          start={{ x: 0, y: 0 }}
          end={{ x: 1, y: 1 }}
          style={StyleSheet.absoluteFill}
        />
        {/* Triangles / mountains — evokes Meu INSS pyramid motif */}
        <View style={[styles.triLarge, { borderBottomWidth: s * 0.5, borderLeftWidth: s * 0.28, borderRightWidth: s * 0.28, bottom: s * 0.18 }]} />
        <View style={[styles.triSmall, { borderBottomWidth: s * 0.32, borderLeftWidth: s * 0.2, borderRightWidth: s * 0.2, bottom: s * 0.18, left: s * 0.08 }]} />
        <View style={[styles.triSmall, { borderBottomWidth: s * 0.32, borderLeftWidth: s * 0.2, borderRightWidth: s * 0.2, bottom: s * 0.18, right: s * 0.08 }]} />
        <View style={[styles.base, { bottom: s * 0.14, height: s * 0.05, left: s * 0.12, right: s * 0.12 }]} />
      </View>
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
  title: { color: "#0A1929", fontWeight: "800", letterSpacing: -0.5 },
  subtitle: { color: "#3B4D5C", fontSize: 14, marginTop: 2 },
});
