import { useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

type Ex = { kind: string; label: string; obrigatorio: boolean; essencial?: boolean; enviado: boolean };

/** Documento que falta não trava o serviço (só o essencial). O cliente aceita seguir sabendo que o resultado pode distorcer. */
export function SemDocsAceite({ slug, ex, aviso, aceito, onDone }: { slug: string; ex: Ex[]; aviso?: string; aceito?: boolean; onDone: () => void }) {
  const [marcado, setMarcado] = useState(false);
  const [busy, setBusy] = useState(false);
  const [erro, setErro] = useState("");
  const essenciais = ex.filter((d) => d.essencial && !d.enviado);
  const faltam = ex.filter((d) => d.obrigatorio && !d.essencial && !d.enviado);
  if (essenciais.length) {
    return (
      <View style={[s.card, { borderColor: colors.error }]} testID="semdocs-essencial">
        <Text style={s.t}>Documento essencial: {essenciais.map((d) => d.label).join(", ")}</Text>
        <Text style={s.small}>Este serviço lê e confere exatamente esse documento. Sem ele não há o que analisar; envie acima para continuar.</Text>
      </View>
    );
  }
  if (!faltam.length) return null;
  if (aceito) {
    return (
      <View style={s.card} testID="semdocs-aceito">
        <Text style={s.t}>Você escolheu seguir sem: {faltam.map((d) => d.label).join(", ")}</Text>
        <Text style={s.small}>{aviso}</Text>
      </View>
    );
  }
  const seguir = async () => {
    setBusy(true); setErro("");
    try { await api(`/servicos/${slug}/seguir-sem-docs`, { method: "POST", body: JSON.stringify({ aceito: true }) }); onDone(); }
    catch { setErro("Não foi possível registrar agora. Tente de novo."); }
    finally { setBusy(false); }
  };
  return (
    <View style={s.card} testID="semdocs-aceite">
      <Text style={s.t}>Não tem agora: {faltam.map((d) => d.label).join(", ")}?</Text>
      <Text style={s.small}>Você pode seguir sem esperar. {aviso}</Text>
      <Pressable testID="semdocs-marcar" onPress={() => setMarcado((m) => !m)} style={s.row} accessibilityRole="checkbox" accessibilityState={{ checked: marcado }}>
        <MaterialCommunityIcons name={marcado ? "checkbox-marked" : "checkbox-blank-outline"} size={26} color={colors.brandPrimary} />
        <Text style={[s.small, { flex: 1, color: colors.onSurface }]}>Entendi: sem esses documentos o resultado pode ficar distorcido e vou precisar comprovar depois.</Text>
      </Pressable>
      <Pressable testID="semdocs-seguir" disabled={!marcado || busy} onPress={seguir} style={[s.btn, (!marcado || busy) && { opacity: 0.5 }]} accessibilityRole="button">
        {busy ? <ActivityIndicator color={colors.brandPrimary} /> : <Text style={s.btnT}>Seguir sem os documentos</Text>}
      </Pressable>
      {erro ? <Text style={[s.small, { color: colors.error }]}>{erro}</Text> : null}
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.warning, backgroundColor: colors.surface },
  t: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  small: { fontSize: 16, color: colors.onSurface, lineHeight: 24 },
  row: { flexDirection: "row", gap: spacing.sm, alignItems: "center", minHeight: 48 },
  btn: { minHeight: 48, borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.md },
  btnT: { fontSize: fontSize.base, fontWeight: "800", color: colors.brandPrimary },
});
