import { useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import * as DocumentPicker from "expo-document-picker";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { API_URL, actHeaders, getToken } from "@/src/utils/api";
import { uploadForm } from "@/src/utils/upload";
import { msgErro } from "@/src/utils/erro";

const COR: Record<string, string> = { favoravel: colors.success, alerta: colors.warning, desfavoravel: colors.error, info: colors.muted };
const ROT: Record<string, string> = { favoravel: "A favor", alerta: "Atenção", desfavoravel: "Contra", info: "Informação" };

/** Escritório e contabilidade: conferência técnica do PPP (GFIP, EPI, CA, responsável) com precedentes e carta à empresa. */
export function ConferenciaPpp({ caseId, testID }: { caseId?: string; testID: string }) {
  const [nome, setNome] = useState("");
  const [r, setR] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [verCarta, setVerCarta] = useState(false);
  const enviar = async () => {
    const p = await DocumentPicker.getDocumentAsync({ type: ["application/pdf", "image/*"], copyToCacheDirectory: true });
    if (p.canceled || !p.assets?.[0]) return;
    const a = p.assets[0];
    setBusy(true); setErr(""); setR(null);
    try {
      const resp = await uploadForm(`${API_URL}/api/office/ppp/conferir`, { fields: { trabalhador: nome, case_id: caseId || "" },
        files: { file: { uri: a.uri, name: a.name, mimeType: a.mimeType || (a.name?.toLowerCase().endsWith(".pdf") ? "application/pdf" : "image/jpeg") } },
        headers: { Authorization: `Bearer ${await getToken()}`, ...(await actHeaders()) } });
      const j = await resp.json().catch(() => null);
      if (!resp.ok) throw new Error(j?.detail && typeof j.detail === "object" ? JSON.stringify(j.detail) : String(j?.detail || `HTTP ${resp.status}`));
      setR(j);
    } catch (e: any) { setErr(msgErro(e, "Não foi possível conferir o PPP agora.")); }
    finally { setBusy(false); }
  };
  return (
    <View style={s.card} testID={testID}>
      <Text style={s.t}>Conferência técnica do PPP</Text>
      <Text style={s.small}>GFIP, EPI eficaz, validade do CA na base oficial do Ministério do Trabalho, EPI adequado ao agente, responsável técnico, assinatura e descrição das atividades, com os precedentes sobre tempo especial.</Text>
      <TextInput testID={`${testID}-nome`} value={nome} onChangeText={setNome} placeholder="Nome do trabalhador (para a carta)" placeholderTextColor={colors.muted} style={s.input} />
      <Pressable testID={`${testID}-enviar`} onPress={enviar} disabled={busy} style={s.btn} accessibilityRole="button">
        {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnT}>Enviar o PPP e conferir</Text>}
      </Pressable>
      {busy ? <Text style={s.small}>Lendo o PPP e consultando os CAs. Pode levar até um minuto.</Text> : null}
      {err ? <Text style={[s.small, { color: colors.error }]} testID={`${testID}-erro`}>{err}</Text> : null}
      {r ? (
        <View style={{ gap: spacing.sm }} testID={`${testID}-resultado`}>
          {r.consumo ? <Text style={s.small} testID={`${testID}-consumo`}>{r.consumo.status === "isento" ? "Sem consumo de crédito." : r.consumo.repetido ? "Mesmo arquivo: nenhum crédito novo." : `${r.consumo.creditos ?? ""} crédito(s) consumido(s).`}</Text> : null}
          {r.periodos.map((p: any, i: number) => (
            <View key={i} style={s.item}>
              <Text style={s.rt}>{p.periodo}</Text>
              {p.itens.map((x: any, j: number) => <Text key={j} style={s.p}><Text style={{ color: COR[x.tipo], fontWeight: "800" }}>{ROT[x.tipo]}: </Text>{x.texto}</Text>)}
            </View>
          ))}
          {r.gerais.map((g: string, i: number) => <Text key={i} style={[s.p, { color: colors.warning }]}>• {g}</Text>)}
          {r.precedentes.length ? <Text style={s.rt}>Precedentes ligados aos pontos</Text> : null}
          {r.precedentes.map((x: any) => <Text key={x.id} style={s.small}><Text style={{ fontWeight: "800", color: colors.onSurface }}>{x.nome}: </Text>{x.texto}</Text>)}
          <Pressable testID={`${testID}-carta`} onPress={() => setVerCarta(!verCarta)} style={s.btnO}><Text style={s.btnOT}>{verCarta ? "Fechar a carta" : "Ver a carta à empresa pedindo o PPP corrigido"}</Text></Pressable>
          {verCarta ? <View style={s.item} testID={`${testID}-carta-texto`}>{r.carta.map((x: string, i: number) => <Text key={i} selectable style={s.p}>{x}</Text>)}</View> : null}
        </View>
      ) : null}
    </View>
  );
}

const s = StyleSheet.create({
  card: { backgroundColor: colors.surface, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, padding: spacing.md, gap: spacing.sm },
  t: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  small: { fontSize: 14, lineHeight: 20, color: colors.muted },
  p: { fontSize: 15, lineHeight: 22, color: colors.onSurface },
  rt: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  input: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, paddingHorizontal: spacing.sm, fontSize: fontSize.base, color: colors.onSurface },
  btn: { minHeight: 52, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
  btnO: { minHeight: 48, borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.sm },
  btnOT: { fontSize: 15, fontWeight: "700", color: colors.brandPrimary, textAlign: "center" },
  item: { borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, padding: spacing.sm, gap: 4 },
});
