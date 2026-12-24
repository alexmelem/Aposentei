import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Linking, Platform, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { useRouter } from "expo-router";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { abrirRelatorio } from "@/src/utils/abrirRelatorio";
import { brl } from "@/src/components/SalariosContribuicao";
import { Dica } from "@/src/components/ui/Dica";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { AJUDA_CATEGORIA, AJUDA_PERIODO, EscolhaLampada, Lampada, Numero, Passo, Recolhivel } from "@/src/components/planejamento/PlanAjuda";

/** Cenários prontos para incluir com um toque. */
const ATALHOS = (piso: number, teto: number): Omit<Cen, "id">[] => [
  { nome: "Parar de contribuir", categoria: "parar", salario: 0 },
  { nome: "Pelo mínimo (20%)", categoria: "individual", salario: piso },
  { nome: "Pela metade do teto", categoria: "individual", salario: Math.round(teto / 2) },
  { nome: "Pelo teto", categoria: "individual", salario: teto },
  { nome: "Plano simplificado (11%)", categoria: "simplificado", salario: piso },
  { nome: "MEI (5%)", categoria: "mei", salario: piso },
];

type Cen = { id: string; nome: string; categoria: string; salario: number; periodicidade?: string };
type Regra = { regra: string; ordem: string; data: string; idade: string; valor: number | null; custo_ate: number; meses_ate: number; percentual: number | null; retorno_meses?: number; carencia_texto?: string };
type Res = { id: string; nome: string; categoria_texto: string; mensal: number; base: number; regras: Regra[]; primeira: Regra | null; maior: Regra | null; pagamento_texto?: string; carencia?: { hoje: number; necessario: number; falta: number; texto: string } };
type Efeito = { passa_a_ter?: boolean; meses: number; cenario: string; adianta_meses: number; ganho_mensal: number; nota: string; antes: { data: string; valor: number } | null; depois: { data: string; valor: number } | null };
type Meta = { desejado: number; alcanca: boolean; texto: string; salario?: number; mensal?: number };
type Alvo = { cenario: string; cenario_nome: string; regra: string; data: string; valor: number | null; email: string; avisado_em: string | null };
type Plano = { alvo: Alvo | null; cenarios_cfg: Cen[]; categorias: { id: string; nome: string }[]; resultados: Res[]; falta: string[]; avisos: string[]; piso: number; teto: number;
  media_hoje?: number; tempo_hoje?: string; sem_salarios?: boolean; media_corrigida?: boolean; valor_desejado?: number | null; meta?: Meta | null; periodicidades?: { id: string; nome: string }[];
  atraso_cfg?: { de: string; ate: string; salario: number } | null; atraso?: (Efeito & { custo: number; principal: number; acrescimos: number; fora: string[]; ja_contados?: string[]; futuros?: string[] }) | null;
  complementacao?: (Efeito & { diferenca: number; custo_75: number; custo_20: number; competencias: string[] }) | null };
const envioMsgVisivel = (m: string) => /WhatsApp aberto|E-mail enviado/.test(m);
const erroTxt = (e: any) => { try { return String(JSON.parse(String(e?.message)).texto); } catch { return "Não foi possível calcular agora."; } };
// "1.250,90" e "1250,90" (vírgula decimal); sem vírgula, "1300.50" (ponto com 1 ou 2 casas) é decimal
const num = (t: string) => Number(!t.includes(",") && /\.\d{1,2}$/.test(t) ? t.replace(/\.(?=\d{3}(\D|$))/g, "") : t.replace(/\./g, "").replace(",", ".")) || 0;

/** Valor em reais: guarda o texto digitado (a vírgula não some) e entrega o número. */
function CampoValor({ valor, onValor, placeholder, testID, style }: { valor: number; onValor: (v: number) => void; placeholder: string; testID: string; style: any }) {
  const [t, setT] = useState(valor ? valor.toFixed(2).replace(".", ",") : "");
  return <TextInput value={t} onChangeText={(x) => { setT(x); onValor(num(x)); }} keyboardType="decimal-pad" style={style} placeholder={placeholder} placeholderTextColor={colors.muted} testID={testID} />;
}

const mm = (t: string) => t.replace(/\D/g, "").slice(0, 6).replace(/^(\d{2})(\d)/, "$1/$2");

/** Efeito de uma ação (pagar atrasados, complementar): custo e quanto adianta ou aumenta a aposentadoria. */
function EfeitoCard({ titulo, custo, e, testID }: { titulo: string; custo: string; e: Efeito; testID: string }) {
  const ef = e.passa_a_ter ? `passa a ter direito: 1ª aposentadoria em ${e.depois?.data} (${brl(e.depois?.valor || 0)})` : e.adianta_meses ? `adianta a 1ª aposentadoria em ${e.adianta_meses} meses (${e.antes?.data} → ${e.depois?.data})` : "não muda a data da 1ª aposentadoria";
  return (
    <View style={s.card} testID={testID}>
      <Text style={s.h2}>{titulo}</Text>
      <Text style={s.item}>{custo}</Text>
      <Text style={[s.item, { fontWeight: "700" }]} testID={`${testID}-efeito`}>No cenário {e.cenario}: {ef}{e.ganho_mensal ? `; valor ${e.ganho_mensal > 0 ? "+" : ""}${brl(e.ganho_mensal)} por mês` : ""}.</Text>
      {e.antes?.valor === e.depois?.valor && e.antes?.data === e.depois?.data ? <Text style={s.p} testID={`${testID}-nao-muda`}>Neste cenário a aposentadoria não muda (mesma data e mesmo valor).</Text> : <AntesDepois e={e} testID={`${testID}-grafico`} />}
      <Text style={s.p}>{e.nota}</Text>
    </View>
  );
}

/** Lado a lado: a 1ª aposentadoria sem fazer nada e fazendo (pagando os atrasados ou complementando). */
function AntesDepois({ e, testID }: { e: Efeito; testID: string }) {
  const cols: [string, { data: string; valor: number } | null, boolean][] = [[testID.includes("complementacao") ? "Sem complementar" : "Sem pagar", e.antes, false], [testID.includes("complementacao") ? "Complementando" : "Pagando os atrasados", e.depois, true]];
  const max = Math.max(e.antes?.valor || 0, e.depois?.valor || 0, 1);
  return (
    <View style={[s.graf, { minHeight: 180 }]} testID={testID}>
      {cols.map(([rot, x, faz]) => (
        <View key={rot} style={s.gCol} testID={`${testID}-${faz ? "depois" : "antes"}`}>
          <Text style={s.gV} numberOfLines={1} adjustsFontSizeToFit>{x?.valor ? brl(x.valor) : "sem direito"}</Text>
          <View style={[s.gTrilho, { height: 110 }]}><View style={[s.gBarra, { height: `${Math.max(4, ((x?.valor || 0) / max) * 100)}%`, backgroundColor: faz ? colors.success : colors.muted }]} /></View>
          <Text style={s.gD} numberOfLines={1}>{x?.data || "—"}</Text>
          <Text style={s.gN}>{rot}</Text>
        </View>
      ))}
    </View>
  );
}

/** Gráfico de barras: maior valor de cada cenário e a data, lado a lado. */
function GraficoCenarios({ res }: { res: Res[] }) {
  const max = Math.max(...res.map((r) => r.maior?.valor || 0), 1);
  return (
    <View style={s.card} testID="plan-grafico">
      <Text style={s.h2}>Cenários lado a lado</Text>
      <View style={s.graf}>
        {res.map((r, i) => {
          const v = r.maior?.valor || 0;
          return (
            <View key={r.id} style={s.gCol} testID={`plan-grafico-${i + 1}`}>
              <Text style={s.gV} numberOfLines={1} adjustsFontSizeToFit>{v ? (res.length > 4 ? `${(v / 1000).toFixed(1).replace(".", ",")} mil` : brl(v)) : "—"}</Text>
              <View style={s.gTrilho}><View style={[s.gBarra, { height: `${Math.max(4, (v / max) * 100)}%`, backgroundColor: v === max ? colors.success : colors.brandPrimary }]} /></View>
              <Text style={s.gD} numberOfLines={1}>{r.maior ? r.maior.data : "—"}</Text>
              <Text style={s.gN} numberOfLines={2}>{r.nome}</Text>
            </View>
          );
        })}
      </View>
      <Text style={s.p}>Altura = maior valor estimado do cenário; embaixo, quando ele é alcançado.</Text>
    </View>
  );
}

/** Planejamento previdenciário: foco em quando vai se aposentar, quanto vai receber e quanto contribuir até lá, comparando cenários. */
export function PlanejamentoPrevidenciario({ casoId, aoIrTempo }: { casoId: string; aoIrTempo?: () => void }) {
  const router = useRouter();
  const url = `/casos/${encodeURIComponent(casoId)}/planejamento`;
  const [d, setD] = useState<Plano | null>(null);
  const [cens, setCens] = useState<Cen[]>([]);
  const [busy, setBusy] = useState(false);
  const [erro, setErro] = useState("");
  const [aberto, setAberto] = useState<string>("");
  const [emailAlvo, setEmailAlvo] = useState("");
  const [envio, setEnvio] = useState<{ canal: "whatsapp" | "email"; destino: string } | null>(null);
  const [msg, setMsg] = useState("");
  const [desejado, setDesejado] = useState(0);
  const [atr, setAtr] = useState({ de: "", ate: "", sal: 0 });
  const marcarAlvo = async (cenario: string, regra: string) => {
    setBusy(true); setMsg("");
    try {
      const x = await api<Plano>(`${url}/alvo`, { method: "PUT", body: JSON.stringify({ cenario, regra, email: emailAlvo }) });
      aplicar(x);
      setMsg(x.alvo?.avisado_em ? "Regra marcada. Falta pouco: o aviso já foi enviado." : `Regra marcada: avisaremos 3 meses antes, no app${x.alvo?.email ? " e por e-mail" : ""}.`);
    }
    catch (e) { setMsg(erroTxt(e)); } finally { setBusy(false); }
  };
  const tirarAlvo = async () => { setBusy(true); try { aplicar(await api<Plano>(`${url}/alvo`, { method: "DELETE" })); } catch (e) { setMsg(erroTxt(e)); } finally { setBusy(false); } };
  const enviar = async () => {
    if (!envio) return;
    setBusy(true); setMsg("");
    const w = Platform.OS === "web" && envio.canal === "whatsapp" ? (globalThis as any).open("", "_blank") : null;
    try {
      const x = await api<{ url?: string; enviado?: boolean }>(`${url}/carta-enviar`, { method: "POST", body: JSON.stringify(envio) });
      if (x.enviado) { w?.close(); setMsg("Enviado pelo WhatsApp do escritório, com o resumo e o link do relatório (vale 7 dias)."); }
      else if (x.url) { if (w) w.location.href = x.url; else await Linking.openURL(x.url); setMsg("WhatsApp aberto com o resumo e o link do relatório (vale 7 dias)."); }
      else setMsg("E-mail enviado com o resumo e o link do relatório (vale 7 dias).");
    } catch (e) { w?.close(); setMsg(erroTxt(e)); } finally { setBusy(false); }
  };
  const aplicar = (x: Plano) => { setD(x); setCens(x.cenarios_cfg); setDesejado(x.valor_desejado || 0); setAtr(x.atraso_cfg ? { de: x.atraso_cfg.de, ate: x.atraso_cfg.ate, sal: x.atraso_cfg.salario || 0 } : { de: "", ate: "", sal: 0 }); };
  const carregar = useCallback(() => { api<Plano>(url).then(aplicar).catch((e) => setErro(erroTxt(e))); }, [url]);
  useEffect(carregar, [carregar]);
  const salvar = async (lista: Cen[]) => {
    const okDe = /^\d{2}\/\d{4}$/.test(atr.de), okAte = /^\d{2}\/\d{4}$/.test(atr.ate);
    if (okDe !== okAte || ((atr.de || atr.ate) && !(okDe && okAte))) { setErro("Para os atrasados, informe De e Até no formato MM/AAAA (ou deixe os dois vazios)."); return; }
    if (okDe && okAte && `${atr.de.slice(3)}${atr.de.slice(0, 2)}` > `${atr.ate.slice(3)}${atr.ate.slice(0, 2)}`) { setErro("O mês inicial dos atrasados precisa vir antes do final."); return; }
    setBusy(true); setErro("");
    try { aplicar(await api<Plano>(url, { method: "PUT", body: JSON.stringify({ cenarios: lista, valor_desejado: desejado || null, atraso: /^\d{2}\/\d{4}$/.test(atr.de) && /^\d{2}\/\d{4}$/.test(atr.ate) ? { de: atr.de, ate: atr.ate, salario: atr.sal } : null }) })); } catch (e) { setErro(erroTxt(e)); } finally { setBusy(false); }
  };
  const mudar = (i: number, p: Partial<Cen>) => setCens((l) => l.map((c, k) => (k === i ? { ...c, ...p } : c)));
  if (!d) return erro ? <Text style={s.erro}>{erro}</Text> : <ActivityIndicator color={colors.brandPrimary} />;
  const res = d.resultados;
  const melhor = res.reduce<Res | null>((a, r) => (r.maior && (!a?.maior || r.maior.valor! > a.maior.valor!) ? r : a), null);
  const primeiro = res.reduce<Res | null>((a, r) => (r.primeira && (!a?.primeira || r.primeira.ordem < a.primeira.ordem) ? r : a), null);

  return (
    <View style={{ gap: spacing.md }} testID="planejamento">
      <View style={s.hero}>
        <Text style={s.heroT}>Quando você vai se aposentar</Text>
        <Text style={s.heroP}>Em 3 passos: confira a situação de hoje, escolha como vai contribuir e veja a data e o valor de cada caminho.</Text>
      </View>
      <Dica termos={["RMI", "DER", "Carência", "Regra de transição", "Fator previdenciário", "Crédito"]} testID="plan-gl" />
      <Passo n={1} titulo="Situação de hoje" sub="Vem do Tempo de contribuição e da Média" feito={!d.falta.length && !!d.tempo_hoje} testID="plan-passo-1">
        <View style={s.linha}>
          <Numero icone="calendar-clock" rotulo="de contribuição" valor={d.tempo_hoje || "—"} testID="plan-hoje-tempo" />
          <Numero icone="cash-multiple" rotulo={d.media_corrigida ? "média corrigida" : "média dos salários"} valor={d.media_hoje ? brl(d.media_hoje) : "—"} testID="plan-hoje-media" />
          {res[0]?.carencia ? <Numero icone="counter" rotulo={`de ${res[0].carencia.necessario} meses de carência`} valor={String(res[0].carencia.hoje)} testID="plan-hoje-carencia" /> : null}
        </View>
        <Lampada texto="Tempo e média são lidos do que já foi lançado (CNIS, carteira, salários). Se algo estiver errado, corrija em Tempo de contribuição ou Média: o planejamento se atualiza sozinho e não gasta crédito." testID="plan-lamp-hoje">
          <Text style={s.p}>Os números estão certos? Toque na lâmpada.</Text>
        </Lampada>
      </Passo>
      {d.falta.length ? (
        <View style={s.card} testID="plan-falta">
          <Text style={s.erro}>Para planejar, informe em Tempo de contribuição: {d.falta.join(", ")}.</Text>
          <Pressable onPress={() => (aoIrTempo ? aoIrTempo() : router.push({ pathname: "/periodos", params: { caso: casoId } } as never))} style={s.bt} testID="plan-ir-periodos" accessibilityRole="button">
            <Text style={s.btT}>Abrir Tempo de contribuição</Text>
          </Pressable>
        </View>
      ) : null}
      {d.sem_salarios && !d.falta.length ? <Text style={s.aviso} testID="plan-sem-salarios">Sem salários lançados: os valores usam só a base de cada cenário. Traga os salários do CNIS em Salários de contribuição para um valor mais fiel.</Text> : null}

      <Passo n={2} titulo="Como vai contribuir" sub="Cada cenário é um caminho possível. Compare até 6." testID="plan-cenarios">
        <Text style={s.lab2}>Atalhos: toque para incluir um cenário pronto</Text>
        <View style={s.chips} testID="plan-atalhos">
          {ATALHOS(d.piso, d.teto).filter((m) => cens.every((c) => c.categoria !== m.categoria || c.salario !== m.salario)).map((m) => (
            <Pressable key={m.nome} disabled={cens.length >= 6} onPress={() => setCens((l) => [...l, { ...m, id: `c${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}` }])} style={[s.atalho, cens.length >= 6 && { opacity: 0.5 }]} testID={`plan-atalho-${m.categoria}-${m.salario}`} accessibilityRole="button">
              <MaterialCommunityIcons name="plus-circle-outline" size={18} color={colors.brandPrimary} />
              <Text style={s.atalhoT}>{m.nome}</Text>
            </Pressable>
          ))}
        </View>
        {cens.map((c, i) => (
          <View key={c.id} style={s.cen} testID={`plan-cen-${i + 1}`}>
            <View style={s.linha}>
              <View style={s.cenNum}><Text style={s.cenNumT}>{i + 1}</Text></View>
              <TextInput value={c.nome} onChangeText={(t) => mudar(i, { nome: t })} style={[s.in, { flex: 1, minWidth: 0 }]} placeholder="Nome do cenário" placeholderTextColor={colors.muted} testID={`plan-cen-${i + 1}-nome`} />
              {cens.length > 1 ? (
                <Pressable onPress={() => setCens((l) => l.filter((_, k) => k !== i))} style={s.x} testID={`plan-cen-${i + 1}-remover`} accessibilityRole="button" accessibilityLabel="Remover cenário">
                  <MaterialCommunityIcons name="trash-can-outline" size={22} color={colors.error} />
                </Pressable>
              ) : null}
            </View>
            <Text style={s.lab2}>Forma de contribuir</Text>
            <EscolhaLampada opcoes={d.categorias} valor={c.categoria} onEscolher={(id) => mudar(i, { categoria: id })} ajuda={AJUDA_CATEGORIA} testID={`plan-cen-${i + 1}-cat`} />
            {["individual", "empregado"].includes(c.categoria) ? (
              <Lampada texto={`Valor sobre o qual a contribuição é calculada, entre o mínimo (${brl(d.piso)}) e o teto (${brl(d.teto)}). Quanto maior, maior a média e a aposentadoria, mas a guia também sobe.`} testID={`plan-cen-${i + 1}-lamp-sal`}>
                <Text style={s.lab2}>Salário de contribuição (R$)</Text>
                <CampoValor key={`${c.id}-${c.categoria}`} valor={c.salario} onValor={(v) => mudar(i, { salario: v })} style={s.in}
                  placeholder={`entre ${brl(d.piso)} e ${brl(d.teto)}`} testID={`plan-cen-${i + 1}-salario`} />
              </Lampada>
            ) : null}
            {c.categoria !== "parar" && c.categoria !== "empregado" ? (
              <>
                <Text style={s.lab2}>De quanto em quanto tempo paga</Text>
                <EscolhaLampada opcoes={d.periodicidades || []} valor={c.periodicidade || "mensal"} onEscolher={(id) => mudar(i, { periodicidade: id })} ajuda={AJUDA_PERIODO} testID={`plan-cen-${i + 1}-per`} />
              </>
            ) : null}
          </View>
        ))}
        {cens.length < 6 ? (
          <Pressable onPress={() => setCens((l) => [...l, { id: `c${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`, nome: "Novo cenário", categoria: "individual", salario: d.piso }])} style={s.bt2} testID="plan-add" accessibilityRole="button">
            <Text style={s.bt2T}>+ Cenário em branco</Text>
          </Pressable>
        ) : null}
      </Passo>

      <Passo n={3} titulo="Metas e ajustes (opcional)" sub="Deixe em branco se não precisar" feito={!!desejado || !!atr.de} testID="plan-passo-3">
        <Recolhivel titulo="Quanto quer receber" icone="target" resumo={desejado ? `Meta: ${brl(desejado)}` : "O app diz quanto contribuir para chegar lá"} inicial={!!d.valor_desejado} testID="plan-desejado">
          <Lampada texto="Digite o valor mensal de aposentadoria que o cliente quer. O app procura o salário de contribuição que leva a esse valor e mostra a data. Se passar do teto do INSS, avisa que não é possível." testID="plan-lamp-meta">
            <Text style={s.p}>Valor de aposentadoria desejado</Text>
          </Lampada>
          <CampoValor key={`des-${d.valor_desejado || 0}`} valor={desejado} onValor={setDesejado} style={s.in} placeholder="Ex.: 3.000,00" testID="plan-desejado-valor" />
        </Recolhivel>
        <Recolhivel titulo="Pagar meses em atraso" icone="calendar-alert" resumo={atr.de ? `${atr.de} a ${atr.ate}` : "Custo e quanto adianta a aposentadoria"} inicial={!!d.atraso_cfg} testID="plan-atraso-form">
          <Lampada texto="Períodos em que trabalhou por conta própria e não recolheu. Até 5 anos atrás paga a guia com multa e juros; antes disso, só com prova do trabalho (indenização). Meses que já contam no tempo são ignorados." testID="plan-lamp-atraso">
            <Text style={s.p}>Informe o período sem contribuição</Text>
          </Lampada>
          <View style={s.linha}>
            <TextInput value={atr.de} onChangeText={(t) => setAtr({ ...atr, de: mm(t) })} placeholder="De MM/AAAA" placeholderTextColor={colors.muted} keyboardType="number-pad" style={[s.in, { flex: 1, minWidth: 110 }]} testID="plan-atraso-de" />
            <TextInput value={atr.ate} onChangeText={(t) => setAtr({ ...atr, ate: mm(t) })} placeholder="Até MM/AAAA" placeholderTextColor={colors.muted} keyboardType="number-pad" style={[s.in, { flex: 1, minWidth: 110 }]} testID="plan-atraso-ate" />
          </View>
          <CampoValor key={`atr-${d.atraso_cfg?.salario || 0}`} valor={atr.sal} onValor={(v) => setAtr((a) => ({ ...a, sal: v }))} style={s.in} placeholder="Salário de cada mês (vazio = mínimo)" testID="plan-atraso-salario" />
        </Recolhivel>
        {d.complementacao ? <Text style={s.p} testID="plan-comp-aviso">💡 Há {d.complementacao.meses} mês(es) pagos abaixo do mínimo: o custo para complementar aparece no resultado.</Text> : null}
      </Passo>

      <Pressable onPress={() => salvar(cens)} disabled={busy} style={[s.btG, busy && { opacity: 0.7 }]} testID="plan-calcular" accessibilityRole="button">
        {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <MaterialCommunityIcons name="calculator-variant-outline" size={24} color={colors.onBrandPrimary} />}
        <Text style={s.btT}>{busy ? "Calculando…" : "Calcular os cenários"}</Text>
      </Pressable>
      {erro ? <Text style={s.erro}>{erro}</Text> : null}
      {JSON.stringify(cens) !== JSON.stringify(d.cenarios_cfg) ? <Text style={s.aviso} testID="plan-desatualizado">💡 Você mudou os cenários: toque em “Calcular os cenários” para atualizar o resultado abaixo.</Text> : null}

      {melhor?.maior ? (
        <View style={s.melhor} testID="plan-melhor">
          <MaterialCommunityIcons name="trophy-outline" size={28} color={colors.onReportAccent} />
          <View style={{ flex: 1 }}>
            <Text style={s.melhorR}>Melhor valor: {melhor.nome}</Text>
            <Text style={s.melhorV}>{brl(melhor.maior.valor || 0)} por mês</Text>
            <Text style={s.melhorR}>{melhor.maior.data === "já cumpre" ? "Já cumpre" : `A partir de ${melhor.maior.data}`} · {melhor.maior.regra}</Text>
            {primeiro?.primeira ? <Text style={s.melhorR} testID="plan-mais-cedo">Mais cedo: {primeiro.primeira.data} ({primeiro.nome}{primeiro.primeira.valor ? `, ${brl(primeiro.primeira.valor)}` : ""})</Text> : null}
          </View>
        </View>
      ) : null}

      {d.meta ? (
        <View style={[s.card, { borderColor: d.meta.alcanca ? colors.success : colors.warning }]} testID="plan-meta">
          <Text style={s.h2}>Meta: aposentadoria de {brl(d.meta.desejado)}</Text>
          <Text style={s.item}>{d.meta.texto}</Text>
        </View>
      ) : null}
      {d.atraso && !d.atraso.meses ? <Text style={s.aviso} testID="plan-atraso-nada">Os meses informados para pagar em atraso já estão no tempo de contribuição (ou são futuros): não há o que recolher.</Text> : null}
      {d.atraso?.meses ? <EfeitoCard testID="plan-atraso" titulo={`Pagar ${d.atraso.meses} mês(es) em atraso (${d.atraso_cfg?.de} a ${d.atraso_cfg?.ate})`}
        custo={`Custo estimado ${brl(d.atraso.custo)} (${brl(d.atraso.principal)} + ${brl(d.atraso.acrescimos)} de multa e juros)${d.atraso.fora.length ? ` · ${d.atraso.fora.length} mês(es) com mais de 5 anos ficam para indenização` : ""}${d.atraso.ja_contados?.length ? ` · ${d.atraso.ja_contados.length} mês(es) já estão no tempo e ficaram de fora` : ""}${d.atraso.futuros?.length ? ` · ${d.atraso.futuros.length} mês(es) futuros ignorados` : ""}`} e={d.atraso} /> : null}
      {d.complementacao ? <EfeitoCard testID="plan-complementacao" titulo={`Complementar ${d.complementacao.meses} mês(es) abaixo do mínimo`}
        custo={`Diferença até o mínimo ${brl(d.complementacao.diferenca)} · custo ${brl(d.complementacao.custo_75)} (7,5%) ou ${brl(d.complementacao.custo_20)} (20%) · ${d.complementacao.competencias.slice(0, 6).join(", ")}${d.complementacao.meses > 6 ? "…" : ""}`} e={d.complementacao} /> : null}
      {res.some((r) => r.maior?.valor) ? <GraficoCenarios res={res} /> : null}
      {res.length ? (
        <View style={s.card} testID="plan-comparativo">
          <Text style={s.h}>Resultado de cada cenário</Text>
          <Lampada texto="1ª aposentadoria é a data mais cedo em que alguma regra é cumprida. Maior valor é a regra que paga mais, mesmo que demore. Abra as regras e toque em “Escolher e avisar” para o app lembrar 3 meses antes." testID="plan-lamp-res">
            <Text style={s.p}>Como ler este quadro</Text>
          </Lampada>
          {res.map((r, i) => (
            <View key={r.id} style={[s.res, melhor?.id === r.id && s.resOn]} testID={`plan-res-${i + 1}`}>
              <Text style={s.lab}>{r.nome}{melhor?.id === r.id ? " · maior valor" : ""}</Text>
              <Text style={s.p}>{r.categoria_texto}{r.mensal ? ` · paga ${brl(r.mensal)} por mês` : ""}</Text>
              {r.pagamento_texto ? <Text style={s.p} testID={`plan-res-${i + 1}-pagamento`}>{r.pagamento_texto}</Text> : null}
              {r.carencia ? <Text style={[s.p, r.carencia.falta ? { color: colors.warning, fontWeight: "700" } : null]} testID={`plan-res-${i + 1}-carencia`}>{r.carencia.falta ? "⚠ " : "✓ "}{r.carencia.texto}</Text> : null}
              <Text style={s.item}>1ª aposentadoria: {r.primeira ? `${r.primeira.data} · ${r.primeira.regra} · ${r.primeira.valor ? brl(r.primeira.valor) : "—"}` : "nenhuma regra cumprida neste cenário"}</Text>
              {r.maior ? <Text style={s.item}>Maior valor: {brl(r.maior.valor || 0)} {r.maior.data === "já cumpre" ? "(já cumpre)" : `em ${r.maior.data}`} ({r.maior.regra}){r.maior.custo_ate ? ` · contribui ${brl(r.maior.custo_ate)} até lá` : ""}{r.maior.retorno_meses ? ` · recupera em ${r.maior.retorno_meses} meses de benefício` : ""}</Text> : null}
              <Pressable onPress={() => setAberto(aberto === r.id ? "" : r.id)} style={s.lnk} testID={`plan-res-${i + 1}-detalhe`} accessibilityRole="button">
                <Text style={s.lnkT}>{aberto === r.id ? "Ocultar regras" : `Ver as ${r.regras.length} regras`}</Text>
              </Pressable>
              {aberto === r.id ? r.regras.map((g, k) => {
                const marcada = d.alvo?.cenario === r.id && d.alvo?.regra === g.regra;
                return (
                  <View key={g.regra} style={s.linhaRegra}>
                    <Text style={[s.p, { flex: 1 }]}>• {g.regra}: {g.data}{g.idade ? ` (idade ${g.idade})` : ""} · {g.valor ? brl(g.valor) : "—"}{g.custo_ate ? ` · contribui ${brl(g.custo_ate)}` : ""}{g.carencia_texto ? ` · ${g.carencia_texto}` : ""}</Text>
                    {g.data !== "já cumpre" ? (
                      <Pressable onPress={() => (marcada ? tirarAlvo() : marcarAlvo(r.id, g.regra))} disabled={busy} style={[s.chip, marcada && s.chipOn]} testID={`plan-res-${i + 1}-alvo-${k + 1}`} accessibilityRole="button">
                        <Text style={[s.chipT, marcada && s.chipTOn]}>{marcada ? "✓ Escolhida" : "Escolher e avisar"}</Text>
                      </Pressable>
                    ) : null}
                  </View>
                );
              }) : null}
            </View>
          ))}
          <Pressable onPress={async () => setErro(await abrirRelatorio(`${url}/relatorio-link`))} style={s.bt} testID="plan-pdf" accessibilityRole="button">
            <Text style={s.btT}>Relatório em PDF para o cliente</Text>
          </Pressable>
          <Text style={s.p} testID="plan-revisao">🔁 O app avisa para refazer este planejamento daqui a 1 ano ou quando a lei mudar.</Text>
          <View style={s.cen} testID="plan-alerta">
            <Text style={s.lab}>Aviso da aposentadoria</Text>
            {d.alvo ? (
              <Text style={s.item} testID="plan-alvo">Regra escolhida: {d.alvo.regra} em {d.alvo.data} ({d.alvo.cenario_nome}). {d.alvo.avisado_em ? "Aviso já enviado." : `Aviso 3 meses antes, no app${d.alvo.email ? ` e para ${d.alvo.email}` : " (sem e-mail do cliente)"}.`}</Text>
            ) : <Text style={s.p}>Abra as regras de um cenário e toque em “Escolher e avisar”: 3 meses antes de cumprir, o aviso chega no app e por e-mail ao cliente.</Text>}
            <View style={s.linha}>
              <TextInput value={emailAlvo} onChangeText={setEmailAlvo} placeholder="E-mail do cliente (opcional)" placeholderTextColor={colors.muted}
                autoCapitalize="none" keyboardType="email-address" style={[s.in, { flex: 1, minWidth: 0 }]} testID="plan-alvo-email" />
              {d.alvo ? (
                <Pressable onPress={() => marcarAlvo(d.alvo!.cenario, d.alvo!.regra)} disabled={busy || !emailAlvo.trim()} style={[s.bt2, !emailAlvo.trim() && { opacity: 0.5 }]} testID="plan-alvo-email-salvar" accessibilityRole="button">
                  <Text style={s.bt2T}>Salvar e-mail</Text>
                </Pressable>
              ) : null}
            </View>
            {msg && !envioMsgVisivel(msg) ? <Text style={s.item} testID="plan-msg">{msg}</Text> : null}
          </View>
          <View style={s.cen} testID="plan-carta">
            <Text style={s.lab}>Enviar ao cliente: resumo dos cenários e melhor data</Text>
            <View style={s.linha}>
              {(["whatsapp", "email"] as const).map((c) => (
                <Pressable key={c} onPress={() => setEnvio({ canal: c, destino: envio?.canal === c ? envio.destino : "" })} style={[s.chip, envio?.canal === c && s.chipOn]} testID={`plan-enviar-${c}`} accessibilityRole="button">
                  <Text style={[s.chipT, envio?.canal === c && s.chipTOn]}>{c === "whatsapp" ? "Pelo WhatsApp" : "Por e-mail"}</Text>
                </Pressable>
              ))}
            </View>
            {envio ? (
              <View style={s.linha}>
                <TextInput value={envio.destino} onChangeText={(t) => setEnvio({ ...envio, destino: t })} autoCapitalize="none" keyboardType={envio.canal === "email" ? "email-address" : "phone-pad"}
                  placeholder={envio.canal === "email" ? "E-mail do cliente" : "WhatsApp com DDD"} placeholderTextColor={colors.muted} style={[s.in, { flex: 1, minWidth: 0 }]} testID="plan-enviar-destino" />
                <Pressable onPress={enviar} disabled={busy} style={s.bt} testID="plan-enviar-ok" accessibilityRole="button"><Text style={s.btT}>{busy ? "…" : "Enviar"}</Text></Pressable>
              </View>
            ) : null}
          </View>
          {envioMsgVisivel(msg) ? <Text style={s.item} testID="plan-enviar-msg">{msg}</Text> : null}
        </View>
      ) : null}
      {d.avisos.map((a) => <Text key={a} style={s.p}>{a}</Text>)}
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  h2: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  item: { fontSize: fontSize.sm, color: colors.onSurface, lineHeight: 20 },
  lab: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  aviso: { fontSize: fontSize.sm, color: colors.warning, fontWeight: "700" },
  erro: { fontSize: fontSize.sm, fontWeight: "700", color: colors.error },
  cen: { gap: spacing.xs, padding: spacing.sm, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary },
  in: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.sm, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surface },
  graf: { flexDirection: "row", alignItems: "flex-end", gap: spacing.sm, minHeight: 220 },
  gCol: { flex: 1, alignItems: "center", gap: 4, minWidth: 0 },
  gTrilho: { width: "70%", height: 150, justifyContent: "flex-end", borderRadius: radius.sm, backgroundColor: colors.surfaceSecondary, overflow: "hidden" },
  gBarra: { width: "100%", borderTopLeftRadius: radius.sm, borderTopRightRadius: radius.sm },
  gV: { fontSize: 12, fontWeight: "800", color: colors.onSurface },
  gD: { fontSize: 12, fontWeight: "700", color: colors.brandPrimary },
  gN: { fontSize: 11, color: colors.muted, textAlign: "center" },
  chips: { flexDirection: "row", flexWrap: "wrap", gap: spacing.xs },
  chip: { minHeight: 44, justifyContent: "center", paddingHorizontal: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface, maxWidth: "100%" },
  chipOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  chipT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.muted },
  chipTOn: { color: colors.onBrandPrimary },
  linha: { flexDirection: "row", alignItems: "center", gap: spacing.sm, flexWrap: "wrap" },
  linhaRegra: { flexDirection: "row", alignItems: "center", gap: spacing.sm, flexWrap: "wrap" },
  res: { gap: 4, padding: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border },
  resOn: { borderColor: colors.brandPrimary, borderWidth: 2 },
  bt: { minHeight: 48, justifyContent: "center", alignItems: "center", borderRadius: radius.md, backgroundColor: colors.brandPrimary, paddingHorizontal: spacing.md },
  btT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onBrandPrimary, textAlign: "center" },
  bt2: { minHeight: 48, justifyContent: "center", alignItems: "center", borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandPrimary, paddingHorizontal: spacing.md },
  bt2T: { fontSize: fontSize.base, fontWeight: "800", color: colors.brandPrimary },
  hero: { gap: spacing.xs, padding: spacing.md, borderRadius: radius.lg, backgroundColor: colors.header, borderBottomWidth: 4, borderBottomColor: colors.headerAccent },
  heroT: { fontSize: fontSize.xl, fontWeight: "800", color: colors.onHeader },
  heroP: { fontSize: fontSize.sm, color: colors.onHeader, lineHeight: 20 },
  lab2: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onSurface },
  atalho: { flexDirection: "row", alignItems: "center", gap: 4, minHeight: 44, paddingHorizontal: spacing.sm, borderRadius: radius.pill, borderWidth: 1, borderStyle: "dashed", borderColor: colors.brandPrimary, backgroundColor: colors.brandTertiary },
  atalhoT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.brandPrimary },
  cenNum: { width: 30, height: 30, borderRadius: 15, alignItems: "center", justifyContent: "center", backgroundColor: colors.brandSecondary },
  cenNumT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onBrandSecondary },
  x: { minWidth: 44, minHeight: 44, alignItems: "center", justifyContent: "center" },
  btG: { flexDirection: "row", gap: spacing.sm, minHeight: 56, justifyContent: "center", alignItems: "center", borderRadius: radius.lg, backgroundColor: colors.brandPrimary, paddingHorizontal: spacing.md },
  melhor: { flexDirection: "row", gap: spacing.sm, alignItems: "center", padding: spacing.md, borderRadius: radius.lg, backgroundColor: colors.reportAccent },
  melhorV: { fontSize: fontSize.xl, fontWeight: "800", color: colors.onReportAccent },
  melhorR: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onReportAccent },
  lnk: { minHeight: 44, justifyContent: "center", alignSelf: "flex-start" },
  lnkT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary },
});
