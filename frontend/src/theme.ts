// Design tokens for INSS Fácil. Light-only theme optimized for elderly / low-literacy users.
// Colors match /app/design_guidelines.json exactly.

import { useMemo } from "react";
import { Appearance, StyleSheet, useColorScheme } from "react-native";

export type ColorScheme = "light" | "dark";

const light = {
  // Surfaces
  surface: "#FFFFFF",
  onSurface: "#111318",
  surfaceSecondary: "#F5F7FB",
  onSurfaceSecondary: "#111318",
  surfaceTertiary: "#E8EDF6",
  onSurfaceTertiary: "#111318",
  surfaceInverse: "#111318",
  onSurfaceInverse: "#FFFFFF",
  muted: "#4B5563",

  // Brand (logo: amarelo + preto + azul)
  brand: "#1F5FD6",
  onBrand: "#FFFFFF",
  brandPrimary: "#1F5FD6",
  onBrandPrimary: "#FFFFFF",
  brandSecondary: "#111318",
  onBrandSecondary: "#FFFFFF",
  brandTertiary: "#FFF4CC",
  onBrandTertiary: "#5C4300",
  accent: "#FFC928",
  onAccent: "#111318",

  // Status
  success: "#1E6B47",
  onSuccess: "#FFFFFF",
  warning: "#8A5A00",
  onWarning: "#FFFFFF",
  error: "#B42318",
  onError: "#FFFFFF",
  info: "#1F5FD6",
  onInfo: "#FFFFFF",

  // Lines
  border: "#DDE3EC",
  borderStrong: "#111318",
  divider: "#DDE3EC",
};

export type ThemeColors = typeof light;

export const defaultScheme = "light" satisfies ColorScheme;
export const themes: { light: ThemeColors; dark?: ThemeColors } = { light };

export const spacing = { xs: 8, sm: 12, md: 16, lg: 24, xl: 32, xxl: 48, xxxl: 64 };
export const radius = { sm: 8, md: 16, lg: 24, pill: 999 };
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
