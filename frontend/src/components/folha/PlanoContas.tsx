import { useEffect, useState } from "react";
import { Pressable, Text, TextInput, View } from "react-native";
import { colors, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { s } from "@/app/folha/index";
import { BotaoAcao } from "@/src/components/BotaoAcao";

/** Plano de contas da empresa: código e nome de cada conta dos lançamentos da folha (vazio usa a sugestão padrão). */
export function PlanoContas({ eid }: { eid: string }) {
  const [aberto, setAberto] = useState(false);
  const [contas, setContas] = useState<any[] | null>(null);
  const [v, setV] = useState<Record<string, string>>({});
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  useEffect(() => {
    if (!aberto || contas) return;
    api<any>(`/folha/empresas/${eid}/plano-contas`).then((r) => { setContas(r.contas); setV(Object.fromEntries(r.contas.map((c: any) => [c.chave, c.valor]))); })
      .catch(() => setMsg({ ok: false, t: "Não foi possível carregar o plano de contas." }));
  }, [aberto, contas, eid]);
  const salvar = async () => {
    setMsg(null);
    try { const r = await api<any>(`/folha/empresas/${eid}/plano-contas`, { method: "PUT", body: JSON.stringify({ contas: v }) }); setMsg({ ok: true, t: `Plano de contas salvo (${r.salvas} conta(s) próprias). Os lançamentos já saem com essas contas.` }); }
    catch { setMsg({ ok: false, t: "Não foi possível salvar." }); }
  };
  return (
    <View style={s.card} testID="folha-plano-contas">
      <Pressable onPress={() => setAberto(!aberto)} accessibilityRole="button" testID="folha-pc-abrir" style={{ minHeight: 44, justifyContent: "center" }}>
        <Text style={s.t}>Plano de contas da empresa {aberto ? "▴" : "▾"}</Text>
        <Text style={s.small}>Salve o código e o nome das contas da empresa para os lançamentos contábeis saírem prontos.</Text>
      </Pressable>
      {aberto && contas ? (<>
        <View style={s.row}>
          {contas.map((c) => (
            <View key={c.chave} style={{ minWidth: 260, flexGrow: 1, flexBasis: 260 }}>
              <Text style={s.lbl}>{c.nome}</Text>
              <TextInput testID={`folha-pc-${c.chave}`} value={v[c.chave] || ""} onChangeText={(x) => setV((o) => ({ ...o, [c.chave]: x }))} placeholder={c.padrao} placeholderTextColor={colors.muted} style={s.input} />
            </View>
          ))}
        </View>
        <BotaoAcao testID="folha-pc-salvar" onPress={salvar} icon="content-save-outline" title="Salvar plano de contas" />
      </>) : null}
      {msg ? <Text style={[s.small, { color: msg.ok ? colors.success : colors.error, marginTop: spacing.xs }]} testID="folha-pc-msg">{msg.t}</Text> : null}
    </View>
  );
}
