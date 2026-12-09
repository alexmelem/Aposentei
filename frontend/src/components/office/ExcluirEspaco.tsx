import { useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, TextInput, View , Alert, Platform } from "react-native";
import { router } from "expo-router";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

/** Excluir o espaço criado (só o proprietário). Pede para digitar EXCLUIR. */
export function ExcluirEspaco({ officeId }: { officeId: string }) {
  const [aberto, setAberto] = useState(false);
  const [txt, setTxt] = useState("");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");
  const excluir = async () => {
    setBusy(true); setMsg("");
    try {
      await api("/office/excluir", { method: "POST", body: JSON.stringify({ confirmar: txt }), headers: { "X-Office-Id": officeId } });
      if (Platform.OS === "web") window.alert("Espaço excluído."); else Alert.alert("Pronto", "Espaço excluído.");
      router.replace("/(tabs)/profile" as any);
    } catch (e: any) {
      const m = String(e?.message || "");
      setMsg(m === "cancele_a_assinatura" ? "Cancele a assinatura deste espaço antes de excluir." : m === "confirmacao_invalida" ? "Digite EXCLUIR para confirmar." : "Não foi possível excluir agora.");
    } finally { setBusy(false); }
  };
  return (
    <View style={s.card} testID="espaco-excluir">
      {!aberto ? (
        <Pressable testID="espaco-excluir-abrir" onPress={() => setAberto(true)} style={s.link} accessibilityRole="button">
          <Text style={s.linkT}>Excluir este espaço</Text>
        </Pressable>
      ) : (<>
        <Text style={s.t}>Excluir este espaço?</Text>
        <Text style={s.p}>A equipe perde o acesso e os clientes e serviços deste espaço deixam de aparecer. Digite EXCLUIR para confirmar.</Text>
        <TextInput testID="espaco-excluir-txt" value={txt} onChangeText={setTxt} autoCapitalize="characters" style={s.input} accessibilityLabel="Digite EXCLUIR" />
        <View style={{ flexDirection: "row", gap: spacing.sm, flexWrap: "wrap" }}>
          <Pressable testID="espaco-excluir-cancelar" onPress={() => { setAberto(false); setTxt(""); setMsg(""); }} style={s.btn2} accessibilityRole="button"><Text style={s.btn2T}>Cancelar</Text></Pressable>
          <Pressable testID="espaco-excluir-confirmar" disabled={busy || txt.trim().toUpperCase() !== "EXCLUIR"} onPress={excluir} style={[s.btn, (busy || txt.trim().toUpperCase() !== "EXCLUIR") && { opacity: 0.5 }]} accessibilityRole="button">
            {busy ? <ActivityIndicator color={colors.onError} /> : <Text style={s.btnT}>Excluir de vez</Text>}
          </Pressable>
        </View>
      </>)}
      {msg ? <Text style={[s.p, { color: colors.error }]}>{msg}</Text> : null}
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface, marginTop: spacing.lg },
  t: { fontSize: fontSize.base, fontWeight: "800", color: colors.error },
  p: { fontSize: 16, lineHeight: 24, color: colors.onSurface },
  input: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, paddingHorizontal: spacing.md, fontSize: fontSize.base, color: colors.onSurface },
  link: { minHeight: 44, justifyContent: "center" },
  linkT: { fontSize: 16, fontWeight: "700", color: colors.error, textDecorationLine: "underline" },
  btn: { minHeight: 48, paddingHorizontal: spacing.md, borderRadius: radius.md, backgroundColor: colors.error, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: 16, fontWeight: "800", color: colors.onError },
  btn2: { minHeight: 48, paddingHorizontal: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, alignItems: "center", justifyContent: "center" },
  btn2T: { fontSize: 16, fontWeight: "700", color: colors.onSurface },
});
