import { useCallback, useEffect, useState } from "react";
import { Pressable, Text, View } from "react-native";
import * as DocumentPicker from "expo-document-picker";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, spacing } from "@/src/theme";
import { API_URL, actHeaders, api, getToken } from "@/src/utils/api";
import { uploadForm } from "@/src/utils/upload";
import { msgErro } from "@/src/utils/erro";
import { BotaoAcao } from "@/src/components/BotaoAcao";
import { cs, money } from "./crm/estilo";

const br = (iso: string) => (iso ? `${iso.slice(8, 10)}/${iso.slice(5, 7)}/${iso.slice(0, 4)}` : "");

/** Conciliação bancária: importa o extrato (OFX ou CSV) e marca sozinho as contas pagas e recebidas; o que tiver dúvida fica para escolher. */
export function Conciliacao({ onMudou }: { onMudou: () => void }) {
  const [pend, setPend] = useState<any[]>([]);
  const [empresa, setEmpresa] = useState<string | null>(null);
  const [res, setRes] = useState<any>(null);
  const [busy, setBusy] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => api<any>("/office/gestao/extrato").then((r) => { setPend(r.pendentes); setEmpresa(r.empresa || null); }).catch(() => {}), []);
  useEffect(() => { load(); }, [load]);

  const importar = async () => {
    setErr(null);
    const a = await DocumentPicker.getDocumentAsync({ type: ["application/x-ofx", "text/csv", "text/plain", "application/octet-stream", "*/*"], copyToCacheDirectory: true });
    if (a.canceled || !a.assets?.[0]) return;
    const f = a.assets[0];
    setBusy("imp");
    try {
      const resp = await uploadForm(`${API_URL}/api/office/gestao/extrato`, { files: { file: { uri: f.uri, name: f.name, mimeType: f.mimeType || "text/plain" } },
        headers: { Authorization: `Bearer ${await getToken()}`, ...(await actHeaders()) } });
      const j = await resp.json().catch(() => ({}));
      if (!resp.ok) throw new Error(j?.detail?.texto || "Não consegui ler o extrato.");
      setRes(j); await load(); onMudou();
    } catch (e) { setErr(msgErro(e)); } finally { setBusy(""); }
  };
  const resolver = async (chave: string, corpo: any) => {
    setBusy(chave); setErr(null);
    try { await api("/office/gestao/extrato/resolver", { method: "POST", body: JSON.stringify({ chave, ...corpo }) }); await load(); onMudou(); }
    catch (e) { setErr(msgErro(e)); } finally { setBusy(""); }
  };

  return (
    <View style={[cs.card, { gap: spacing.sm }]} testID="conciliacao">
      <View style={cs.row}>
        <MaterialCommunityIcons name="bank-transfer" size={24} color={colors.brandPrimary} />
        <Text style={[cs.nome, { flex: 1 }]}>Conciliação bancária</Text>
      </View>
      <Text style={cs.p}>Importe o extrato do banco (OFX, o mais aceito pelos bancos, ou CSV). Quando o valor bate com uma única conta em aberto de vencimento próximo, ela é marcada como paga ou recebida na data do extrato. Importar de novo não repete nada.</Text>
      {empresa ? <Text style={[cs.p, { fontWeight: "700" }]} testID="conciliacao-empresa">Extrato da empresa ativa: {empresa}. Só as contas dela são baixadas.</Text> : null}
      <BotaoAcao testID="conciliacao-importar" icon="paperclip" title="Importar extrato do banco" loading={busy === "imp"} onPress={importar} />
      {err ? <Text style={cs.err} testID="conciliacao-erro">{err}</Text> : null}
      {res ? <Text style={[cs.p, { fontWeight: "700", textAlign: "center" }]} testID="conciliacao-resumo">
        {res.lidos} movimento(s) lido(s): {res.conciliados.length} marcado(s) sozinho(s), {res.duvidas.length} para escolher, {res.sem_par.length} sem conta{res.repetidos ? `, ${res.repetidos} já importado(s)` : ""}.
      </Text> : null}
      {res?.conciliados?.map((m: any) => (
        <Text key={m.chave} style={[cs.p, { color: colors.success }]}>✓ {br(m.data)} · {money(Math.abs(m.valor))} · {m.candidatos?.[0]?.descricao}</Text>
      ))}
      {pend.length ? <Text style={cs.label}>Para conferir ({pend.length})</Text> : null}
      {pend.map((m) => (
        <View key={m.chave} style={[cs.card, { gap: spacing.xs }]} testID={`conc-${m.chave}`}>
          <Text style={cs.nome}>{m.valor > 0 ? "Entrada" : "Saída"} de {money(Math.abs(m.valor))} em {br(m.data)}</Text>
          {m.descricao ? <Text style={cs.p}>{m.descricao}</Text> : null}
          {m.status === "duvida" ? <Text style={cs.label}>Qual conta é esta?</Text> : <Text style={cs.label}>Nenhuma conta em aberto com esse valor.</Text>}
          <View style={cs.chips}>
            {m.candidatos.map((c: any) => (
              <Pressable key={c.lanc_id} testID={`conc-${m.chave}-${c.lanc_id}`} disabled={!!busy} onPress={() => resolver(m.chave, { lanc_id: c.lanc_id })} style={cs.chip} accessibilityRole="button">
                <Text style={cs.chipT}>{c.descricao} · vence {br(c.vencimento)}</Text>
              </Pressable>
            ))}
            <Pressable testID={`conc-${m.chave}-lancar`} disabled={!!busy} onPress={() => resolver(m.chave, {})} style={cs.chip} accessibilityRole="button">
              <Text style={cs.chipT}>Lançar já {m.valor > 0 ? "recebida" : "paga"}</Text>
            </Pressable>
            <Pressable testID={`conc-${m.chave}-ignorar`} disabled={!!busy} onPress={() => resolver(m.chave, { ignorar: true })} style={cs.chip} accessibilityRole="button">
              <Text style={cs.chipT}>Ignorar</Text>
            </Pressable>
          </View>
        </View>
      ))}
    </View>
  );
}
