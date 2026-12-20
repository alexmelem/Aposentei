import { useRef, useState } from "react";
import { Linking, Pressable, StyleSheet, Text, View } from "react-native";
import { CameraView, useCameraPermissions } from "expo-camera";
import * as Haptics from "expo-haptics";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";

/** Leitor de código de barras pela câmera (EAN-13, EAN-8, UPC e QR), contínuo, com trava de 1,5 s para não ler o mesmo produto duas vezes. */
export function LeitorCodigo({ onLer, testID = "leitor" }: { onLer: (codigo: string) => void; testID?: string }) {
  const [perm, pedir] = useCameraPermissions();
  const [aberto, setAberto] = useState(false);
  const ult = useRef<{ c: string; t: number }>({ c: "", t: 0 });
  const ler = ({ data }: { data: string }) => {
    const agora = Date.now();
    if (!data || (data === ult.current.c && agora - ult.current.t < 1500) || agora - ult.current.t < 700) return;
    ult.current = { c: data, t: agora };
    Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success).catch(() => {});
    onLer(data.trim());
  };
  if (!aberto) {
    return (
      <Pressable testID={`${testID}-abrir`} onPress={() => setAberto(true)} style={s.btn} accessibilityRole="button">
        <MaterialCommunityIcons name="barcode-scan" size={22} color={colors.brandPrimary} />
        <Text style={s.btnT}>Ler código com a câmera</Text>
      </Pressable>
    );
  }
  if (!perm?.granted) {
    const bloqueada = perm && !perm.canAskAgain;
    return (
      <View style={s.aviso} testID={`${testID}-permissao`}>
        <Text style={s.t}>A câmera lê o código de barras dos produtos para vender e cadastrar mais rápido.</Text>
        <View style={s.row}>
          <Pressable testID={`${testID}-permitir`} onPress={() => (bloqueada ? Linking.openSettings() : pedir())} style={[s.btn, s.btnOn]} accessibilityRole="button">
            <Text style={[s.btnT, { color: colors.onBrandPrimary }]}>{bloqueada ? "Abrir configurações" : "Permitir câmera"}</Text>
          </Pressable>
          <Pressable onPress={() => setAberto(false)} style={s.btn} accessibilityRole="button"><Text style={s.btnT}>Agora não</Text></Pressable>
        </View>
        {perm && !perm.granted && perm.canAskAgain === false ? null : <Text style={s.p}>Sem câmera, use o campo de busca ou um leitor USB/Bluetooth.</Text>}
      </View>
    );
  }
  return (
    <View style={s.cam} testID={`${testID}-camera`}>
      <CameraView style={StyleSheet.absoluteFill} facing="back" onBarcodeScanned={ler}
        barcodeScannerSettings={{ barcodeTypes: ["ean13", "ean8", "upc_a", "upc_e", "qr", "code128"] }} />
      <View style={s.mira} pointerEvents="none" />
      <Pressable testID={`${testID}-fechar`} onPress={() => setAberto(false)} style={s.fechar} accessibilityLabel="Fechar câmera">
        <MaterialCommunityIcons name="chevron-up" size={26} color={colors.onBrandPrimary} />
      </Pressable>
    </View>
  );
}

const s = StyleSheet.create({
  btn: { minHeight: 48, flexDirection: "row", alignItems: "center", justifyContent: "center", gap: spacing.xs, paddingHorizontal: spacing.md, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.brandPrimary },
  btnOn: { backgroundColor: colors.brandPrimary },
  btnT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary },
  aviso: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary },
  row: { flexDirection: "row", gap: spacing.sm, flexWrap: "wrap" },
  t: { fontSize: fontSize.base, color: colors.onSurface, fontWeight: "700" },
  p: { fontSize: fontSize.sm, color: colors.muted },
  cam: { height: 180, borderRadius: radius.md, overflow: "hidden", backgroundColor: "#000" },
  mira: { position: "absolute", left: "12%", right: "12%", top: "42%", height: 2, backgroundColor: "#FF3B30" },
  fechar: { position: "absolute", right: 8, top: 8, width: 44, height: 44, borderRadius: 22, alignItems: "center", justifyContent: "center", backgroundColor: "rgba(0,0,0,0.5)" },
});
