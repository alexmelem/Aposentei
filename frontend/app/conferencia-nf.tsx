import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Linking, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { API_URL, api, getToken } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { AutomacoesConferencia } from "@/src/components/office/AutomacoesConferencia";

const brl = (v: number) => (v || 0).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
const MESES = ["Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho", "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"];
const mesDe = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
const dm = (d?: string) => (d ? `${d.slice(8, 10)}/${d.slice(5, 7)}` : "");

function Secao({ titulo, n, alerta, children, testID }: { titulo: string; n: number; alerta?: boolean; children: any; testID: string }) {
  const [aberta, setAberta] = useState(!!alerta && n > 0);
  return (
    <View style={s.card} testID={testID}>
      <Pressable onPress={() => setAberta(!aberta)} style={s.cab} accessibilityRole="button" testID={`${testID}-abrir`}>
        <Text style={[s.h, { flex: 1 }]}>{titulo}</Text>
        <Text style={[s.badge, alerta && n ? { backgroundColor: colors.warning, color: colors.onBrandPrimary } : null]}>{n}</Text>
        <MaterialCommunityIcons name={aberta ? "chevron-up" : "chevron-down"} size={22} color={colors.muted} />
      </Pressable>
      {aberta ? (n ? children : <Text style={s.p}>Nada neste mês.</Text>) : null}
    </View>
  );
}

function Linha({ esq, sub, dir, tag, cor, children }: { esq: string; sub?: string; dir: string; tag?: string; cor?: string; children?: any }) {
  return (
    <View style={s.item}>
      <View style={{ flex: 1, minWidth: 0 }}><Text style={s.t} numberOfLines={1}>{esq}</Text>{sub ? <Text style={s.p} numberOfLines={2}>{sub}</Text> : null}{children}</View>
      <View style={{ alignItems: "flex-end" }}><Text style={s.t}>{dir}</Text>{tag ? <Text style={[s.tag, { color: cor || colors.muted }]}>{tag}</Text> : null}</View>
    </View>
  );
}

/** Conferência do extrato com nota fiscal: entradas x notas emitidas, fornecedores x notas recebidas, salários, guias e tarifas, com PDF ao contador. */
export default function ConferenciaNF() {
  const router = useRouter();
  const [mes, setMes] = useState(mesDe(new Date()));
  const [d, setD] = useState<any>(null);
  const [ligar, setLigar] = useState<string | null>(null);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const load = useCallback(() => { setD(null); api<any>(`/office/conferencia-nf?mes=${mes}`).then(setD).catch((e) => setD({ erro: msgErro(e, "Sem acesso à conferência. Peça ao dono do escritório para liberar o Financeiro.") })); }, [mes]);
  useEffect(() => { load(); }, [load]);
  const [a, m] = [Number(mes.slice(0, 4)), Number(mes.slice(5))];
  const mudar = (n: number) => setMes(mesDe(new Date(a, m - 1 + n, 1)));
  const pdf = async () => Linking.openURL(`${API_URL}/api/office/conferencia-nf/pdf?mes=${mes}&token=${encodeURIComponent((await getToken()) || "")}`);
  const vincular = async (asaas_id: string, nf_id: string) => {
    setMsg(null);
    try { await api("/office/conferencia-nf/vincular", { method: "POST", body: JSON.stringify({ asaas_id, nf_id }) }); setLigar(null); setMsg({ ok: true, t: "Recebimento ligado à nota." }); load(); }
    catch (e) { setMsg({ ok: false, t: msgErro(e) }); }
  };
  const r = d?.resumo;
  return (
    <View style={s.root}>
      <ScreenHeader title="Conferência com nota fiscal" acao={{ texto: "PDF", icone: "file-pdf-box", onPress: pdf, testID: "conf-pdf" }} />
      <ScrollView contentContainerStyle={s.scroll} testID="conferencia-nf">
        <View style={s.nav}>
          <Pressable testID="conf-anterior" onPress={() => mudar(-1)} style={s.navB} accessibilityLabel="Mês anterior"><MaterialCommunityIcons name="chevron-left" size={28} color={colors.onSurface} /></Pressable>
          <Text style={s.h} testID="conf-mes">{MESES[m - 1]} de {a}</Text>
          <Pressable testID="conf-proximo" onPress={() => mudar(1)} style={s.navB} accessibilityLabel="Próximo mês"><MaterialCommunityIcons name="chevron-right" size={28} color={colors.onSurface} /></Pressable>
        </View>
        {msg ? <Text style={[s.p, { color: msg.ok ? colors.success : colors.error, fontWeight: "700" }]} testID="conf-msg">{msg.t}</Text> : null}
        {!d ? <ActivityIndicator color={colors.brandPrimary} /> : d.erro ? <Text style={s.err} testID="conf-erro">{d.erro}</Text> : (<>
          <View style={[s.card, { borderColor: d.pendencias ? colors.warning : colors.success }]} testID="conf-resumo">
            <Text style={[s.h, { color: d.pendencias ? colors.warning : colors.success }]}>{d.pendencias ? `${d.pendencias} pendência(s) para conferir` : "Tudo conferido neste mês"}</Text>
            {[["Recebido", r.recebido], ["Recebido com nota", r.recebido_com_nota], ["Notas emitidas", r.notas_emitidas], ["Fornecedores", r.fornecedores], ["Salários", r.salarios], ["Guias e impostos", r.guias], ["Tarifas", r.tarifas]].map(([k, v]: any) => (
              <View key={k} style={s.res}><Text style={s.p}>{k}</Text><Text style={s.t} numberOfLines={1}>{brl(v)}</Text></View>
            ))}
          </View>
          <Secao titulo="Recebimentos sem nota" n={d.entradas.sem_nota.length} alerta testID="conf-sem-nota">
            {d.entradas.sem_nota.map((x: any) => (
              <Linha key={x.asaas_id} esq={x.cliente || "Cliente"} sub={`${dm(x.data)} · ${x.descricao} · ${x.conta}`} dir={brl(x.valor)} tag="Sem nota" cor={colors.warning}>
                {d.notas_sem_entrada.length ? <Pressable testID={`conf-ligar-${x.asaas_id}`} onPress={() => setLigar(ligar === x.asaas_id ? null : x.asaas_id)} style={s.lk}><Text style={s.link}>{ligar === x.asaas_id ? "Fechar" : "Ligar a uma nota"}</Text></Pressable> : null}
                {ligar === x.asaas_id ? d.notas_sem_entrada.map((n: any) => (
                  <Pressable key={n.nf_id} testID={`conf-ligar-${x.asaas_id}-${n.nf_id}`} onPress={() => vincular(x.asaas_id, n.nf_id)} style={s.chip}><Text style={s.chipT}>{n.tipo} {n.numero} · {n.tomador} · {brl(n.valor)}</Text></Pressable>
                )) : null}
              </Linha>
            ))}
          </Secao>
          <Secao titulo="Notas sem recebimento" n={d.notas_sem_entrada.length} alerta testID="conf-nota-sem">
            {d.notas_sem_entrada.map((n: any) => <Linha key={n.nf_id} esq={n.tomador || "Tomador"} sub={`${dm(n.data)} · ${n.tipo} ${n.numero} · ${n.descricao}`} dir={brl(n.valor)} tag="A receber" cor={colors.warning} />)}
          </Secao>
          <Secao titulo="Fornecedores sem nota" n={d.fornecedores.sem_nota.length} alerta testID="conf-forn-sem">
            {d.fornecedores.sem_nota.map((x: any) => (
              <Pressable key={x.pag_id} onPress={() => router.push("/fornecedores" as any)} testID={`conf-forn-${x.pag_id}`}>
                <Linha esq={x.fornecedor} sub={`${dm(x.data)} · ${x.descricao} · toque para lançar a nota`} dir={brl(x.valor)} tag="Sem nota" cor={colors.warning} />
              </Pressable>
            ))}
          </Secao>
          <Secao titulo="Recebimentos com nota" n={d.entradas.com_nota.length} testID="conf-com-nota">
            {d.entradas.com_nota.map((x: any) => <Linha key={x.asaas_id} esq={x.cliente || "Cliente"} sub={`${dm(x.data)} · ${x.nota.tipo} ${x.nota.numero}`} dir={brl(x.valor)} tag="Conferido" cor={colors.success} />)}
          </Secao>
          <Secao titulo="Fornecedores com nota" n={d.fornecedores.com_nota.length} testID="conf-forn-com">
            {d.fornecedores.com_nota.map((x: any) => <Linha key={x.pag_id} esq={x.fornecedor} sub={`${dm(x.data)} · nota ${x.nota}`} dir={brl(x.valor)} tag="Conferido" cor={colors.success} />)}
          </Secao>
          <Secao titulo="Salários da folha" n={d.salarios.length} testID="conf-salarios">
            {d.salarios.map((x: any, i: number) => <Linha key={i} esq={x.nome} sub={`${dm(x.data)} · folha ${x.competencia.slice(5)}/${x.competencia.slice(0, 4)} · contracheque`} dir={brl(x.valor)} tag="Pix" cor={colors.success} />)}
          </Secao>
          <Secao titulo="Guias e impostos" n={d.guias.length} testID="conf-guias">
            {d.guias.map((x: any, i: number) => <Linha key={i} esq={x.guia} sub={`${dm(x.data)} · ${x.origem}`} dir={brl(x.valor)} />)}
          </Secao>
          <Secao titulo="Tarifas da Conta Digital" n={d.tarifas.itens.length} testID="conf-tarifas">
            {d.tarifas.itens.map((x: any, i: number) => <Linha key={i} esq={x.descricao} sub={dm(x.data)} dir={brl(x.valor)} />)}
          </Secao>
          {!d.tarifas.disponivel ? <Text style={s.p}>As tarifas aparecem quando a Conta Digital estiver aberta e aprovada.</Text> : null}
          <AutomacoesConferencia mes={mes} />
        </>)}
      </ScrollView>
    </View>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surfaceSecondary },
  scroll: { padding: spacing.md, gap: spacing.md, paddingBottom: spacing.xl, maxWidth: "100%", width: "100%", alignSelf: "center" },
  nav: { flexDirection: "row", alignItems: "center", justifyContent: "space-between" },
  navB: { minWidth: 48, minHeight: 48, alignItems: "center", justifyContent: "center" },
  card: { gap: spacing.xs, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  cab: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 44 },
  badge: { minWidth: 28, textAlign: "center", paddingHorizontal: 8, paddingVertical: 2, borderRadius: 12, overflow: "hidden", backgroundColor: colors.surfaceTertiary, color: colors.onSurface, fontWeight: "800" },
  res: { flexDirection: "row", justifyContent: "space-between", gap: spacing.sm },
  item: { flexDirection: "row", gap: spacing.sm, paddingVertical: spacing.xs, borderTopWidth: 1, borderTopColor: colors.divider },
  h: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted },
  tag: { fontSize: fontSize.sm, fontWeight: "800" },
  lk: { minHeight: 44, justifyContent: "center" },
  link: { color: colors.brandPrimary, fontWeight: "800" },
  chip: { minHeight: 44, justifyContent: "center", paddingHorizontal: spacing.sm, marginTop: 4, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border },
  chipT: { fontSize: fontSize.sm, color: colors.onSurface },
  err: { color: colors.error, fontWeight: "700" },
});
