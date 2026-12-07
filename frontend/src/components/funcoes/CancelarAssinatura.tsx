import { useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

/** Cancelar a assinatura em duas etapas (confirmação e motivo opcional); o acesso segue até o fim do período pago. */
export function CancelarAssinatura({ url, acessoAte, onDone, id }: { url: string; acessoAte?: string | null; onDone: () => void; id: string }) {
  const [aberto, setAberto] = useState(false);
  const [motivo, setMotivo] = useState("");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const cancelar = async () => {
    setBusy(true); setMsg(null);
    try { const r = await api<any>(url, { method: "POST", body: JSON.stringify({ motivo: motivo.trim() }) }); setMsg({ ok: true, t: r.texto }); setAberto(false); setTimeout(onDone, 2000); }
    catch (e: any) { let t = "Não foi possível cancelar agora."; try { t = JSON.parse(e.message).texto || t; } catch {} setMsg({ ok: false, t }); }
    finally { setBusy(false); }
  };
  return (
    <View style={{ gap: spacing.xs }}>
      {!aberto ? (
        <Pressable testID={`${id}-cancelar`} onPress={() => setAberto(true)} style={s.link} accessibilityRole="button"><Text style={s.linkT}>Cancelar assinatura</Text></Pressable>
      ) : (
        <View style={s.box} testID={`${id}-cancelar-confirmar`}>
          <Text style={s.t}>Cancelar a assinatura?</Text>
          <Text style={s.p}>Nada mais será cobrado.{acessoAte ? ` Você continua com acesso até ${new Date(acessoAte).toLocaleDateString("pt-BR")}.` : ""} Depois disso, os serviços voltam a ser pagos à parte.</Text>
          <TextInput testID={`${id}-cancelar-motivo`} value={motivo} onChangeText={setMotivo} maxLength={500} multiline placeholder="Conte o motivo (opcional), para melhorarmos" placeholderTextColor={colors.muted} style={s.input} />
          <View style={s.row}>
            <Pressable testID={`${id}-cancelar-sim`} disabled={busy} onPress={cancelar} style={s.btnD} accessibilityRole="button">
              {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnDT}>Confirmar cancelamento</Text>}
            </Pressable>
            <Pressable testID={`${id}-cancelar-nao`} onPress={() => setAberto(false)} style={s.btnO} accessibilityRole="button"><Text style={s.btnOT}>Manter assinatura</Text></Pressable>
          </View>
        </View>
      )}
      {msg ? <Text style={[s.p, { color: msg.ok ? colors.success : colors.error, fontWeight: "700" }]} testID={`${id}-cancelar-msg`}>{msg.t}</Text> : null}
    </View>
  );
}

const s = StyleSheet.create({
  box: { gap: spacing.sm, padding: spacing.sm, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.error, backgroundColor: colors.surfaceSecondary },
  t: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  row: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  input: { borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, padding: spacing.sm, minHeight: 60, color: colors.onSurface, fontSize: fontSize.sm, textAlignVertical: "top" },
  link: { minHeight: 44, justifyContent: "center", alignSelf: "flex-start" },
  linkT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.error, textDecorationLine: "underline" },
  btnD: { flex: 1, minWidth: 160, minHeight: 48, borderRadius: radius.md, backgroundColor: colors.error, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.sm },
  btnDT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onBrandPrimary },
  btnO: { flex: 1, minWidth: 140, minHeight: 48, borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnOT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.brandPrimary },
});
