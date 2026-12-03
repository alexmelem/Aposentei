import { useCallback, useEffect, useState } from "react";
import { Linking, Pressable, StyleSheet, Text, View } from "react-native";
import * as DocumentPicker from "expo-document-picker";
import * as ImagePicker from "expo-image-picker";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api, API_URL, getToken } from "@/src/utils/api";
import { uploadForm } from "@/src/utils/upload";
import { PrimaryButton } from "./PrimaryButton";

type P = { proc_id: string; tipo_label?: string; signature?: { metodo?: string }; selfie_needed?: boolean; selfie_at?: string | null; status: "aguardando_assinatura" | "assinada"; lawyer_name?: string; created_at: string; signed_at?: string };

const DOCS: [string, string][] = [["procuracao", "Procuração"], ["termo_representacao", "Termo de representação"], ["declaracao_acumulacao", "Declaração de acumulação"], ["autodeclaracao_rural", "Autodeclaração rural"], ["declaracao_residencia", "Declaração de residência"], ["declaracao_pcd", "Declaração de deficiência"], ["contrato_honorarios", "Contrato de honorários"]];

/** Procuração advogado ↔ cliente. Cliente: baixa, assina no gov.br e envia. Advogado (clientId): gera e acompanha. */
export function ProcuracaoCard({ clientId }: { clientId?: string }) {
  const [rows, setRows] = useState<P[] | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const lawyer = !!clientId;
  const load = useCallback(() => { api<P[]>(`/procuracoes${clientId ? `?client_id=${clientId}` : ""}`).then(setRows).catch(() => setRows([])); }, [clientId]);
  useEffect(load, [load]);
  const open = async (p: P, signed = false) => { const t = await getToken(); Linking.openURL(`${API_URL}/api/procuracoes/${p.proc_id}/pdf?signed=${signed ? 1 : 0}&token=${encodeURIComponent(t || "")}`); };
  const [tipo, setTipo] = useState("procuracao");
  const [shut, setShut] = useState(!!clientId);
  const gen = async () => {
    setBusy("gen"); setMsg(null);
    try { const r: any = await api(`/lawyer/clients/${clientId}/documentos`, { method: "POST", body: JSON.stringify({ tipo }) }); setMsg({ ok: true, t: r.incompleto ? "Documento enviado ao cliente. Atenção: a IA marcou [COMPLETAR] onde faltam dados." : "Documento enviado ao cliente para assinar." }); load(); }
    catch (e: any) { setMsg({ ok: false, t: String(e?.message || "").includes("sem_cpf") ? "O cliente ainda não informou o CPF." : "Não foi possível gerar o documento." }); }
    finally { setBusy(null); }
  };
  const send = async (p: P) => {
    setMsg(null);
    const r = await DocumentPicker.getDocumentAsync({ type: "application/pdf", copyToCacheDirectory: true });
    if (r.canceled || !r.assets?.[0]) return;
    setBusy(p.proc_id);
    try {
      const t = await getToken();
      const a = r.assets[0];
      const up = await uploadForm(`${API_URL}/api/procuracoes/${p.proc_id}/assinada`, { files: { file: { uri: a.uri, name: a.name || "procuracao.pdf", mimeType: "application/pdf" } }, headers: { Authorization: `Bearer ${t || ""}` } });
      if (up.ok) { setMsg({ ok: true, t: "Assinatura gov.br conferida. Documento assinado!" }); load(); return; }
      const j = await up.json().catch(() => ({}));
      const d = String(j.detail || "");
      setMsg({ ok: false, t: d === "sem_assinatura" ? "Esse PDF não tem assinatura. Assine no site do gov.br e envie o arquivo assinado." : d === "assinatura_nao_govbr" ? "A assinatura não é do gov.br. Use o assinador gov.br." : "Não conseguimos conferir a assinatura. Envie o PDF baixado do assinador gov.br." });
    } catch { setMsg({ ok: false, t: "Não foi possível enviar agora." }); } finally { setBusy(null); }
  };
  const [camBlocked, setCamBlocked] = useState(false);
  const selfie = async (p: P) => {
    setMsg(null);
    const cur = await ImagePicker.getCameraPermissionsAsync();
    let ok = cur.granted;
    if (!ok && cur.canAskAgain) ok = (await ImagePicker.requestCameraPermissionsAsync()).granted;
    if (!ok) { setCamBlocked(true); return setMsg({ ok: false, t: "Precisamos da câmera para a foto do seu rosto." }); }
    const r = await ImagePicker.launchCameraAsync({ cameraType: ImagePicker.CameraType.front, quality: 0.7 });
    if (r.canceled || !r.assets?.[0]) return;
    setBusy(`s${p.proc_id}`);
    try {
      const t = await getToken();
      const a = r.assets[0];
      const up = await uploadForm(`${API_URL}/api/procuracoes/${p.proc_id}/selfie`, { files: { photo: { uri: a.uri, name: "selfie.jpg", mimeType: a.mimeType || "image/jpeg" } }, headers: { Authorization: `Bearer ${t || ""}` } });
      if (up.ok) { setMsg({ ok: true, t: "Foto conferida. Agora você já pode assinar." }); load(); return; }
      const j = await up.json().catch(() => ({}));
      setMsg({ ok: false, t: up.status === 422 ? `A foto não ficou boa: ${j.detail || "tire outra, de frente e com boa luz."}` : "Não foi possível enviar a foto agora. Tente de novo." });
    } catch { setMsg({ ok: false, t: "Não foi possível enviar a foto agora." }); } finally { setBusy(null); }
  };
  if (!rows || (!lawyer && !rows.length)) return null;
  return (
    <View style={styles.card} testID="procuracao-card">
      <Pressable testID="procuracao-toggle" onPress={() => setShut(!shut)} accessibilityRole="button" style={{ minHeight: 44, justifyContent: "center" }}>
        <Text style={styles.h}>Documentos para assinar ({rows.length}) {shut ? "▸" : "▾"}</Text>
      </Pressable>
      {shut ? null : (<>
      {lawyer ? (<>
        <View style={styles.wrap}>
          {DOCS.map(([k, l]) => (
            <Pressable key={k} testID={`doc-tipo-${k}`} onPress={() => setTipo(k)} style={[styles.chip, tipo === k && styles.chipOn]} accessibilityRole="radio" accessibilityState={{ selected: tipo === k }}>
              <Text style={[styles.chipT, tipo === k && { color: colors.onBrandPrimary }]}>{l}</Text>
            </Pressable>
          ))}
        </View>
        <PrimaryButton testID="procuracao-gen" title="Gerar com IA e enviar para assinar" variant="outline" loading={busy === "gen"} onPress={gen} />
      </>) : null}
      {rows.map((p) => (
        <View key={p.proc_id} style={{ gap: spacing.xs }} testID={`procuracao-${p.proc_id}`}>
          <Text style={styles.t}>{p.tipo_label || "Procuração"}: {p.status === "assinada" ? (p.signature?.metodo === "autentique" ? "assinada pelo Autentique" : "assinada pelo gov.br") : "aguardando assinatura do cliente"}{p.lawyer_name && !lawyer ? ` · ${p.lawyer_name}` : ""}</Text>
          {!lawyer && p.status !== "assinada" && p.selfie_needed && !p.selfie_at ? (<>
            <Text style={styles.small}>Para assinar a {(p.tipo_label || "procuração").toLowerCase()}, primeiro tire uma foto do seu rosto (de frente, com boa luz). A data, a hora e o IP ficam registrados.</Text>
            <PrimaryButton testID={`procuracao-download-${p.proc_id}`} title="Ler o documento" variant="outline" onPress={() => open(p)} />
            <PrimaryButton testID={`procuracao-selfie-${p.proc_id}`} title="Tirar a foto do rosto" loading={busy === `s${p.proc_id}`} onPress={() => selfie(p)} />
            {camBlocked ? <PrimaryButton testID="procuracao-cam-settings" title="Abrir configurações" variant="outline" onPress={() => Linking.openSettings()} /> : null}
          </>) : !lawyer && p.status !== "assinada" ? (<>
            <Text style={styles.small}>1. Baixe o PDF. 2. Abra o assinador gov.br e assine com a sua conta gov.br (nível prata ou ouro). 3. Envie aqui o PDF assinado.</Text>
            <PrimaryButton testID={`procuracao-download-${p.proc_id}`} title="Baixar documento" variant="outline" onPress={() => open(p)} />
            <PrimaryButton testID={`procuracao-govbr-${p.proc_id}`} title="Abrir assinador gov.br" variant="outline" onPress={() => Linking.openURL("https://assinador.iti.br")} />
            <PrimaryButton testID={`procuracao-upload-${p.proc_id}`} title="Enviar PDF assinado" loading={busy === p.proc_id} onPress={() => send(p)} />
            <Text style={styles.small}>Ou, se preferir, assine pelo Autentique (com selfie e documento, sem certificado do governo):</Text>
            <PrimaryButton testID={`procuracao-autentique-${p.proc_id}`} title="Assinar pelo Autentique" variant="outline" loading={busy === `a${p.proc_id}`} onPress={async () => {
              setBusy(`a${p.proc_id}`); setMsg(null);
              try { const r: any = await api(`/procuracoes/${p.proc_id}/autentique`, { method: "POST" }); if (r.link) { Linking.openURL(r.link); setMsg({ ok: true, t: "Depois de assinar no Autentique, o documento aparece aqui como assinado." }); } else setMsg({ ok: false, t: "Não foi possível abrir o Autentique. Use a assinatura gov.br." }); }
              catch { setMsg({ ok: false, t: "O Autentique não está disponível agora. Use a assinatura gov.br." }); } finally { setBusy(null); }
            }} />
          </>) : <PrimaryButton testID={`procuracao-open-${p.proc_id}`} title={p.status === "assinada" ? "Ver documento assinado" : "Ver documento"} variant="outline" onPress={() => open(p, p.status === "assinada")} />}
        </View>
      ))}
      </>)}
      {msg ? <Text style={[styles.small, { color: msg.ok ? colors.success : colors.error, fontWeight: "700" }]} testID="procuracao-msg">{msg.t}</Text> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  card: { gap: spacing.xs, padding: spacing.md, margin: spacing.sm, borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary, backgroundColor: colors.surface },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, color: colors.onSurface, fontWeight: "700" },
  wrap: { flexDirection: "row", flexWrap: "wrap", gap: spacing.xs },
  chip: { minHeight: 44, paddingHorizontal: spacing.sm, borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary, justifyContent: "center" },
  chipOn: { backgroundColor: colors.brandPrimary },
  chipT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary },
  small: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 21 },
});
