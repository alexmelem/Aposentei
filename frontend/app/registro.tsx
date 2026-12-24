import { useCallback, useState } from "react";
import { Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useFocusEffect } from "expo-router";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { RegistroForm, registroErro } from "@/src/components/office/RegistroForm";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

const ESTADO: Record<string, string> = { declarado: "Registro declarado", em_contestacao: "Em contestação", vencido: "Vencido: confirme de novo", recusado: "Recusado: fale com o suporte" };

/** Registro profissional declarado (Regra 05): declarar, reconfirmar a cada 12 meses e remover; o texto aceito fica disponível. */
export default function RegistroScreen() {
  const [d, setD] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const load = useCallback(() => { api<any>("/registro").then(setD).catch(() => {}); }, []);
  useFocusEffect(load);

  const salvar = async (r: any) => {
    setBusy(true); setErro(null); setMsg(null);
    try { await api("/registro", { method: "POST", body: JSON.stringify(r) }); setMsg("Declaração salva."); load(); }
    catch (e: any) { setErro(registroErro(String(e?.message)) || "Não foi possível salvar."); } finally { setBusy(false); }
  };
  const acao = async (tipo: string, a: "reconfirmar" | "remover") => {
    setBusy(true);
    await api(`/registro/${tipo}/${a}`, { method: "POST" }).catch(() => {});
    setBusy(false); setMsg(a === "remover" ? "Declaração removida. O histórico fica guardado." : "Declaração confirmada por mais 12 meses."); load();
  };

  return (
    <View style={s.root}>
      <ScreenHeader title="Registro profissional" />
      <ScrollView contentContainerStyle={s.scroll}>
        {(d?.registros || []).map((r: any) => (
          <View key={r.reg_id} style={s.card} testID={`registro-${r.tipo}`}>
            <Text style={s.h}>{r.tipo} {r.numero}/{r.uf}</Text>
            <Text style={s.small}>{ESTADO[r.estado] || r.estado} · aceito em {new Date(r.aceito_em).toLocaleDateString("pt-BR")} · versão {r.versao_texto}</Text>
            <Text style={s.small}>Texto aceito: {r.texto_aceito}</Text>
            <View style={s.row}>
              {r.estado === "declarado" || r.estado === "vencido" ? <Pressable testID={`registro-reconfirmar-${r.tipo}`} onPress={() => acao(r.tipo, "reconfirmar")} disabled={busy} style={s.ghost}><Text style={s.ghostT}>Confirmar de novo</Text></Pressable> : null}
              {r.estado !== "recusado" ? <Pressable testID={`registro-remover-${r.tipo}`} onPress={() => acao(r.tipo, "remover")} disabled={busy} style={s.ghost}><Text style={s.ghostT}>Remover</Text></Pressable> : null}
            </View>
          </View>
        ))}
        {msg ? <Text style={[s.small, { color: colors.success, fontWeight: "700" }]} testID="registro-msg">{msg}</Text> : null}
        <RegistroForm onSalvar={salvar} busy={busy} erro={erro} />
      </ScrollView>
    </View>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  scroll: { padding: spacing.lg, gap: spacing.md, width: "100%", maxWidth: "100%", alignSelf: "center" },
  card: { padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary, gap: spacing.xs },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  small: { fontSize: fontSize.sm, lineHeight: 22, color: colors.muted },
  row: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  ghost: { minHeight: 48, paddingHorizontal: spacing.md, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.onSurface, alignItems: "center", justifyContent: "center" },
  ghostT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
});
