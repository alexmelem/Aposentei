import { useEffect, useRef, useState } from "react";
import { ActivityIndicator, Linking, Pressable, StyleSheet, Switch, Text, View } from "react-native";
import { useRouter } from "expo-router";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { msgErro } from "@/src/utils/erro";
import { anosMeses } from "@/src/utils/tempo";
import { API_URL, api, getToken } from "@/src/utils/api";
import { ComoObter, COMO_CNIS, COMO_CTPS } from "@/src/components/servico/ComoObter";
import { ListaVinculos } from "@/src/components/servico/ListaVinculos";

const ROT: Record<string, string> = { guia_ausente_cnis: "Guia paga fora do CNIS", ausente_cnis: "Falta no CNIS", sem_fim: "Sem data de saída no CNIS", inicio: "Início diferente", fim: "Saída diferente", ausente_ctps: "Só no CNIS" };
const br = (iso?: string | null) => (iso ? iso.split("-").reverse().join("/") : "em aberto");
export type Prefill = { sexo?: string; nascimento?: string; tc: number; tc_ec: number; media_centavos?: number | null };

/** Simulador alimentado pelo CNIS (com remunerações) e pela carteira: lê, mostra divergências e gera o requerimento de acerto. */
export function LeituraDocs({ onLido, testID }: { onLido: (p: Prefill) => void; testID: string }) {
  const router = useRouter();
  const [r, setR] = useState<any>(null);
  const [comCarteira, setComCarteira] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const aplicar = (x: any, cart: boolean) => {
    const t = cart ? x.tempo.com_carteira : x.tempo.cnis;
    onLido({ sexo: x.sexo || undefined, nascimento: x.nascimento || undefined, tc: t.tc, tc_ec: t.tc_ec, media_centavos: x.tempo.media_centavos });
  };
  const ler = async () => {
    setBusy(true); setErr("");
    try { const x = await api<any>("/simulacao/consumidor/documentos", { method: "POST" }); setR(x); aplicar(x, comCarteira); }
    catch (e: any) { setErr(msgErro(e, "Não foi possível ler agora.")); }
    finally { setBusy(false); }
  };
  // autoalimenta: usa a última leitura; sem ela, lê o CNIS e a carteira já enviados
  const auto = useRef(false);
  useEffect(() => {
    if (auto.current) return;
    auto.current = true;
    api<any>("/simulacao/consumidor/ultima").then((u) => {
      if (u?.leitura?.tempo) { setR(u.leitura); if (!u.entrada) aplicar(u.leitura, false); }
      else ler();
    }).catch(() => {});
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  const requerimento = async () => Linking.openURL(`${API_URL}/api/simulacao/consumidor/requerimento?token=${encodeURIComponent((await getToken()) || "")}`);
  const pedir = r?.divergencias?.filter((d: any) => d.tipo !== "ausente_ctps") || [];
  return (
    <View style={s.box} testID={testID}>
      <Text style={s.t}>1. Envie o CNIS e a carteira</Text>
      <Text style={s.small}>O app lê o seu tempo e os seus salários direto dos documentos. Vínculo sem data de saída conta até a última contribuição que aparece no CNIS.</Text>
      <ComoObter titulo="Como conseguir o CNIS e a carteira" itens={[COMO_CNIS, COMO_CTPS]} testID={`${testID}-como`} />
      <View style={s.row}>
        <Pressable testID={`${testID}-enviar-cnis`} onPress={() => router.push({ pathname: "/documents", params: { kind: "cnis" } } as any)} style={s.btnO}><Text style={s.btnOT}>Enviar CNIS</Text></Pressable>
        <Pressable testID={`${testID}-enviar-ctps`} onPress={() => router.push({ pathname: "/documents", params: { kind: "ctps" } } as any)} style={s.btnO}><Text style={s.btnOT}>Enviar carteira</Text></Pressable>
      </View>
      <View style={s.guia} testID={`${testID}-guia`}>
        <Text style={s.p}>Você já pagou o INSS por conta própria, com guia (carnê, GPS ou DAS do MEI)?</Text>
        <Text style={s.small}>Envie a foto de cada guia paga. O app reconhece a competência e inclui sozinho o mês que não estiver no CNIS.</Text>
        <Pressable testID={`${testID}-enviar-guia`} onPress={() => router.push({ pathname: "/documents", params: { kind: "guia_inss" } } as any)} style={s.btnO}><Text style={s.btnOT}>Sim, enviar foto das guias</Text></Pressable>
      </View>
      <Pressable testID={`${testID}-ler`} onPress={ler} disabled={busy} style={s.btn} accessibilityRole="button">
        {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnT}>{r ? "Ler de novo" : "Ler meus documentos"}</Text>}
      </Pressable>
      {busy ? <Text style={s.small}>Lendo os documentos. Pode levar até um minuto.</Text> : null}
      {err ? <Text style={[s.small, { color: colors.error }]} testID={`${testID}-erro`}>{err}</Text> : null}
      {r ? (
        <View style={{ gap: spacing.sm }} testID={`${testID}-resultado`}>
          <Text style={s.p}>Pelo CNIS: <Text style={s.b}>{anosMeses(r.tempo.cnis.tc)}</Text> de contribuição.{r.tempo.media_centavos ? ` Média dos salários desde 07/1994: ${(r.tempo.media_centavos / 100).toLocaleString("pt-BR", { style: "currency", currency: "BRL" })} ${r.tempo.corrigido_ate ? `(corrigida mês a mês pelo INPC até ${r.tempo.corrigido_ate})` : "(sem correção monetária)"}${r.tempo.limitados_ao_teto ? `, com ${r.tempo.limitados_ao_teto} salário(s) limitado(s) ao teto do INSS da época` : ""}.` : ""}</Text>
          {r.guias?.lidas ? <Text style={[s.small, { color: colors.success }]} testID={`${testID}-guias-res`}>{r.guias.lidas} guia(s) lida(s): {r.guias.fora_do_cnis.length ? `${r.guias.fora_do_cnis.length} mês(es) fora do CNIS incluído(s) automaticamente` : "todas já constam no CNIS"}.{r.guias.sem_pagamento ? ` ${r.guias.sem_pagamento} guia(s) sem comprovante de pagamento não foram contadas.` : ""}</Text> : null}
          {r.guias?.duplicadas?.length ? (
            <View style={s.item} testID={`${testID}-guias-dup`}>
              <Text style={[s.tag, { color: colors.error }]}>Guia paga em dobro</Text>
              {r.guias.duplicadas.map((d: any) => <Text key={d.competencia} style={s.small}>{d.competencia}: paga {d.vezes} vezes{d.a_devolver ? ` · ${d.a_devolver.toLocaleString("pt-BR", { style: "currency", currency: "BRL" })} pagos a mais` : ""}</Text>)}
              <Text style={s.small}>Você pode pedir a devolução do que pagou a mais. A restituição de contribuição é pedida à Receita Federal, no e-CAC (PER/DCOMP Web), com as duas guias e os comprovantes. Dúvidas: Receita Federal 146 (restituição) ou INSS 135.</Text>
            </View>
          ) : null}
          {!r.tem_ctps ? <Text style={[s.small, { color: colors.warning }]}>A carteira não foi enviada: não deu para conferir se falta algum vínculo no CNIS.</Text> : null}
          {r.tempo.so_na_carteira_meses ? (
            <View style={s.row}>
              <Text style={[s.small, { flex: 1 }]}>Contar também {r.tempo.so_na_carteira_meses} meses que estão só na carteira (depois do acerto no INSS)</Text>
              <Switch testID={`${testID}-com-carteira`} value={comCarteira} onValueChange={(v) => { setComCarteira(v); aplicar(r, v); }} trackColor={{ true: colors.brandPrimary }} />
            </View>
          ) : null}
          {r.divergencias.map((d: any, i: number) => (
            <View key={i} style={s.item} testID={`${testID}-div-${i}`}>
              <Text style={s.tag}>{ROT[d.tipo]}</Text>
              <Text style={s.b}>{d.empregador}</Text>
              {d.tipo !== "guia_ausente_cnis" ? <Text style={s.small}>CNIS: {d.cnis ? `${br(d.cnis.inicio)} a ${br(d.cnis.fim)}` : "não consta"} · Carteira: {d.ctps ? `${br(d.ctps.inicio)} a ${br(d.ctps.fim)}` : "não consta"}</Text> : null}
              <Text style={s.small}>{d.problema}</Text>
            </View>
          ))}
          {r.vinculos?.length ? <ListaVinculos inicial={r.vinculos} onTempo={(t) => { setR({ ...r, tempo: { ...r.tempo, cnis: t, com_carteira: t, so_na_carteira_meses: 0 } }); onLido({ sexo: r.sexo || undefined, nascimento: r.nascimento || undefined, tc: t.tc, tc_ec: t.tc_ec, media_centavos: r.tempo.media_centavos }); }} testID={`${testID}-vinculos`} /> : null}
          {pedir.length ? (
            <Pressable testID={`${testID}-requerimento`} onPress={requerimento} style={s.btnO} accessibilityRole="button"><Text style={s.btnOT}>Baixar o requerimento de acerto dos vínculos (PDF)</Text></Pressable>
          ) : r.tem_ctps ? <Text style={[s.small, { color: colors.success }]}>O CNIS confere com a carteira.</Text> : null}
        </View>
      ) : null}
      <Text style={s.t}>2. Confira os dados e simule</Text>
    </View>
  );
}

const s = StyleSheet.create({
  box: { gap: spacing.sm },
  t: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface, marginTop: spacing.xs },
  small: { fontSize: 14, lineHeight: 20, color: colors.muted },
  p: { fontSize: 15, lineHeight: 22, color: colors.onSurface },
  b: { fontWeight: "800", color: colors.onSurface },
  row: { flexDirection: "row", gap: spacing.sm, alignItems: "center" },
  btn: { minHeight: 52, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
  btnO: { flex: 1, minHeight: 48, borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.sm },
  btnOT: { fontSize: 15, fontWeight: "700", color: colors.brandPrimary, textAlign: "center" },
  guia: { borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, padding: spacing.sm, gap: spacing.xs },
  item: { borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, padding: spacing.sm, gap: 4 },
  tag: { fontSize: 13, fontWeight: "800", color: colors.warning },
});
