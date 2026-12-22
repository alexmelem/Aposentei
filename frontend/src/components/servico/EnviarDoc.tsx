import { useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from "react-native";
import * as DocumentPicker from "expo-document-picker";
import * as ImagePicker from "expo-image-picker";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { API_URL, getToken } from "@/src/utils/api";
import { aoTerminarLeitura, lerEmFundo } from "@/src/utils/leituras";
import { uploadForm } from "@/src/utils/upload";
import { FotoGuiada } from "./FotoGuiada";

export type EnvioCaso = { doc_id: string; kind: string; lido: boolean; vinculos: number };
type Arquivo = { uri: string; name: string; mimeType: string };
type Item = { id: string; nome: string; status: "fila" | "enviando" | "analisando" | "ok" | "erro"; erro?: string };
const STATUS: Record<Item["status"], string> = { fila: "Pendente", enviando: "Enviando…", analisando: "Analisando…", ok: "Analisado", erro: "Não analisado" };

/** Envio do documento na própria tela do serviço: foto ou PDF (vários de uma vez), lidos um por vez para não sobrecarregar.
 * Abaixo fica a lista do que foi enviado, com o estado de cada arquivo (pendente, analisando ou analisado).
 * Com `caso`, anexa ao caso (consumidor: Meus documentos; escritório: pasta do cliente) e o CNIS já volta lido. */
export function EnviarDoc({ kind, onSent, testID, caso }: { kind: string; onSent: (r?: EnvioCaso) => void | Promise<unknown>; testID: string; caso?: string }) {
  const [itens, setItens] = useState<Item[]>([]);
  const [cam, setCam] = useState(false);
  const ocupado = itens.some((i) => i.status === "fila" || i.status === "enviando" || i.status === "analisando");
  const marca = (id: string, x: Partial<Item>) => setItens((l) => l.map((i) => (i.id === id ? { ...i, ...x } : i)));

  const enviarUm = async (id: string, file: Arquivo) => {
    marca(id, { status: "enviando" });
    try {
      const t = await getToken();
      const alvo = caso ? `${API_URL}/api/casos/${encodeURIComponent(caso)}/documentos` : `${API_URL}/api/upload`;
      const up = await uploadForm(alvo, { fields: { kind }, files: { file }, headers: { Authorization: `Bearer ${t || ""}` } });
      if (!up.ok) {
        const j: any = await up.json().catch(() => ({}));
        throw new Error(typeof j?.detail?.texto === "string" ? j.detail.texto : "Não foi possível enviar.");
      }
      const d: any = await up.json();
      marca(id, { status: "analisando" });
      if (caso) {  // o servidor já guardou e leu (CNIS); a tela do serviço analisa os demais e só depois vem o próximo arquivo
        if (caso === "meu-caso" && !["cnis", "cadunico", "renda", "receitas", "residencia", "rg_cpf"].includes(kind)) await lerEmFundo(d.doc_id, file.name).catch(() => undefined);
        await onSent(d);
        if (kind === "cnis" && !d.lido) { marca(id, { status: "erro", erro: "Não conseguimos ler os vínculos. Envie o PDF baixado do Meu INSS (com remunerações)." }); return; }
        marca(id, d.aviso ? { status: "erro", erro: d.aviso } : { status: "ok" });  // ex.: CNIS de outra pessoa
        return;
      }
      await new Promise<void>((fim) => {  // a leitura segue em segundo plano; espera terminar antes do próximo
        const pare = aoTerminarLeitura((l) => { if (l.docId === d.doc_id) { pare(); fim(); } });
        lerEmFundo(d.doc_id, file.name).catch(() => { pare(); fim(); });
      });
      await onSent();
      marca(id, { status: "ok" });
    } catch (e: any) { marca(id, { status: "erro", erro: e?.message || "Não foi possível enviar. Tente de novo." }); }
  };

  const enviar = async (files: Arquivo[]) => {
    const novos = files.map((f, i) => ({ id: `${Date.now()}-${i}-${Math.random().toString(36).slice(2, 6)}`, nome: f.name, status: "fila" as const }));
    setItens((l) => [...l, ...novos]);
    for (const [i, f] of files.entries()) await enviarUm(novos[i].id, f);  // um por vez
  };
  const foto = async () => {
    const r = await ImagePicker.launchImageLibraryAsync({ mediaTypes: ["images"], quality: 0.7, allowsMultipleSelection: true, selectionLimit: 20 });
    if (!r.canceled && r.assets?.length) await enviar(r.assets.map((a, i) => ({ uri: a.uri, name: a.fileName || `foto_${i + 1}.jpg`, mimeType: a.mimeType || "image/jpeg" })));
  };
  const pdf = async () => {
    const r = await DocumentPicker.getDocumentAsync({ type: ["application/pdf", "image/*"], copyToCacheDirectory: true, multiple: true });
    if (!r.canceled && r.assets?.length) await enviar(r.assets.map((a) => ({ uri: a.uri, name: a.name || "documento.pdf", mimeType: a.mimeType || "application/pdf" })));
  };
  return (
    <View style={{ gap: 4 }}>
      <View style={s.row}>
        <Pressable testID={`${testID}-camera`} disabled={ocupado} onPress={() => setCam(true)} style={[s.mini, ocupado && s.off]} accessibilityRole="button"><Text style={s.miniT}>Câmera</Text></Pressable>
        <Pressable testID={`${testID}-foto`} disabled={ocupado} onPress={foto} style={[s.mini, ocupado && s.off]} accessibilityRole="button"><Text style={s.miniT}>Galeria</Text></Pressable>
        <Pressable testID={`${testID}-pdf`} disabled={ocupado} onPress={pdf} style={[s.mini, ocupado && s.off]} accessibilityRole="button"><Text style={s.miniT}>PDF</Text></Pressable>
      </View>
      <Text style={s.small}>Pode escolher vários arquivos de uma vez: o app lê um por vez.</Text>
      <FotoGuiada visible={cam} onClose={() => setCam(false)} onFoto={(f) => enviar([f])} titulo={kind === "cnis" ? "o CNIS" : kind === "ctps" ? "a página da carteira" : "o documento"} />
      {itens.length ? (
        <View style={s.lista} testID={`${testID}-lista`}>
          {itens.map((i, n) => (
            <View key={i.id} style={s.item} testID={`${testID}-item-${n + 1}`}>
              {i.status === "enviando" || i.status === "analisando" ? <ActivityIndicator size="small" color={colors.brandPrimary} />
                : <MaterialCommunityIcons name={i.status === "ok" ? "check-circle" : i.status === "erro" ? "alert-circle" : "clock-outline"} size={20} color={i.status === "ok" ? colors.success : i.status === "erro" ? colors.error : colors.muted} />}
              <View style={{ flex: 1 }}>
                <Text style={s.nome} numberOfLines={1}>{i.nome}</Text>
                {i.erro ? <Text style={[s.small, { color: colors.error }]}>{i.erro}</Text> : null}
              </View>
              <Text style={[s.st, i.status === "ok" && { color: colors.success }, i.status === "erro" && { color: colors.error }]} testID={`${testID}-status-${n + 1}`}>{STATUS[i.status]}</Text>
            </View>
          ))}
        </View>
      ) : null}
    </View>
  );
}

const s = StyleSheet.create({
  row: { flexDirection: "row", flexWrap: "wrap", alignItems: "center", gap: spacing.xs },
  mini: { minHeight: 44, paddingHorizontal: spacing.md, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  off: { opacity: 0.5 },
  miniT: { color: colors.onBrandPrimary, fontWeight: "800", fontSize: fontSize.sm },
  small: { fontSize: fontSize.sm, color: colors.muted },
  lista: { gap: 2, padding: spacing.xs, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  item: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 40 },
  nome: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  st: { fontSize: 12, fontWeight: "800", color: colors.muted },
});
