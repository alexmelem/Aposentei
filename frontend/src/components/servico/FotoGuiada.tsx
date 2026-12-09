import { useRef, useState } from "react";
import { ActivityIndicator, Linking, Modal, Platform, Pressable, StyleSheet, Text, View } from "react-native";
import { CameraView, useCameraPermissions } from "expo-camera";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";

type Foto = { uri: string; name: string; mimeType: string };

/** Câmera com moldura: a pessoa encaixa a folha inteira (CTPS, CNIS, PPP) dentro do quadro antes de fotografar. */
export function FotoGuiada({ visible, onClose, onFoto, titulo = "o documento" }: { visible: boolean; onClose: () => void; onFoto: (f: Foto) => void; titulo?: string }) {
  const [perm, pedir] = useCameraPermissions();
  const cam = useRef<CameraView>(null);
  const [busy, setBusy] = useState(false);
  const [erro, setErro] = useState("");
  const insets = useSafeAreaInsets();

  const tirar = async () => {
    if (!cam.current || busy) return;
    setBusy(true); setErro("");
    try {
      const p = await cam.current.takePictureAsync({ quality: 0.7 });
      if (p?.uri) { onClose(); onFoto({ uri: p.uri, name: "foto.jpg", mimeType: "image/jpeg" }); }
      else setErro("Não conseguimos tirar a foto. Tente de novo.");
    } catch { setErro("Não conseguimos tirar a foto. Tente de novo ou use a galeria."); } finally { setBusy(false); }
  };

  let corpo;
  if (!perm) corpo = <ActivityIndicator color={colors.onSurfaceInverse} />;
  else if (!perm.granted) {
    const bloqueada = !perm.canAskAgain;
    corpo = (
      <View style={s.aviso} testID="foto-guiada-permissao">
        <MaterialCommunityIcons name="camera-outline" size={48} color={colors.brandPrimary} />
        <Text style={s.avisoT}>Fotografar o documento</Text>
        <Text style={s.avisoS}>{bloqueada
          ? "A câmera está bloqueada para o app. Libere nas configurações do celular para fotografar com a moldura."
          : "Vamos abrir a câmera com uma moldura para você encaixar a folha inteira, sem cortes. Assim o app lê os dados certinho."}</Text>
        <Pressable testID={bloqueada ? "foto-guiada-config" : "foto-guiada-permitir"} accessibilityRole="button" style={s.btn}
          onPress={() => (bloqueada ? (Platform.OS === "web" ? onClose() : Linking.openSettings()) : pedir())}>
          <Text style={s.btnT}>{bloqueada ? (Platform.OS === "web" ? "Entendi (libere a câmera no navegador)" : "Abrir configurações") : "Permitir câmera"}</Text>
        </Pressable>
        <Pressable testID="foto-guiada-cancelar" accessibilityRole="button" style={s.btn2} onPress={onClose}><Text style={s.btn2T}>Agora não</Text></Pressable>
      </View>
    );
  } else {
    corpo = (
      <View style={{ flex: 1 }}>
        <CameraView ref={cam} style={StyleSheet.absoluteFill} facing="back" />
        <View style={[s.topo, { paddingTop: insets.top + spacing.sm }]} pointerEvents="box-none">
          <Pressable testID="foto-guiada-fechar" accessibilityRole="button" accessibilityLabel="Fechar câmera" onPress={onClose} style={s.fechar}>
            <MaterialCommunityIcons name="close" size={26} color={colors.onSurfaceInverse} />
          </Pressable>
          <Text style={s.dica}>Encaixe {titulo} dentro da moldura, sem cortar as bordas</Text>
        </View>
        <View style={s.moldWrap} pointerEvents="none">
          <View style={s.moldura} testID="foto-guiada-moldura">
            <View style={[s.canto, s.c1]} /><View style={[s.canto, s.c2]} /><View style={[s.canto, s.c3]} /><View style={[s.canto, s.c4]} />
          </View>
        </View>
        <View style={[s.base, { paddingBottom: insets.bottom + spacing.md }]}>
          <Text style={[s.dicaP, !!erro && s.erro]}>{erro || "Boa luz, sem reflexo e com as 4 pontas da folha aparecendo"}</Text>
          <Pressable testID="foto-guiada-tirar" accessibilityRole="button" accessibilityLabel="Tirar foto" onPress={tirar} style={s.disparo}>
            {busy ? <ActivityIndicator color={colors.brandPrimary} /> : <View style={s.disparoIn} />}
          </Pressable>
        </View>
      </View>
    );
  }
  return (
    <Modal visible={visible} animationType="slide" onRequestClose={onClose}>
      <View style={s.root} testID="foto-guiada">{corpo}</View>
    </Modal>
  );
}

const C = 28;
const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surfaceInverse, justifyContent: "center" },
  aviso: { margin: spacing.lg, padding: spacing.lg, gap: spacing.md, borderRadius: radius.lg, backgroundColor: colors.surface, alignItems: "center" },
  avisoT: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  avisoS: { fontSize: fontSize.base, color: colors.muted, textAlign: "center", lineHeight: 24 },
  btn: { alignSelf: "stretch", minHeight: 52, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { color: colors.onBrandPrimary, fontWeight: "800", fontSize: fontSize.base },
  btn2: { alignSelf: "stretch", minHeight: 48, alignItems: "center", justifyContent: "center" },
  btn2T: { color: colors.brandPrimary, fontWeight: "800", fontSize: fontSize.base },
  topo: { paddingHorizontal: spacing.md, gap: spacing.sm, alignItems: "center" },
  fechar: { alignSelf: "flex-start", width: 48, height: 48, borderRadius: 24, alignItems: "center", justifyContent: "center", backgroundColor: "rgba(0,0,0,0.45)" },
  dica: { color: colors.onSurfaceInverse, fontSize: fontSize.base, fontWeight: "800", textAlign: "center", backgroundColor: "rgba(0,0,0,0.45)", paddingHorizontal: spacing.md, paddingVertical: spacing.xs, borderRadius: radius.md },
  moldWrap: { flex: 1, alignItems: "center", justifyContent: "center", padding: spacing.lg },
  moldura: { width: "88%", maxWidth: 420, aspectRatio: 0.72, borderWidth: 2, borderColor: "rgba(255,255,255,0.7)", borderRadius: radius.md },
  canto: { position: "absolute", width: C, height: C, borderColor: colors.accent },
  c1: { top: -3, left: -3, borderTopWidth: 5, borderLeftWidth: 5, borderTopLeftRadius: radius.md },
  c2: { top: -3, right: -3, borderTopWidth: 5, borderRightWidth: 5, borderTopRightRadius: radius.md },
  c3: { bottom: -3, left: -3, borderBottomWidth: 5, borderLeftWidth: 5, borderBottomLeftRadius: radius.md },
  c4: { bottom: -3, right: -3, borderBottomWidth: 5, borderRightWidth: 5, borderBottomRightRadius: radius.md },
  base: { alignItems: "center", gap: spacing.sm, paddingTop: spacing.sm },
  dicaP: { color: colors.onSurfaceInverse, fontSize: fontSize.sm, textAlign: "center", paddingHorizontal: spacing.lg },
  erro: { fontWeight: "800", backgroundColor: colors.error, paddingVertical: spacing.xs, borderRadius: radius.md, overflow: "hidden" },
  disparo: { width: 76, height: 76, borderRadius: 38, borderWidth: 4, borderColor: colors.onSurfaceInverse, alignItems: "center", justifyContent: "center" },
  disparoIn: { width: 58, height: 58, borderRadius: 29, backgroundColor: colors.onSurfaceInverse },
});
