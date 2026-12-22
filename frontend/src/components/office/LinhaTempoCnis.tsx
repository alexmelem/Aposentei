import { useEffect, useState } from "react";
import { ActivityIndicator, Linking, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { API_URL, api, getToken } from "@/src/utils/api";
import { compartilhar } from "@/src/utils/compartilhar";

const REQ = ["requerimento-beneficio-cliente", "requerimento-beneficio", "requerimento-beneficio-trabalhador"];
const SIM = ["simulacao-aposentadoria", "simulacao-aposentadoria-trabalhador"];
import { FichaVinculosEditor } from "@/src/components/office/FichaVinculosEditor";
import { GuiasManual } from "@/src/components/servico/GuiasManual";
import { FichaRemuneracoes } from "@/src/components/office/FichaRemuneracoes";
import { msgErro } from "@/src/utils/erro";

const COR: Record<string, string> = { ok: colors.success, alerta: colors.warning, erro: colors.error };
const ICON: Record<string, string> = { ok: "check-circle", alerta: "alert", erro: "alert-octagon" };
const REM: Record<string, { t: string; fg: string }> = {
  ok: { t: "OK", fg: colors.success }, sem_contribuicao: { t: "Sem contribuição", fg: colors.warning }, abaixo_minimo: { t: "Abaixo do mínimo", fg: colors.error },
  sem_remuneracao_no_extrato: { t: "Sem salário no extrato", fg: colors.warning }, antes_1994: { t: "Antes de 07/1994", fg: colors.muted },
};
const FILTROS = ["Todos os meses", "Com pendência", "Conferidos"] as const;
const FID: Record<string, string> = { "Todos os meses": "todos", "Com pendência": "pendencia", Conferidos: "ok" };
const brl = (v: number) => `R$ ${v.toFixed(2).replace(".", ",").replace(/\B(?=(\d{3})+(?!\d))/g, ".")}`;
const dt = (iso?: string | null) => (iso ? iso.split("-").reverse().join("/") : "--/--/----");

/** Linha do tempo do CNIS: vínculos do mais recente ao mais antigo, com cor por pendência, ações e remunerações mês a mês. */
export function LinhaTempoCnis({ cid, cnis, temCnis, onAtualizar }: { cid: string; cnis: any; temCnis: boolean; onAtualizar: (d: any) => void }) {
  const [busy, setBusy] = useState(false);
  const [erro, setErro] = useState("");
  const [aberto, setAberto] = useState<number | null>(null);
  const [filtro, setFiltro] = useState<(typeof FILTROS)[number]>("Todos os meses");
  const [verTudo, setVerTudo] = useState(false);
  const [editar, setEditar] = useState(false);
  const [servs, setServs] = useState<string[]>([]);
  const router = useRouter();
  useEffect(() => { api<any>("/espaco/servicos").then((r) => setServs((r.servicos || []).filter((x: any) => x.pode).map((x: any) => x.slug))).catch(() => setServs([])); }, []);
  const req = REQ.find((x) => servs.includes(x));
  const sim = SIM.find((x) => servs.includes(x));
  const abrirServico = (slug: string) => router.push({ pathname: "/espaco-servico/[slug]", params: { slug, cliente: cid } } as any);
  const baixarPdf = async () => Linking.openURL(`${API_URL}/api/office/clients/${cid}/pendencias.pdf?token=${encodeURIComponent((await getToken()) || "")}`);

  const [outro, setOutro] = useState(false);
  const ler = async (forcar = false) => {
    setBusy(true); setErro(""); setOutro(false);
    try { onAtualizar(await api(`/office/clients/${cid}/cnis/ler${forcar ? "?forcar=true" : ""}`, { method: "POST" })); }
    catch (e: any) {
      setErro(msgErro(e, "Não foi possível ler o CNIS agora. Tente de novo."));
      try { setOutro(JSON.parse(String(e?.message)).codigo === "FC-20"); } catch { setOutro(String(e?.message || "").includes("FC-20")); }
    } finally { setBusy(false); }
  };
  const regularizar = async (vid: number, v: boolean) => {
    try { onAtualizar(await api(`/office/clients/${cid}/cnis/vinculos/${vid}/regularizado`, { method: "POST", body: JSON.stringify({ regularizado: v }) })); }
    catch (e: any) { setErro(msgErro(e, "Não foi possível salvar agora.")); }
  };

  return (
    <View style={s.card} testID="ficha-cnis">
      <Text style={s.h}>Linha do tempo do CNIS</Text>
      {!cnis ? (
        <View style={{ gap: spacing.sm }}>
          <Text style={s.p}>{temCnis ? "O CNIS já foi enviado. Leia o extrato para ver cada vínculo, as pendências e os salários mês a mês (usa o saldo de leituras (1 crédito cobre várias leituras))." : "Envie o CNIS no checklist de documentos para montar a linha do tempo."}</Text>
          {temCnis ? <Pressable testID="ficha-cnis-ler" onPress={() => ler()} disabled={busy} style={s.cta} accessibilityRole="button">
            {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.ctaT}>Ler CNIS e montar a linha do tempo</Text>}
          </Pressable> : null}
        </View>
      ) : (<>
        <View style={s.resumo}>
          <View><Text style={s.p}>Tempo total</Text><Text style={s.total} testID="ficha-cnis-total">{cnis.tempo_total}</Text></View>
          <View style={[s.badge, { backgroundColor: cnis.pendencias ? colors.surfaceTertiary : colors.brandTertiary }]}>
            <Text style={[s.badgeT, { color: cnis.pendencias ? colors.warning : colors.success }]}>{cnis.pendencias ? `${cnis.pendencias} pendência(s)` : "Sem pendências"}</Text>
          </View>
        </View>
        {editar ? <FichaVinculosEditor cid={cid} vinculos={cnis.vinculos} onSalvo={onAtualizar} onFechar={() => setEditar(false)} /> : (
          <Pressable onPress={() => setEditar(true)} style={s.editar} accessibilityRole="button" testID="ficha-cnis-editar">
            <MaterialCommunityIcons name="pencil-outline" size={20} color={colors.brandPrimary} />
            <Text style={s.editarT}>Corrigir ou incluir vínculos (análise mista)</Text>
          </Pressable>
        )}
        {!editar ? <GuiasManual url={`/office/clients/${cid}/cnis/guias`} onSalvo={onAtualizar} testID="ficha-guias" /> : null}
        {cnis.vinculos.map((v: any, i: number) => {
          const on = aberto === v.id;
          const rems = v.remuneracoes.filter((r: any) => filtro === "Todos os meses" || (filtro === "Conferidos" ? r.status === "ok" : !["ok", "antes_1994"].includes(r.status)));
          return (
            <View key={v.id} style={s.linha} testID={`ficha-vinculo-${v.id}`}>
              <View style={s.trilhoCol}>
                <MaterialCommunityIcons name={ICON[v.status] as any} size={22} color={COR[v.status]} />
                {i < cnis.vinculos.length - 1 ? <View style={s.trilho} /> : null}
              </View>
              <View style={[s.vin, on && { borderColor: colors.brandPrimary }]}>
                <Pressable testID={`ficha-vinculo-${v.id}-abrir`} onPress={() => { setAberto(on ? null : v.id); setVerTudo(false); }} accessibilityRole="button" accessibilityState={{ expanded: on }} style={{ gap: 4, minHeight: 44 }}>
                  <Text style={s.t}>{v.empregador}</Text>
                  {v.origem && v.origem !== "cnis" ? <Text style={[s.tag, { color: colors.brandPrimary }]} testID={`ficha-vinculo-${v.id}-origem`}>{v.origem === "manual" ? "Incluído à mão" : "Corrigido à mão"}</Text> : null}
                  <Text style={s.p}>{dt(v.inicio)} a {v.fim ? dt(v.fim) : v.fim_estimado ? `${dt(v.fim_estimado)} (última remuneração)` : dt(v.fim)} · {v.tempo}</Text>
                  {v.regularizado ? <Text style={[s.tag, { color: colors.success }]}>Regularizado</Text>
                    : v.pendencias.length ? <Text style={[s.tag, { color: COR[v.status] }]} numberOfLines={2}>{v.pendencias.map((p: any) => p.sigla).join(" · ")}</Text>
                    : <Text style={[s.tag, { color: colors.success }]}>Vínculo regular</Text>}
                </Pressable>
                {on ? (
                  <View style={{ gap: spacing.sm }} testID={`ficha-vinculo-${v.id}-detalhe`}>
                    <View style={s.info}>
                      {v.cnpj ? <Text style={s.p}>CNPJ: {v.cnpj}</Text> : null}
                      <Text style={s.p}>Remuneração média: <Text style={s.t}>{v.media ? brl(v.media) : "sem salários conferidos"}</Text></Text>
                      {v.indicadores.length ? <Text style={s.p}>Indicadores: {v.indicadores.join(", ")}</Text> : null}
                    </View>
                    {v.pendencias.length ? (
                      <View style={[s.alerta, { borderColor: COR[v.status] }]}>
                        <Text style={[s.t, { color: COR[v.status] }]}>Alertas do CNIS</Text>
                        {v.pendencias.map((p: any) => <Text key={p.sigla} style={s.p}>• <Text style={s.b}>{p.sigla}:</Text> {p.texto}</Text>)}
                      </View>
                    ) : null}
                    {v.pedido ? (
                      <View style={s.pedido} testID={`ficha-vinculo-${v.id}-pedido`}>
                        <Text style={s.t}>Pedido de acerto pronto (Meu INSS)</Text>
                        <Text style={s.p} selectable>{v.pedido}</Text>
                        <Text style={s.p}>Em Meu INSS &gt; “Atualização de vínculos e remunerações”, cole o texto e anexe os documentos.</Text>
                        <Pressable testID={`ficha-vinculo-${v.id}-copiar`} onPress={() => compartilhar(v.pedido, "Pedido de acerto do CNIS")} style={s.outline} accessibilityRole="button">
                          <Text style={s.outlineT}>Copiar ou enviar o pedido</Text>
                        </Pressable>
                      </View>
                    ) : null}
                    {v.acoes.length ? (<>
                      <Text style={s.t}>Ações para regularizar</Text>
                      {v.acoes.map((a: string) => <View key={a} style={s.acao}><MaterialCommunityIcons name="checkbox-blank-outline" size={18} color={colors.muted} /><Text style={[s.p, { flex: 1 }]}>{a}</Text></View>)}
                      <Pressable testID={`ficha-vinculo-${v.id}-regularizar`} onPress={() => regularizar(v.id, !v.regularizado)} style={v.regularizado ? s.outline : s.cta} accessibilityRole="button">
                        <Text style={v.regularizado ? s.outlineT : s.ctaT}>{v.regularizado ? "Desfazer regularizado" : "Marcar como regularizado"}</Text>
                      </Pressable>
                    </>) : null}
                    <Text style={s.t}>Remunerações e salários</Text>
                    <FichaRemuneracoes cid={cid} vid={v.id} onSalvo={onAtualizar} />
                    <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: spacing.xs }}>
                      {FILTROS.map((f) => (
                        <Pressable key={f} testID={`ficha-rem-filtro-${FID[f]}`} onPress={() => { setFiltro(f); setVerTudo(false); }} style={[s.chip, filtro === f && s.chipOn]} accessibilityRole="button" accessibilityState={{ selected: filtro === f }}>
                          <Text style={[s.chipT, filtro === f && { color: colors.onBrandPrimary }]}>{f === "Com pendência" ? `${f} (${v.contagem.pendencia})` : f}</Text>
                        </Pressable>
                      ))}
                    </ScrollView>
                    {(verTudo ? rems : rems.slice(0, 24)).map((r: any) => {
                      const st = REM[r.status] || REM.ok;
                      return (
                        <View key={r.competencia} style={s.rem} testID={`ficha-rem-${v.id}-${r.competencia}`}>
                          <Text style={s.comp}>{r.competencia}</Text>
                          <Text style={[s.t, { flex: 1 }]}>{r.valor ? brl(r.valor) : "—"}{r.valor_original ? `\n${r.moeda_sigla} ${Number(r.valor_original).toLocaleString("pt-BR", { minimumFractionDigits: 2 })} (${r.moeda})` : ""}</Text>
                          <Text style={[s.remSt, { color: st.fg }]}>{st.t}</Text>
                        </View>
                      );
                    })}
                    {!rems.length ? <Text style={s.p}>Nenhum mês neste filtro.</Text> : null}
                    {rems.length > 24 && !verTudo ? <Pressable testID={`ficha-rem-${v.id}-mais`} onPress={() => setVerTudo(true)} style={s.outline} accessibilityRole="button"><Text style={s.outlineT}>Ver todos os {rems.length} meses</Text></Pressable> : null}
                  </View>
                ) : null}
              </View>
            </View>
          );
        })}
        <View style={s.acoesTopo}>
          {sim ? <Pressable testID="ficha-usar-simulacao" onPress={() => abrirServico(sim)} style={[s.cta, { flexGrow: 1 }]} accessibilityRole="button"><Text style={s.ctaT}>Simular aposentadoria com estes dados</Text></Pressable> : null}
          {req ? <Pressable testID="ficha-usar-pedido" onPress={() => abrirServico(req)} style={[s.cta, { flexGrow: 1 }]} accessibilityRole="button"><Text style={s.ctaT}>Fazer o pedido de benefício com estes dados</Text></Pressable> : null}
          <Pressable testID="ficha-pdf-pendencias" onPress={baixarPdf} style={[s.outline, { flexGrow: 1 }]} accessibilityRole="button"><Text style={s.outlineT}>Baixar relatório de pendências (PDF)</Text></Pressable>
        </View>
        <Pressable testID="ficha-cnis-reler" onPress={() => ler()} disabled={busy} style={s.outline} accessibilityRole="button">
          {busy ? <ActivityIndicator color={colors.brandPrimary} /> : <Text style={s.outlineT}>Ler de novo (CNIS mais recente)</Text>}
        </Pressable>
      </>)}
      {erro ? <Text style={[s.p, { color: colors.error }]} testID="ficha-cnis-erro">{erro}</Text> : null}
      {outro ? (
        <Pressable testID="ficha-cnis-forcar" onPress={() => ler(true)} disabled={busy} style={s.outline} accessibilityRole="button">
          <Text style={s.outlineT}>É do cliente: usar mesmo assim</Text>
        </Pressable>
      ) : null}
    </View>
  );
}

const s = StyleSheet.create({
  editar: { flexDirection: "row", alignItems: "center", gap: spacing.xs, minHeight: 48, paddingHorizontal: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandPrimary, alignSelf: "flex-start" },
  editarT: { fontSize: 15, fontWeight: "800", color: colors.brandPrimary },
  card: { gap: spacing.sm, padding: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  b: { fontWeight: "800", color: colors.onSurface },
  p: { fontSize: 13, color: colors.muted, lineHeight: 19 },
  resumo: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", padding: spacing.sm, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary },
  total: { fontSize: 22, fontWeight: "800", color: colors.onSurface },
  badge: { paddingHorizontal: 10, paddingVertical: 4, borderRadius: 12 },
  badgeT: { fontSize: 12, fontWeight: "800" },
  linha: { flexDirection: "row", gap: spacing.xs },
  trilhoCol: { width: 22, alignItems: "center", paddingTop: spacing.sm },
  trilho: { flex: 1, width: 2, backgroundColor: colors.border, marginTop: 4 },
  vin: { flex: 1, minWidth: 0, padding: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, gap: spacing.sm, marginBottom: spacing.sm },
  tag: { fontSize: 12, fontWeight: "800" },
  info: { gap: 4, padding: spacing.sm, borderRadius: radius.sm, backgroundColor: colors.surfaceSecondary },
  alerta: { gap: 4, padding: spacing.sm, borderRadius: radius.sm, borderWidth: 1, backgroundColor: colors.surfaceTertiary },
  acao: { flexDirection: "row", alignItems: "center", gap: spacing.xs, minHeight: 32 },
  chip: { minHeight: 44, paddingHorizontal: spacing.md, borderRadius: 20, borderWidth: 1, borderColor: colors.border, justifyContent: "center" },
  chipOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  chipT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  rem: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 44, borderBottomWidth: 1, borderBottomColor: colors.divider },
  comp: { width: 72, fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  remSt: { fontSize: 12, fontWeight: "800", textAlign: "right", maxWidth: 130 },
  cta: { minHeight: 48, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.md },
  ctaT: { color: colors.onBrandPrimary, fontWeight: "800", fontSize: fontSize.sm, textAlign: "center" },
  pedido: { gap: spacing.xs, padding: spacing.sm, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.brandPrimary, backgroundColor: colors.brandTertiary },
  acoesTopo: { gap: spacing.sm },
  outline: { minHeight: 44, borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.md },
  outlineT: { color: colors.brandPrimary, fontWeight: "800", fontSize: fontSize.sm, textAlign: "center" },
});
