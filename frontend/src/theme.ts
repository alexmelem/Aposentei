// Design tokens for INSS Fácil. Light-only theme optimized for elderly / low-literacy users.
// Colors match /app/design_guidelines.json exactly.

import { useMemo } from "react";
import { Appearance, StyleSheet, useColorScheme } from "react-native";

export type ColorScheme = "light" | "dark";

const light = {
  // Surfaces
  surface: "#FFFFFF",
  onSurface: "#0A1929",
  surfaceSecondary: "#F0F4F8",
  onSurfaceSecondary: "#0A1929",
  surfaceTertiary: "#E0E8F0",
  onSurfaceTertiary: "#0A1929",
  surfaceInverse: "#0A1929",
  onSurfaceInverse: "#FFFFFF",
  muted: "#3B4D5C",

  // Brand (institutional green + navy)
  brand: "#0F4C25",
  onBrand: "#FFFFFF",
  brandPrimary: "#0F4C25",
  onBrandPrimary: "#FFFFFF",
  brandSecondary: "#0B3A5A",
  onBrandSecondary: "#FFFFFF",
  brandTertiary: "#E6F3EB",
  onBrandTertiary: "#0F4C25",

  // Status (AAA contrast)
  success: "#0B421E",
  onSuccess: "#FFFFFF",
  warning: "#704700",
  onWarning: "#FFFFFF",
  error: "#990000",
  onError: "#FFFFFF",
  info: "#0B3A5A",
  onInfo: "#FFFFFF",

  // Lines
  border: "#D1D9E0",
  borderStrong: "#0A1929",
  divider: "#D1D9E0",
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
