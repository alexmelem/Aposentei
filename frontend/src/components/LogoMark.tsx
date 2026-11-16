import React from "react";
import Svg, { Path, Rect } from "react-native-svg";

// Marca do INSS Fácil: quadrado amarelo arredondado com sombra preta e "check".
// Cores fixas da marca (iguais em qualquer tema).
export const BRAND_YELLOW = "#FFC928";
export const BRAND_INK = "#111318";

export function LogoMark({ size = 72 }: { size?: number }) {
  return (
    <Svg width={size} height={size} viewBox="0 0 100 100" accessibilityLabel="Logo INSS Fácil">
      <Rect x={3} y={13} width={84} height={84} rx={24} fill={BRAND_INK} />
      <Rect x={11} y={5} width={84} height={84} rx={24} fill={BRAND_YELLOW} stroke={BRAND_INK} strokeWidth={5} />
      <Path d="M33 48 L46.5 61.5 L73 35" fill="none" stroke={BRAND_INK} strokeWidth={9.5} strokeLinecap="round" strokeLinejoin="round" />
    </Svg>
  );
}
