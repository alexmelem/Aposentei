import { useEffect, useState } from "react";
import { Image, Pressable, StyleSheet, View } from "react-native";
import { colors, radius } from "@/src/theme";

export type Marca = { x: number; y: number; id: string; forte?: boolean };

/** Imagem de uma página com marcas por cima; com onToque, a pessoa toca para marcar (posição relativa de 0 a 1). */
export function PaginaMarcada({ uri, marcas, onToque, testID }: { uri: string; marcas: Marca[]; onToque?: (x: number, y: number) => void; testID?: string }) {
  const [larg, setLarg] = useState(0);
  const [ratio, setRatio] = useState(0.7);
  useEffect(() => { Image.getSize(uri, (w, h) => setRatio(w / h), () => setRatio(0.7)); }, [uri]);
  const alt = larg ? larg / ratio : 0;
  return (
    <View onLayout={(e) => setLarg(e.nativeEvent.layout.width)} style={s.box}>
      {alt ? (
        <Pressable testID={testID} disabled={!onToque} onPress={(e) => {
          const ne: any = e.nativeEvent;  // web (react-native-web): evento do DOM sem locationX; usa offsetX/offsetY
          const lx = ne.locationX ?? ne.offsetX, ly = ne.locationY ?? ne.offsetY;
          if (!onToque || !Number.isFinite(lx) || !Number.isFinite(ly)) return;
          onToque(Math.min(1, Math.max(0, lx / larg)), Math.min(1, Math.max(0, ly / alt)));
        }}>
          <Image source={{ uri }} style={{ width: larg, height: alt, borderRadius: radius.sm }} resizeMode="contain" />
          {marcas.map((m) => {
            const r = m.forte ? 14 : 8;
            return <View key={m.id} pointerEvents="none" testID={m.forte ? `${testID}-marca` : undefined}
              style={[s.dot, m.forte ? s.forte : s.fraca, { width: r * 2, height: r * 2, borderRadius: r, left: m.x * larg - r, top: m.y * alt - r }]} />;
          })}
        </Pressable>
      ) : null}
    </View>
  );
}

const s = StyleSheet.create({
  box: { width: "100%", maxWidth: "100%", alignSelf: "center", borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border, overflow: "hidden", backgroundColor: colors.surface },
  dot: { position: "absolute" },
  forte: { borderWidth: 3, borderColor: colors.error, backgroundColor: "transparent" },
  fraca: { borderWidth: 2, borderColor: colors.brandPrimary, backgroundColor: "transparent" },
});
