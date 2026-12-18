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
import { buscaAutoLigada, buscarDjenAgora, ligarBuscaAuto, ligarDjenDiario, ultimaBuscaDjen } from "@/src/utils/djenTarefa";
import { salvarPrazoNoCalendario } from "@/src/utils/agenda";
import { avisarDjenMudou } from "./DjenResumo";

const br = (iso: string) => (iso ? `${iso.slice(8, 10)}/${iso.slice(5, 7)}/${iso.slice(0, 4)}` : "");
const isoDe = (b: string) => { const m = b.match(/^(\d{2})\/(\d{2})\/(\d{4})$/); return m ? `${m[3]}-${m[2]}-${m[1]}` : ""; };

/** DJEN (Diário de Justiça Eletrônico, API pública do CNJ): OABs monitoradas, publicações e prazo criado só com a confirmação do advogado. */
export function DjenCard({ porNome }: { porNome?: boolean } = {}) {  // contabilidade e empresa: acompanham só por nome
  const [d, setD] = useState<any>(null);
  const [pubs, setPubs] = useState<any[]>([]);
  const [oab, setOab] = useState({ numero: "", uf: "", apelido: "" });
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const [busy, setBusy] = useState("");
  const [venc, setVenc] = useState<Record<string, string>>({});
  const [diario, setDiario] = useState<{ st: string; ult: string | null } | null>(null);
  const [auto, setAuto] = useState(true);
  useEffect(() => { buscaAutoLigada().then((v) => setAuto(v !== false)); }, []);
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
      <Text style={cs.p}>{porNome ? `Acompanhamos as publicações do diário em que o nome aparece como parte (empresa, sócio ou cliente). Seu plano inclui ${d.limite} nome(s); ${d.ativas} em uso.` : `Monitoramos as intimações e citações das OABs do escritório. Seu plano inclui ${d.limite} OAB(s); ${d.ativas} em uso.`} {d.aviso}</Text>
      {d.ultima_falha && !msg ? <Text style={[cs.p, { color: colors.error }]} testID="djen-falha">{d.ultima_falha}</Text> : null}
      {d.oabs.map((o: any) => (
        <View key={`${o.numero}${o.uf}`} style={[cs.row, { justifyContent: "space-between" }]}>
          <Text style={cs.p}>{o.uf === "NM" ? `Nome: ${o.apelido}` : `OAB ${o.numero}/${o.uf}${o.apelido ? ` · ${o.apelido}` : ""}`}</Text>
          <Pressable testID={`djen-del-${o.numero}`} onPress={() => run("del", async () => { await api(`/office/djen/oabs/${o.numero}/${o.uf}`, { method: "DELETE" }); return "OAB retirada do monitoramento."; })}
            style={[cs.chip, { minHeight: 44, justifyContent: "center" }]} accessibilityRole="button"><Text style={cs.chipT}>Retirar</Text></Pressable>
        </View>
      ))}
      {d.ativas < d.limite && porNome ? (<>
        <TextInput testID="djen-nome" value={oab.apelido} onChangeText={(v) => setOab({ ...oab, apelido: v })} placeholder="Nome como sai no diário (ex.: razão social)" placeholderTextColor={colors.muted} style={cs.input} />
        <BotaoAcao testID="djen-nome-salvar" icon="plus-circle-outline" title="Acompanhar este nome" disabled={oab.apelido.trim().length < 3} loading={busy === "add"}
          onPress={() => run("add", async () => { await api("/office/djen/nomes", { method: "POST", body: JSON.stringify({ nome: oab.apelido }) }); setOab({ numero: "", uf: "", apelido: "" }); return "Nome incluído no acompanhamento."; })} />
      </>) : null}
      {d.ativas < d.limite && !porNome ? (<>
        <View style={cs.row}>
          <TextInput testID="djen-oab-numero" value={oab.numero} onChangeText={(v) => setOab({ ...oab, numero: v })} placeholder="Número da OAB" keyboardType="number-pad" placeholderTextColor={colors.muted} style={[cs.input, { flex: 2, minWidth: 0 }]} />
          <TextInput testID="djen-oab-uf" value={oab.uf} onChangeText={(v) => setOab({ ...oab, uf: v.toUpperCase().slice(0, 2) })} placeholder="UF" autoCapitalize="characters" placeholderTextColor={colors.muted} style={[cs.input, { flex: 1, minWidth: 0 }]} />
        </View>
        <TextInput testID="djen-oab-nome" value={oab.apelido} onChangeText={(v) => setOab({ ...oab, apelido: v })} placeholder="Nome no diário (opcional)" placeholderTextColor={colors.muted} style={cs.input} />
        <BotaoAcao testID="djen-oab-salvar" icon="plus-circle-outline" title="Monitorar esta OAB" disabled={oab.numero.length < 3 || oab.uf.length !== 2} loading={busy === "add"}
          onPress={() => run("add", async () => { await api("/office/djen/oabs", { method: "POST", body: JSON.stringify(oab) }); setOab({ numero: "", uf: "", apelido: "" }); return "OAB incluída no monitoramento."; })} />
      </>) : null}
      {d.ativas ? <BotaoAcao testID="djen-coletar" icon="refresh" title="Buscar publicações agora" loading={busy === "col"}
        onPress={() => run("col", async () => {
          try {  // primeiro pelo servidor; se ele não conseguir, o próprio celular consulta e o servidor guarda sem repetir
            const r = await api<any>("/office/djen/coletar", { method: "POST" });
            avisarDjenMudou();
            return `Busca concluída: ${r.novas} publicação(ões) nova(s).`;
          } catch (e) {
            if (Platform.OS === "web" || porNome) throw new Error("Não foi possível buscar agora. Tente de novo em alguns minutos.");
            const { lidas, novas } = await buscarDjenAgora().catch(() => { throw e; });
            setDiario((x) => (x ? { ...x, ult: new Date().toISOString().slice(0, 10) } : x));
            avisarDjenMudou();
            return `${lidas} publicação(ões) encontrada(s) nos últimos 3 dias; ${novas} nova(s).`;
          }
        })} /> : null}
      {d.ativas ? (
        <Pressable testID="djen-auto" onPress={() => { const v = !auto; setAuto(v); ligarBuscaAuto(v); }} accessibilityRole="switch" accessibilityState={{ checked: auto }} aria-checked={auto}
          style={{ flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 48 }}>
          <MaterialCommunityIcons name={auto ? "checkbox-marked" : "checkbox-blank-outline"} size={26} color={auto ? colors.brandPrimary : colors.muted} />
          <Text style={[cs.p, { flex: 1 }]}>Buscar sozinho 1 vez por dia ao abrir o escritório</Text>
        </Pressable>
      ) : null}
      {d.ativas && (diario?.ult || d.ultima_coleta) ? <Text testID="djen-diario" style={[cs.label, { textAlign: "center" }]}>Última busca: {d.ultima_coleta || br(diario!.ult!)}.</Text> : null}
      {msg ? <Text testID="djen-msg" style={[cs.p, { color: msg.ok ? colors.success : colors.error, fontWeight: "700", textAlign: "center" }]}>{msg.t}</Text> : null}
      {pubs.map((p) => (
        <View key={p.id} style={[cs.card, { gap: spacing.xs }]} testID={`djen-pub-${p.id}`}>
          {p.nova_hoje ? <Text style={[cs.label, { color: colors.success, fontWeight: "800" }]} testID={`djen-pub-${p.id}-nova`}>Nova hoje</Text> : null}
          <Text style={cs.nome}>{p.tipo || "Comunicação"} · {p.tribunal} · {br(p.disponibilizacao)}</Text>
          <Text style={cs.p}>Processo {p.processo}{p.orgao ? ` · ${p.orgao}` : ""}</Text>
          {p.vinculo ? (
            <View style={[cs.row, { gap: spacing.xs }]} testID={`djen-pub-${p.id}-vinculo`}>
              <MaterialCommunityIcons name="account-check-outline" size={18} color={colors.success} />
              <Text style={[cs.p, { flex: 1, color: colors.onSurface, fontWeight: "700" }]}>{p.vinculo.cliente || "Cliente"}{p.vinculo.caso ? ` · ${p.vinculo.caso}` : ""}</Text>
            </View>
          ) : <Text style={cs.label} testID={`djen-pub-${p.id}-sem-vinculo`}>Nenhum cliente com este número de processo. Informe o número no cadastro ou no caso do cliente.</Text>}
          <Text style={cs.p} numberOfLines={4}>{p.texto}</Text>
          {p.certidao ? <Pressable onPress={() => Linking.openURL(p.certidao)} style={{ minHeight: 44, justifyContent: "center" }} accessibilityRole="link"><Text style={[cs.p, { color: colors.brandPrimary, fontWeight: "700" }]}>Ver certidão oficial</Text></Pressable> : null}
          {p.prazo_criado ? (<>
            <Text style={[cs.p, { color: colors.success, fontWeight: "700" }]}>Prazo já criado nas tarefas{p.prazo_vence ? `: vence em ${br(p.prazo_vence)}` : ""}.</Text>
            {Platform.OS !== "web" && p.prazo_vence ? <BotaoAcao testID={`djen-agenda-${p.id}`} icon="calendar-plus" title="Adicionar ao calendário do celular" loading={busy === `ag-${p.id}`}
              onPress={() => run(`ag-${p.id}`, async () => {
                const r = await salvarPrazoNoCalendario({ titulo: `Prazo — processo ${p.processo || p.id}`, vence: p.prazo_vence, notas: `${p.tipo || "Comunicação"} · ${p.tribunal}${p.orgao ? ` · ${p.orgao}` : ""}\nPublicação do DJEN de ${br(p.disponibilizacao)}.` });
                if (r === "salvo") return "Prazo salvo no calendário do celular, com lembretes 3 dias e 1 dia antes.";
                if (r === "bloqueado") throw new Error("Libere o calendário nas configurações do celular para salvar o prazo.");
                return "Tudo bem, o prazo continua nas tarefas do app.";
              })} /> : null}
          </>) : (<>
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
