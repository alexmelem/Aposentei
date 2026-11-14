// Design tokens for INSS Fácil. Light-only theme optimized for elderly / low-literacy users.
// Colors match /app/design_guidelines.json exactly.

import { useMemo } from "react";
import { Appearance, StyleSheet, useColorScheme } from "react-native";

export type ColorScheme = "light" | "dark";

const light = {
  // Surfaces
  surface: "#FFFFFF",
  onSurface: "#13233F",
  surfaceSecondary: "#F2F6F9",
  onSurfaceSecondary: "#13233F",
  surfaceTertiary: "#E4ECF2",
  onSurfaceTertiary: "#13233F",
  surfaceInverse: "#13233F",
  onSurfaceInverse: "#FFFFFF",
  muted: "#4A5B6E",

  // Brand (from approved logo: navy + teal + mint + gold)
  brand: "#1F3A68",
  onBrand: "#FFFFFF",
  brandPrimary: "#1F3A68",
  onBrandPrimary: "#FFFFFF",
  brandSecondary: "#2C7A6B",
  onBrandSecondary: "#FFFFFF",
  brandTertiary: "#E3F3EC",
  onBrandTertiary: "#1B4D43",

  // Status
  success: "#1E6B47",
  onSuccess: "#FFFFFF",
  warning: "#8A5A00",
  onWarning: "#FFFFFF",
  error: "#A61B1B",
  onError: "#FFFFFF",
  info: "#1F3A68",
  onInfo: "#FFFFFF",

  // Lines
  border: "#D3DEE7",
  borderStrong: "#13233F",
  divider: "#D3DEE7",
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
