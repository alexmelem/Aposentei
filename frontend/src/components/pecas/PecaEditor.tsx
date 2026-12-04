import { useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

type Sec = { titulo: string; paragrafos: string[] };

/** Advogado edita a minuta (seção por seção) e grava nova versão; com caso compartilhado, devolve a versão final ao cliente. */
export function PecaEditor({ peca, transfId, onDone, cliente, testID = "editor" }: { peca: any; transfId?: string | null; onDone: (msg: string) => void; cliente?: boolean; testID?: string }) {
  // cliente: peça guiada — ele controla o texto; a IA só sugere a seção que ele pedir, seguindo a orientação dele
  const [ori, setOri] = useState<Record<number, string>>({});
  const [sug, setSug] = useState<number | null>(null);
  const sugerir = async (i: number) => {
    setSug(i); setMsg(null);
    try { const r = await api<any>(`/pecas/${peca.peca_id}/sugerir`, { method: "POST", body: JSON.stringify({ indice: i, texto: secs[i].paragrafos[0], orientacao: ori[i] || "" }) }); set(i, r.paragrafos.join("\n\n")); }
    catch (e: any) { setMsg({ ok: false, t: String(e?.message || "").includes("G6") ? "A sugestão tinha promessa, julgado ou norma fora da base e foi descartada. Peça de novo." : "A IA não respondeu agora. Tente de novo." }); } finally { setSug(null); }
  };
  const [secs, setSecs] = useState<Sec[]>(peca.secoes.map((x: Sec) => ({ titulo: x.titulo, paragrafos: [x.paragrafos.join("\n\n")] })));
  const [pend, setPend] = useState<string>((peca.pendencias || []).join("\n"));
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const set = (i: number, v: string) => setSecs((xs) => xs.map((x, j) => (j === i ? { ...x, paragrafos: [v] } : x)));
  const salvar = async () => {
    setBusy(true); setMsg(null);
    try {
      const body = { secoes: secs.map((x) => ({ titulo: x.titulo, paragrafos: x.paragrafos[0].split(/\n{2,}/) })), pendencias: pend.split("\n"), transf_id: transfId || null, enviar_cliente: true };
      if (cliente) { await api(`/pecas/${peca.peca_id}/editar`, { method: "POST", body: JSON.stringify(body) }); onDone("Sua versão foi salva."); return; }
      const r = await api<any>(`/office/pecas/${peca.peca_id}/revisar`, { method: "POST", body: JSON.stringify(body) });
      onDone(r.enviada_ao_cliente ? "Versão final enviada ao cliente." : "Nova versão gravada no caso.");
    } catch (e: any) {
      const m = String(e?.message || "");
      const tr = m.includes("G6") ? (JSON.parse(m).trechos || []).map((x: any) => `${x.motivo}: “${x.trecho}”`).join("; ") : "";
      setMsg({ ok: false, t: tr ? `Retire antes de salvar (${tr}).` : "Não foi possível gravar a revisão." });
    } finally { setBusy(false); }
  };
  return (
    <View style={s.card} testID={testID}>
      <Text style={s.h}>{cliente ? "Você decide o texto" : "Revisar a minuta"}</Text>
      {cliente ? <Text style={s.small}>Edite cada parte do seu jeito. Se quiser, diga o que a IA deve mudar e toque em “Sugestão da IA”. A sugestão só fica se você salvar.</Text> : null}
      {secs.map((x, i) => (
        <View key={`${x.titulo}-${i}`} style={{ gap: 4 }}>
          <Text style={s.t}>{x.titulo}</Text>
          <TextInput testID={`${testID}-sec-${i}`} value={x.paragrafos[0]} onChangeText={(v) => set(i, v)} multiline style={s.input} />
          {cliente ? (
            <View style={{ gap: spacing.xs }}>
              <TextInput testID={`${testID}-ori-${i}`} value={ori[i] || ""} onChangeText={(v) => setOri({ ...ori, [i]: v })} placeholder="O que a IA deve mudar? Ex.: explique melhor o período rural" placeholderTextColor={colors.muted} style={[s.input, { minHeight: 48 }]} />
              <Pressable testID={`${testID}-sugerir-${i}`} disabled={sug !== null} onPress={() => sugerir(i)} style={[s.mini, sug !== null && { opacity: 0.5 }]} accessibilityRole="button"><Text style={s.miniT}>{sug === i ? "..." : "Sugestão da IA"}</Text></Pressable>
            </View>
          ) : null}
        </View>
      ))}
      <Text style={s.t}>Pendências (uma por linha; apague quando resolver)</Text>
      <TextInput testID={`${testID}-pend`} value={pend} onChangeText={setPend} multiline style={s.input} />
      <Pressable testID={`${testID}-salvar`} disabled={busy} onPress={salvar} style={[s.btn, busy && { opacity: 0.6 }]} accessibilityRole="button">
        <Text style={s.btnT}>{cliente ? "Salvar minha versão" : transfId ? "Gravar e devolver ao cliente" : "Gravar nova versão"}</Text>
      </Pressable>
      {msg ? <Text style={[s.small, { color: msg.ok ? colors.success : colors.error }]} testID={`${testID}-msg`}>{msg.t}</Text> : null}
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  small: { fontSize: fontSize.sm, color: colors.muted },
  input: { minHeight: 120, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border, padding: spacing.sm, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surfaceSecondary, textAlignVertical: "top" },
  mini: { minHeight: 48, alignSelf: "stretch", alignItems: "center", paddingHorizontal: spacing.sm, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.brandPrimary, justifyContent: "center" },
  miniT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.brandPrimary },
  btn: { minHeight: 56, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
});
