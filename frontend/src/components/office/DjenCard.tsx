import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Linking, Platform, Pressable, Text, TextInput, View } from "react-native";
import { useFocusEffect } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { BotaoAcao } from "@/src/components/BotaoAcao";
import { cs } from "./crm/estilo";
import { FontesTema } from "@/src/components/OfficialNotice";
import { buscarDjenAgora, ligarDjenDiario, ultimaBuscaDjen } from "@/src/utils/djenTarefa";

const br = (iso: string) => (iso ? `${iso.slice(8, 10)}/${iso.slice(5, 7)}/${iso.slice(0, 4)}` : "");
const isoDe = (b: string) => { const m = b.match(/^(\d{2})\/(\d{2})\/(\d{4})$/); return m ? `${m[3]}-${m[2]}-${m[1]}` : ""; };

/** DJEN (Diário de Justiça Eletrônico, API pública do CNJ): OABs monitoradas, publicações e prazo criado só com a confirmação do advogado. */
export function DjenCard() {
  const [d, setD] = useState<any>(null);
  const [pubs, setPubs] = useState<any[]>([]);
  const [oab, setOab] = useState({ numero: "", uf: "", apelido: "" });
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const [busy, setBusy] = useState("");
  const [venc, setVenc] = useState<Record<string, string>>({});
  const [diario, setDiario] = useState<{ st: string; ult: string | null } | null>(null);
  const load = useCallback(() => Promise.all([api<any>("/office/djen"), api<any>("/office/djen/publicacoes")])
    .then(([a, b]) => { setD(a); setPubs(b.publicacoes); }).catch((e) => setMsg({ ok: false, t: msgErro(e) })), []);
  useFocusEffect(useCallback(() => { load(); }, [load]));
  useEffect(() => {  // com OAB cadastrada, liga a busca diária no celular (roda com o app fechado)
    if (!d?.ativas) return;
    Promise.all([ligarDjenDiario().catch(() => "indisponivel"), ultimaBuscaDjen()]).then(([st, ult]) => setDiario({ st, ult }));
  }, [d?.ativas]);
  const run = async (k: string, f: () => Promise<string>) => {
    setBusy(k); setMsg(null);
    try { setMsg({ ok: true, t: await f() }); await load(); } catch (e) { setMsg({ ok: false, t: msgErro(e) }); } finally { setBusy(""); }
  };
  if (!d) return msg ? <Text style={cs.err}>{msg.t}</Text> : <ActivityIndicator color={colors.brandPrimary} />;
  return (
    <View style={[cs.card, { gap: spacing.sm }]} testID="djen-card">
      <View style={cs.row}>
        <MaterialCommunityIcons name="gavel" size={24} color={colors.brandPrimary} />
        <Text style={[cs.nome, { flex: 1 }]}>Publicações do DJEN</Text>
      </View>
      <Text style={cs.p}>Monitoramos as intimações e citações das OABs do escritório. Seu plano inclui {d.limite} OAB(s); {d.ativas} em uso. {d.aviso}</Text>
      {d.ultima_falha ? <Text style={[cs.p, { color: colors.error }]} testID="djen-falha">{d.ultima_falha}</Text> : null}
      {d.oabs.map((o: any) => (
        <View key={`${o.numero}${o.uf}`} style={[cs.row, { justifyContent: "space-between" }]}>
          <Text style={cs.p}>OAB {o.numero}/{o.uf}{o.apelido ? ` · ${o.apelido}` : ""}</Text>
          <Pressable testID={`djen-del-${o.numero}`} onPress={() => run("del", async () => { await api(`/office/djen/oabs/${o.numero}/${o.uf}`, { method: "DELETE" }); return "OAB retirada do monitoramento."; })}
            style={[cs.chip, { minHeight: 44, justifyContent: "center" }]} accessibilityRole="button"><Text style={cs.chipT}>Retirar</Text></Pressable>
        </View>
      ))}
      {d.ativas < d.limite ? (<>
        <View style={cs.row}>
          <TextInput testID="djen-oab-numero" value={oab.numero} onChangeText={(v) => setOab({ ...oab, numero: v })} placeholder="Número da OAB" keyboardType="number-pad" placeholderTextColor={colors.muted} style={[cs.input, { flex: 2, minWidth: 0 }]} />
          <TextInput testID="djen-oab-uf" value={oab.uf} onChangeText={(v) => setOab({ ...oab, uf: v.toUpperCase().slice(0, 2) })} placeholder="UF" autoCapitalize="characters" placeholderTextColor={colors.muted} style={[cs.input, { flex: 1, minWidth: 0 }]} />
        </View>
        <TextInput testID="djen-oab-nome" value={oab.apelido} onChangeText={(v) => setOab({ ...oab, apelido: v })} placeholder="Nome do advogado como sai no diário (opcional)" placeholderTextColor={colors.muted} style={cs.input} />
        <BotaoAcao testID="djen-oab-salvar" icon="plus-circle-outline" title="Monitorar esta OAB" disabled={oab.numero.length < 3 || oab.uf.length !== 2} loading={busy === "add"}
          onPress={() => run("add", async () => { await api("/office/djen/oabs", { method: "POST", body: JSON.stringify(oab) }); setOab({ numero: "", uf: "", apelido: "" }); return "OAB incluída no monitoramento."; })} />
      </>) : null}
      {d.ativas ? <BotaoAcao testID="djen-coletar" icon="refresh" title="Buscar publicações agora" loading={busy === "col"}
        onPress={() => run("col", async () => {
          // consulta feita deste aparelho (no Brasil): OAB + UF e nome, todos os tribunais, últimos 7 dias; o servidor guarda sem repetir
          const { lidas, novas } = await buscarDjenAgora();
          setDiario((x) => (x ? { ...x, ult: new Date().toISOString().slice(0, 10) } : x));
          return `${lidas} publicação(ões) encontrada(s) nos últimos 3 dias; ${novas} nova(s).`;
        })} /> : null}
      {d.ativas && diario ? <Text testID="djen-diario" style={[cs.label, { textAlign: "center" }]}>
        {diario.st === "ligado" ? "Busca diária ligada neste celular: roda sozinha 1 vez por dia, mesmo com o app fechado (o sistema escolhe o horário)."
          : Platform.OS === "web" ? "No navegador a busca só roda quando você toca no botão. No app instalado no celular ela roda sozinha todo dia."
          : "O celular bloqueou tarefas em segundo plano para o app. Libere em Ajustes do celular para a busca rodar sozinha."}
        {diario.ult ? ` Última busca: ${br(diario.ult)}.` : ""}
      </Text> : null}
      {msg ? <Text testID="djen-msg" style={[cs.p, { color: msg.ok ? colors.success : colors.error, fontWeight: "700", textAlign: "center" }]}>{msg.t}</Text> : null}
      {pubs.map((p) => (
        <View key={p.id} style={[cs.card, { gap: spacing.xs }]} testID={`djen-pub-${p.id}`}>
          <Text style={cs.nome}>{p.tipo || "Comunicação"} · {p.tribunal} · {br(p.disponibilizacao)}</Text>
          <Text style={cs.p}>Processo {p.processo}{p.orgao ? ` · ${p.orgao}` : ""}</Text>
          <Text style={cs.p} numberOfLines={4}>{p.texto}</Text>
          {p.certidao ? <Pressable onPress={() => Linking.openURL(p.certidao)} style={{ minHeight: 44, justifyContent: "center" }} accessibilityRole="link"><Text style={[cs.p, { color: colors.brandPrimary, fontWeight: "700" }]}>Ver certidão oficial</Text></Pressable> : null}
          {p.prazo_criado ? <Text style={[cs.p, { color: colors.success, fontWeight: "700" }]}>Prazo já criado nas tarefas.</Text> : (<>
            <Text style={cs.label}>Confira e confirme o vencimento (sugestão: 15 dias úteis)</Text>
            <TextInput testID={`djen-venc-${p.id}`} value={venc[p.id] ?? br(p.prazo_sugerido)} onChangeText={(v) => setVenc({ ...venc, [p.id]: v })} placeholder="dd/mm/aaaa" placeholderTextColor={colors.muted} style={cs.input} />
            <BotaoAcao testID={`djen-prazo-${p.id}`} icon="calendar-check-outline" title="Criar prazo nas tarefas" disabled={!isoDe(venc[p.id] ?? br(p.prazo_sugerido))} loading={busy === p.id}
              onPress={() => run(p.id, async () => { await api("/office/djen/prazo", { method: "POST", body: JSON.stringify({ publicacao_id: p.id, vence: isoDe(venc[p.id] ?? br(p.prazo_sugerido)) }) }); return "Prazo criado em CRM > Acompanhamento."; })} />
          </>)}
        </View>
      ))}
      <FontesTema tema="djen" testID="djen-fontes" />
    </View>
  );
}
