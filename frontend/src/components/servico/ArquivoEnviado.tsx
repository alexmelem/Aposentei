import { useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";

/** Arquivo já enviado, mostrado dentro do serviço, com a lixeira (pede confirmação antes de excluir). */
export function ArquivoEnviado({ a, onExcluido, caminho, aviso }: { a: { doc_id: string; nome: string; em?: string | null }; onExcluido: (r?: any) => void; caminho?: string; aviso?: string }) {
  const [confirma, setConfirma] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const excluir = async () => {
    setBusy(true); setErr("");
    try { onExcluido(await api(caminho || `/documents/${a.doc_id}`, { method: "DELETE" })); }
    catch (e: any) { setErr(msgErro(e, "Não foi possível excluir agora. Tente de novo.")); setBusy(false); }
  };
  return (
    <View style={s.box} testID={`arq-${a.doc_id}`}>
      <View style={s.row}>
        <MaterialCommunityIcons name="paperclip" size={18} color={colors.muted} />
        <Text style={s.nome} numberOfLines={1}>{a.nome}{a.em ? ` · ${new Date(a.em).toLocaleDateString("pt-BR")}` : ""}</Text>
        {!confirma ? (
          <Pressable testID={`arq-excluir-${a.doc_id}`} onPress={() => setConfirma(true)} style={s.lixo} accessibilityRole="button" accessibilityLabel={`Excluir ${a.nome}`}>
            <MaterialCommunityIcons name="trash-can-outline" size={24} color={colors.error} />
          </Pressable>
        ) : null}
      </View>
      {confirma ? (
        <View style={{ gap: spacing.xs }}>
          <Text style={s.p}>{aviso || "Excluir este arquivo? Ele sai de Meus documentos e não entra mais nas próximas análises."}</Text>
          {err ? <Text style={[s.p, { color: colors.error }]}>{err}</Text> : null}
          <View style={s.row}>
            <Pressable testID={`arq-excluir-sim-${a.doc_id}`} onPress={excluir} disabled={busy} style={[s.btn, { backgroundColor: colors.error }]} accessibilityRole="button">
              {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnT}>Excluir</Text>}
            </Pressable>
            <Pressable testID={`arq-excluir-nao-${a.doc_id}`} onPress={() => { setConfirma(false); setErr(""); }} style={[s.btn, { backgroundColor: colors.surfaceTertiary }]} accessibilityRole="button">
              <Text style={[s.btnT, { color: colors.onSurface }]}>Cancelar</Text>
            </Pressable>
          </View>
        </View>
      ) : null}
    </View>
  );
}

const s = StyleSheet.create({
  box: { gap: spacing.xs, paddingVertical: 2 },
  row: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  nome: { flex: 1, fontSize: 15, color: colors.onSurface },
  lixo: { minWidth: 48, minHeight: 48, alignItems: "center", justifyContent: "center" },
  p: { fontSize: 15, lineHeight: 21, color: colors.onSurface },
  btn: { flex: 1, minHeight: 48, borderRadius: radius.md, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
});
