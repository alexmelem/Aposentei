import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Linking, Pressable, ScrollView, Text, TextInput, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { waDigits } from "@/src/utils/whatsapp";
import { Folha } from "./Folha";
import { CrmNovoCliente } from "./CrmNovoCliente";
import { CrmClienteDetalhe } from "./CrmClienteDetalhe";
import { cs, money, TERMOS_PADRAO, type OnTermos } from "./estilo";

/** Funil de clientes por etapa (Triagem, Proposta, Contrato, Em curso, Concluído). */
export function CrmFunil({ wide, onFab, onTermos }: { wide: boolean; onFab?: (a: { label: string; onPress: () => void } | null) => void; onTermos?: OnTermos }) {
  const [d, setD] = useState<any>(null);
  const [funil, setFunil] = useState("captacao");
  const [etapa, setEtapa] = useState("triagem");
  const [q, setQ] = useState("");
  const [novo, setNovo] = useState(false);
  const [abrir, setAbrir] = useState<string | null>(null);
  const [mover, setMover] = useState<any>(null);
  const [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => api<any>("/office/crm/funil").then((r) => { setD(r); setErr(null); if (r.modelo) onTermos?.(r.modelo.termos); }).catch((e) => setErr(msgErro(e))), [onTermos]);
  const T = d?.modelo?.termos || TERMOS_PADRAO;
  useEffect(() => { load(); }, [load]);
  useEffect(() => { onFab?.({ label: `Novo ${T.pessoa.toLowerCase()}`, onPress: () => setNovo(true) }); return () => onFab?.(null); }, [onFab, T.pessoa]);

  const moverPara = async (k: string, cli?: any) => {
    const c = cli || mover; setMover(null);
    try { await api(`/office/crm/clientes/${c.client_id}`, { method: "PATCH", body: JSON.stringify({ etapa: k }) }); load(); } catch (e) { setErr(msgErro(e)); }
  };
  const trocarFunil = (f: string) => { setFunil(f); setEtapa(d.funis.find((x: any) => x.key === f).etapas[0].key); };
  if (!d) return err ? <Text style={cs.err}>{err}</Text> : <ActivityIndicator color={colors.brandPrimary} />;
  const busca = q.trim().toLowerCase();
  const lista = d.clientes.filter((c: any) => (busca ? `${c.name} ${c.cpf} ${c.processo}`.toLowerCase().includes(busca) : c.etapa === etapa));

  return (
    <View style={{ gap: spacing.sm }} testID="crm-funil">
      <View style={[cs.row, { borderWidth: 1, borderColor: colors.border, borderRadius: 8, paddingHorizontal: spacing.sm, backgroundColor: colors.surface }]}>
        <MaterialCommunityIcons name="magnify" size={22} color={colors.muted} />
        <TextInput testID="crm-busca" value={q} onChangeText={setQ} placeholder="Buscar por nome, CPF ou número" placeholderTextColor={colors.muted} style={{ flex: 1, minHeight: 48, fontSize: 16, color: colors.onSurface }} />
      </View>
      {!busca ? <View style={cs.row} testID="crm-funis">
        {d.funis.map((f: any) => (
          <Pressable key={f.key} testID={`crm-funil-${f.key}`} onPress={() => trocarFunil(f.key)} accessibilityRole="tab" accessibilityState={{ selected: funil === f.key }}
            style={[cs.card, { flex: 1, minHeight: 64, gap: 2, paddingVertical: spacing.xs, paddingHorizontal: spacing.xs, alignItems: wide ? "flex-start" : "center" }, funil === f.key && { borderColor: colors.accent, borderWidth: 2, backgroundColor: colors.surface }]}>
            <View style={[cs.row, { gap: 4 }, !wide && { flexDirection: "column" }]}>
              <MaterialCommunityIcons name={f.key === "captacao" ? "account-search-outline" : f.key === "trabalho" ? "briefcase-outline" : "account-heart-outline"} size={22} color={funil === f.key ? colors.warning : colors.muted} />
              <Text style={[cs.nome, { fontSize: wide ? 16 : 14, flex: wide ? 1 : 0, textAlign: wide ? "left" : "center" }]} numberOfLines={2}>{f.label}</Text>
            </View>
            <Text style={[cs.p, !wide && { fontSize: 13, textAlign: "center" }]}>{f.count} {f.count === 1 ? T.pessoa.toLowerCase() : T.pessoas.toLowerCase()}</Text>
          </Pressable>
        ))}
      </View> : null}
      {!busca ? <ScrollView key={funil} horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={cs.tabs}>
        {d.funis.find((f: any) => f.key === funil).etapas.map((e: any) => (
          <Pressable key={e.key} testID={`crm-etapa-${e.key}`} onPress={() => setEtapa(e.key)} style={[cs.tab, etapa === e.key && cs.tabOn]} accessibilityRole="tab" accessibilityState={{ selected: etapa === e.key }}>
            <Text style={[cs.tabT, etapa === e.key && cs.tabTOn]}>{e.label}</Text>
            <View style={[cs.count, etapa === e.key && cs.countOn]}><Text style={cs.countT}>{e.count}</Text></View>
          </Pressable>
        ))}
      </ScrollView> : null}
      {!d.ve_tudo ? <Text style={cs.p}>Você vê os clientes atribuídos a você.</Text> : null}
      {err ? <Text style={cs.err}>{err}</Text> : null}
      <View style={wide ? { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm } : { gap: spacing.sm }}>
        {lista.length ? lista.map((c: any) => (
          <Pressable key={c.client_id} testID={`crm-cliente-${c.client_id}`} onPress={() => setAbrir(c.client_id)} style={[cs.card, wide && { width: "32%", minWidth: 300 }]} accessibilityLabel={`Abrir ${c.name}`}>
            <View style={cs.row}>
              <Text style={cs.nome} numberOfLines={2}>{c.name}</Text>
              {c.area ? <View style={cs.tag}><Text style={cs.tagT}>{c.area}</Text></View> : null}
            </View>
            {c.honorarios ? <Text style={cs.p}>{T.valor}: <Text style={cs.b}>{money(c.honorarios)}</Text></Text> : null}
            {c.status ? <View style={cs.badge}><Text style={cs.badgeT}>{c.status}</Text></View> : null}
            {d.ve_tudo && c.responsavel_nome ? <Text style={cs.p}>Responsável: {c.responsavel_nome}</Text> : null}
            {c.tarefas_abertas ? <Text style={cs.p}>{c.tarefas_abertas} tarefa(s) em aberto</Text> : null}
            {busca ? <Text style={cs.p}>{d.funis.find((f: any) => f.key === c.funil)?.label} · {d.etapas.find((e: any) => e.key === c.etapa)?.label}</Text> : null}
            {c.etapa === d.funis[0].etapas[d.funis[0].etapas.length - 1].key ? <Pressable testID={`crm-iniciar-${c.client_id}`} onPress={() => moverPara(d.funis[1].etapas[0].key, c)} accessibilityRole="button"
              style={[cs.row, { minHeight: 44, justifyContent: "center", borderRadius: 8, backgroundColor: colors.accent }]}>
              <MaterialCommunityIcons name="briefcase-plus-outline" size={20} color={colors.onAccent} />
              <Text style={[cs.moverT, { color: colors.onAccent }]}>{T.iniciar}</Text>
            </Pressable> : null}
            <View style={cs.sep} />
            <View style={cs.row}>
              {waDigits(c.whatsapp || c.contact) ? <Pressable testID={`crm-wa-${c.client_id}`} style={cs.icone} accessibilityLabel="Abrir WhatsApp" onPress={() => Linking.openURL(`https://wa.me/${waDigits(c.whatsapp || c.contact)}`)}>
                <MaterialCommunityIcons name="whatsapp" size={24} color="#25D366" />
              </Pressable> : null}
              {(c.whatsapp || c.contact).replace(/\D/g, "").length >= 10 ? <Pressable testID={`crm-tel-${c.client_id}`} style={cs.icone} accessibilityLabel="Ligar" onPress={() => Linking.openURL(`tel:${(c.whatsapp || c.contact).replace(/\D/g, "")}`)}>
                <MaterialCommunityIcons name="phone-outline" size={24} color={colors.onSurface} />
              </Pressable> : null}
              <Pressable testID={`crm-mover-${c.client_id}`} style={cs.mover} onPress={() => setMover(c)} accessibilityRole="button">
                <Text style={cs.moverT}>Mover etapa</Text>
                <MaterialCommunityIcons name="arrow-right" size={20} color={colors.onSurface} />
              </Pressable>
            </View>
          </Pressable>
        )) : <View style={cs.vazio}><Text style={cs.p}>{busca ? "Ninguém encontrado." : "Ninguém nesta etapa."}</Text></View>}
      </View>
      {!onFab ? <Pressable testID="crm-novo-lead" style={cs.fab} onPress={() => setNovo(true)} accessibilityRole="button">
        <MaterialCommunityIcons name="plus" size={22} color={colors.accent} />
        <Text style={cs.fabT}>Novo {T.pessoa.toLowerCase()}</Text>
      </Pressable> : null}
      <Folha visivel={!!mover} titulo="Mover etapa" sub={mover?.name} onFechar={() => setMover(null)} testID="crm-mover">
        {d.funis.map((f: any) => (
          <View key={f.key} style={{ gap: spacing.xs }}>
            <Text style={cs.label}>{f.label}{f.key === "trabalho" && mover?.funil === "captacao" ? ` (${T.contratado.toLowerCase()})` : ""}</Text>
            {f.etapas.map((e: any) => (
              <Pressable key={e.key} testID={`crm-mover-para-${e.key}`} disabled={mover?.etapa === e.key} onPress={() => moverPara(e.key)}
                style={[cs.card, cs.row, { minHeight: 52 }, mover?.etapa === e.key && { borderColor: colors.accent, borderWidth: 2 }]}>
                <Text style={cs.nome}>{e.label}</Text>
                <Text style={cs.p}>{mover?.etapa === e.key ? "Etapa atual" : ""}</Text>
              </Pressable>
            ))}
          </View>
        ))}
      </Folha>
      <CrmNovoCliente visivel={novo} etapa={etapa} equipe={d.equipe} veTudo={d.ve_tudo} eu={d.eu} areas={d.modelo?.areas || []} termos={T} onFechar={() => setNovo(false)} onCriado={load} />
      <CrmClienteDetalhe cid={abrir} onFechar={() => setAbrir(null)} onMudou={load} />
    </View>
  );
}
