import { useCallback, useEffect, useRef, useState } from "react";
import { ActivityIndicator, Linking, Pressable, StyleSheet, Text, View } from "react-native";
import { useRouter } from "expo-router";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { baixarPdf } from "@/src/utils/baixarPdf";
import { API_URL, api, getToken } from "@/src/utils/api";
import { ComoObter, Passo } from "@/src/components/servico/ComoObter";
import { msgErro } from "@/src/utils/erro";
import { PassosMarcaveis } from "./PassosMarcaveis";
import { Recolhivel } from "./Recolhivel";
import { RelatorioTopo } from "./RelatorioTopo";

const COR: Record<string, string> = { indicio: colors.success, sem_indicio: colors.muted, precisa_documento: colors.warning, sem_pagamento: colors.error, a_menor: colors.warning, em_dobro: colors.warning, desconto: colors.error };

/** Resultado de um serviço que lê os documentos enviados (revisão do benefício ou pagamento não recebido). */
export function ResultadoLeitura({ tipo, testID }: { tipo: "revisao" | "pagamentos"; testID: string }) {
  const router = useRouter();
  const base = tipo === "revisao" ? "/revisao/consumidor" : "/pagamentos/consumidor";
  const [r, setR] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const timer = useRef<any>(null);
  const voltas = useRef(0);
  // a revisão roda em segundo plano: a tela consulta o resultado até ficar pronto
  const acompanhar = useCallback(() => {
    api<any>(`${base}/ultima`).then((x) => {
      if (x?.itens || x?.achados) setR(x);
      if (x?.status === "processando" && voltas.current++ < 180) { setBusy(true); timer.current = setTimeout(acompanhar, 4000); return; }  // até 12 minutos
      if (x?.status === "processando") { setBusy(false); setErr("A conferência está demorando. Toque em “Conferir de novo”."); return; }
      setBusy(false);
      if (x?.status === "erro" && x.erro) setErr(x.erro);
    }).catch(() => { if (voltas.current++ < 180) timer.current = setTimeout(acompanhar, 8000); else setBusy(false); });  // falha de rede passageira: continua acompanhando
  }, [base]);
  useEffect(() => { acompanhar(); return () => clearTimeout(timer.current); }, [acompanhar]);
  const analisar = async () => {
    setBusy(true); setErr("");
    try {
      const x = await api<any>(`${base}/analisar`, { method: "POST" });
      clearTimeout(timer.current);
      if (x?.status === "processando") { voltas.current = 0; timer.current = setTimeout(acompanhar, 4000); return; }
      setR(x); setBusy(false);
    } catch (e: any) { setErr(msgErro(e, "Não foi possível conferir agora.")); setBusy(false); }
  };
  const pdf = async () => baixarPdf(`${API_URL}/api${base}/pdf?token=${encodeURIComponent((await getToken()) || "")}`, "Relatório do serviço");
  const como: Passo[] = tipo === "revisao" ? [
    { titulo: "Carta de concessão", passos: ["Entre no Meu INSS com a conta gov.br.", "Toque em “Carta de Concessão” (ou procure “carta” na busca).", "Escolha o benefício e toque em “Baixar PDF”."] },
    { titulo: "CNIS com remunerações", passos: ["No Meu INSS, toque em “Extrato de Contribuição (CNIS)”.", "Escolha “Relações Previdenciárias e Remunerações” e baixe o PDF."] },
  ] : [
    { titulo: "Extrato de pagamento", passos: ["Entre no Meu INSS com a conta gov.br.", "Toque em “Extrato de Pagamento de Benefício”.", "Escolha o período (de preferência desde o início do benefício) e baixe o PDF.", "Se tiver, envie também a carta de concessão."] },
  ];
  return (
    <View style={s.card} testID={testID}>
      <Text style={s.t}>{tipo === "revisao" ? "Conferência para revisão" : "Conferência dos pagamentos"}</Text>
      <Text style={s.small}>{tipo === "revisao" ? "O app lê a carta de concessão, o CNIS e os outros documentos e confere 12 pontos que podem aumentar o benefício." : "O app lê o extrato mês a mês e aponta meses sem pagamento, pagos a menor, repetidos e descontos que precisam da sua autorização."}</Text>
      <ComoObter titulo="Como conseguir os documentos" itens={como} testID={`${testID}-como`} />
      <Pressable testID={`${testID}-analisar`} onPress={analisar} disabled={busy} style={s.btn} accessibilityRole="button">
        {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnT}>{r ? "Conferir de novo" : "Conferir meus documentos"}</Text>}
      </Pressable>
      {busy ? <Text style={s.small}>Lendo os documentos. Pode levar até um minuto.</Text> : null}
      {err ? <Text style={[s.small, { color: colors.error }]} testID={`${testID}-erro`}>{err}</Text> : null}
      {r ? (
        <View style={{ gap: spacing.sm }} testID={`${testID}-resultado`}>
          <RelatorioTopo testID={testID} titulo={tipo === "revisao" ? "Conferência para revisão do benefício" : "Conferência de pagamentos do benefício"} emitido={r.em}
            pendencias={tipo === "revisao" ? (r.itens || []).filter((x: any) => x.situacao === "precisa_documento").length : (r.achados || []).length}
            resumo={tipo === "revisao"
              ? [{ rotulo: "Resultado", valor: r.indicios ? "Positivo para a revisão" : r.inconclusivo ? "Inconclusivo" : "Sem sinal de diferença" }, { rotulo: "Pontos que podem aumentar o benefício", valor: String(r.indicios || 0) },
                 ...(r.beneficio ? [{ rotulo: "Benefício", valor: r.beneficio }] : []), ...(r.dib ? [{ rotulo: "Início (DIB)", valor: r.dib }] : [])]
              : [{ rotulo: "Período lido", valor: r.periodo || "—" }, { rotulo: "Pontos encontrados", valor: String((r.achados || []).length) }, ...(r.beneficio ? [{ rotulo: "Benefício", valor: r.beneficio }] : [])]} />
          <Text style={[s.res, { color: r.inconclusivo ? colors.warning : colors.onSurface }]}>{r.resumo}</Text>
          {r.inconclusivo ? <Pressable testID={`${testID}-estorno`} onPress={() => router.push("/estornos" as any)} style={s.link}><Text style={s.linkT}>Pedir o estorno</Text></Pressable> : null}
          {r.itens?.length ? <Recolhivel titulo={`Pontos conferidos (${r.itens.length})`} resumo={r.indicios ? `${r.indicios} com sinal de diferença` : undefined} testID={`${testID}-itens`}>
          {(r.itens || []).map((x: any) => (
            <View key={x.id} style={s.item} testID={`${testID}-item-${x.id}`}>
              <Text style={[s.tag, { color: COR[x.situacao] }]}>{x.rotulo}</Text>
              <Text style={s.rt}>{x.hipotese}</Text>
              {x.motivo ? <Text style={s.p}>{x.motivo}</Text> : null}
              {x.trecho ? <Text style={s.small}>Trecho: “{x.trecho}”</Text> : null}
              {x.faltam?.map((f: any) => (
                <Pressable key={f.tipo} testID={`${testID}-enviar-${x.id}-${f.tipo}`} onPress={() => router.push({ pathname: "/documents", params: { kind: f.kind } } as any)} style={s.mini}>
                  <Text style={s.miniT}>Enviar: {f.nome}</Text>
                </Pressable>
              ))}
            </View>
          ))}
          </Recolhivel> : null}
          {r.achados?.length ? <Recolhivel titulo={`O que encontramos (${r.achados.length})`} testID={`${testID}-achados`}>
          {(r.achados || []).map((a: any, i: number) => (
            <View key={i} style={s.item} testID={`${testID}-achado-${i}`}><Text style={[s.tag, { color: COR[a.tipo] }]}>{{ sem_pagamento: "Sem pagamento", a_menor: "Pago a menor", em_dobro: "Repetido", desconto: "Desconto para conferir" }[a.tipo as string]}</Text><Text style={s.p}>{a.texto}</Text></View>
          ))}
          </Recolhivel> : null}
          <PassosMarcaveis refId={`leitura:${tipo}:${Array.from(String(r.resumo || "") + (r.periodo || r.dib || "")).reduce((h, c) => (h * 31 + c.charCodeAt(0)) >>> 0, 7).toString(36)}`} titulo={tipo === "revisao" ? "Revisão do benefício" : "Pagamentos do benefício"} url={`/servico/${tipo === "revisao" ? "revisao-beneficio" : "pagamento-nao-recebido"}`} testID={`${testID}-passos`}
            passos={[...(r.proximos || r.como_pedir || []), ...((r.proximos || r.como_pedir || []).some((p: string) => /meu inss/i.test(p)) ? [] : [r.proximos ? "Pedir a revisão no Meu INSS (serviço “Revisão”), anexando este relatório e os documentos que faltavam." : "Fazer o pedido no Meu INSS anexando este relatório."]), r.proximos ? "Acompanhar o pedido e responder exigências em até 30 dias; o prazo para pedir revisão é de 10 anos desde o primeiro pagamento." : "Acompanhar o pedido no Meu INSS e responder exigências em até 30 dias."].map((p: string) => ({ titulo: p }))} />
          <Pressable testID={`${testID}-pdf`} onPress={pdf} style={s.btnO} accessibilityRole="button"><Text style={s.btnOT}>Baixar relatório em PDF</Text></Pressable>
          <Text style={s.small}>{r.linha_juridica || "Documento de apoio. Não substitui a análise de um advogado."}</Text>
        </View>
      ) : null}
    </View>
  );
}

const s = StyleSheet.create({
  card: { backgroundColor: colors.surface, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, padding: spacing.md, gap: spacing.sm },
  t: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  small: { fontSize: 14, lineHeight: 20, color: colors.muted },
  p: { fontSize: 15, lineHeight: 22, color: colors.onSurface },
  res: { fontSize: fontSize.base, fontWeight: "800" },
  btn: { minHeight: 52, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
  btnO: { minHeight: 48, borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnOT: { fontSize: 15, fontWeight: "700", color: colors.brandPrimary },
  item: { borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, padding: spacing.sm, gap: 4 },
  tag: { fontSize: 13, fontWeight: "800" },
  rt: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  mini: { alignSelf: "flex-start", minHeight: 44, paddingHorizontal: spacing.md, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  miniT: { fontSize: 14, fontWeight: "700", color: colors.onBrandPrimary },
  link: { minHeight: 44, justifyContent: "center" },
  linkT: { fontSize: fontSize.base, fontWeight: "700", color: colors.brandPrimary, textDecorationLine: "underline" },
});
