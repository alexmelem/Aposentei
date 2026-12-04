// Design tokens for Aposentei!. Light-only theme optimized for elderly / low-literacy users.
// Colors match /app/design_guidelines.json exactly.

import { useMemo } from "react";
import { Appearance, StyleSheet, useColorScheme } from "react-native";

export type ColorScheme = "light" | "dark";

const light = {
  // Surfaces
  // Sistema visual dos documentos v1.0 (papel #FFFFFF, tinta #1F1F1F, apoio #7C8583, régua #E8E3D9, destaque #D0613A): fundo branco, cartões creme, tinta grafite e destaque terracota
  surface: "#FFFFFF",
  onSurface: "#1F1F1F",
  surfaceSecondary: "#FDF8F1",
  onSurfaceSecondary: "#1C1F23",
  surfaceTertiary: "#F6F4F1",
  onSurfaceTertiary: "#1C1F23",
  surfaceInverse: "#1C1F23",
  onSurfaceInverse: "#FFFFFF",
  muted: "#7C8583",

  brand: "#D0613A",
  onBrand: "#FFFFFF",
  brandPrimary: "#D0613A",
  onBrandPrimary: "#FFFFFF",
  brandSecondary: "#1C1F23",
  onBrandSecondary: "#FFFFFF",
  brandTertiary: "#FCE6D2",
  onBrandTertiary: "#A9441F",
  accent: "#F4B35E",
  onAccent: "#1C1F23",

  // Degradê suave do destaque (usado só em pequenos detalhes)
  gradientStart: "#D0613A",
  gradientMid: "#D96A40",
  gradientEnd: "#E8875A",
  onGradient: "#FFFFFF",

  // Status
  success: "#1E6B47",
  onSuccess: "#FFFFFF",
  warning: "#8A5A00",
  onWarning: "#FFFFFF",
  error: "#B42318",
  onError: "#FFFFFF",
  info: "#8B3A2E",
  onInfo: "#FFFFFF",

  // Lines
  border: "#E8E3D9",
  borderStrong: "#1C1F23",
  divider: "#E8E3D9",
};

export type ThemeColors = typeof light;

export const defaultScheme = "light" satisfies ColorScheme;
export const themes: { light: ThemeColors; dark?: ThemeColors } = { light };

export const spacing = { xs: 8, sm: 12, md: 16, lg: 24, xl: 32, xxl: 48, xxxl: 64 };
export const radius = { sm: 8, md: 14, lg: 18, pill: 999 }; // cantos das telas de referência
export const fontSize = { sm: 16, base: 18, lg: 22, xl: 28, xxl: 34 };

export function setColorScheme(scheme: ColorScheme | null) {
  Appearance.setColorScheme?.(scheme ?? "unspecified");
}

setColorScheme?.(themes.dark ? null : defaultScheme);

export function useTheme(): { scheme: ColorScheme; colors: ThemeColors } {
  const system = useColorScheme();
  const scheme: ColorScheme = (system === "light" || system === "dark") && themes[system] ? system : defaultScheme;
  return { scheme, colors: themes[scheme] ?? themes.light };
}

export function makeStyles<T extends StyleSheet.NamedStyles<T> | StyleSheet.NamedStyles<any>>(
  factory: (colors: ThemeColors) => T & StyleSheet.NamedStyles<any>,
): () => T {
  return function useStyles(): T {
    const { colors } = useTheme();
    return useMemo(() => StyleSheet.create(factory(colors)), [colors]);
  };
}

export const colors = light;
