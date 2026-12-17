// Design tokens for Aposentei!. Light-only theme optimized for elderly / low-literacy users.
// Colors match /app/design_guidelines.json exactly.

import { useMemo } from "react";
import { Appearance, Platform, StyleSheet, useColorScheme } from "react-native";

export type ColorScheme = "light" | "dark";

const light = {
  // Surfaces
  // Cores do logo: azul-marinho (destaque principal), verde-azulado e verde-claro (apoio) e dourado (selos e realces)
  surface: "#FFFFFF",
  onSurface: "#1F1F1F",
  surfaceSecondary: "#F4F8F8",
  onSurfaceSecondary: "#1C1F23",
  surfaceTertiary: "#EEF3F4",
  onSurfaceTertiary: "#1C1F23",
  surfaceInverse: "#1E2F55",
  onSurfaceInverse: "#FFFFFF",
  muted: "#56656A",

  brand: "#24396B",
  onBrand: "#FFFFFF",
  brandPrimary: "#24396B",
  onBrandPrimary: "#FFFFFF",
  brandSecondary: "#4F8C8A",
  onBrandSecondary: "#FFFFFF",
  brandTertiary: "#E3EEF0",
  onBrandTertiary: "#1E3F5C",
  accent: "#E9B23C",
  // Topo das telas: azul-marinho escuro com filete amarelo (padrão visual das telas de referência)
  header: "#1B2A44",
  onHeader: "#FFFFFF",
  headerAccent: "#F2C230",
  onAccent: "#1C1F23",

  // Degradê suave do destaque (usado só em pequenos detalhes)
  gradientStart: "#24396B",
  gradientMid: "#3A5F7A",
  gradientEnd: "#4F8C8A",
  onGradient: "#FFFFFF",

  // Status
  success: "#1E6B47",
  onSuccess: "#FFFFFF",
  warning: "#8A5A00",
  onWarning: "#FFFFFF",
  warningContainer: "#FFF4DC",
  error: "#B42318",
  onError: "#FFFFFF",
  info: "#2F6B78",
  onInfo: "#FFFFFF",

  // Relatório (modelo dez/2026): faixa azul, destaque amarelo, número em azul vivo e data em laranja
  reportHeader: "#2340A8",
  onReportHeader: "#FFFFFF",
  reportAccent: "#FBC531",
  onReportAccent: "#3D2E00",
  reportValue: "#2B5FD0",
  reportDate: "#C27C00",
  reportBg: "#F3F6FC",
  reportOk: "#DDF5E5",
  onReportOk: "#0F3D22",

  // Lines
  border: "#D9E3E6",
  borderStrong: "#1E2F55",
  divider: "#D9E3E6",
};

export type ThemeColors = typeof light;

export const defaultScheme = "light" satisfies ColorScheme;
export const themes: { light: ThemeColors; dark?: ThemeColors } = { light };

export const spacing = { xs: 8, sm: 12, md: 16, lg: 24, xl: 32, xxl: 48, xxxl: 64 };
export const radius = { sm: 8, md: 14, lg: 18, pill: 999 }; // cantos das telas de referência
// dez/2026: fonte um pouco menor (web mais compacta; celular levemente menor)
export const fontSize = Platform.OS === "web" ? { sm: 14, base: 16, lg: 19, xl: 24, xxl: 30 } : { sm: 15, base: 17, lg: 21, xl: 26, xxl: 32 };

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
