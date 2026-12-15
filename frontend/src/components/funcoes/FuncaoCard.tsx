import { useState } from "react";
import { ActivityIndicator, Linking, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { useRouter } from "expo-router";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { API_URL, api } from "@/src/utils/api";
import { CancelarAssinatura } from "./CancelarAssinatura";
import { compraNoApp } from "@/src/utils/compras";
import { abrirPagamento } from "@/src/utils/pagamento";
import { BotaoAcao } from "@/src/components/BotaoAcao";

/** Um serviço contratado: andamento, próximo passo, resultados (abrir, baixar, enviar por e-mail) e para onde o resultado segue. */
export function FuncaoCard({ f, pro, tok, sugestoes = [], plano, onDone }: { f: any; pro: boolean; tok: string; sugestoes?: any[]; plano?: boolean; onDone?: () => void }) {
  const router = useRouter();
  const [envio, setEnvio] = useState<string | null>(null);
  const [email, setEmail] = useState("");
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const abrirServico = (slug: string) => router.push(((pro ? "/espaco-servico/" : "/servico/") + slug) as any);
  const arquivo = (u: string) => `${API_URL}${u}${u.includes("?") ? "&" : "?"}token=${encodeURIComponent(tok)}`;
  const enviar = async (x: any) => {
    setMsg(null);
    try {
      const r = await api<any>(pro ? "/espaco/funcoes/reenviar" : "/minhas-funcoes/reenviar", { method: "POST", body: JSON.stringify({ tipo: x.tipo, id: x.id, email: email.trim() || undefined }) });
      setMsg({ ok: true, t: `Enviado para ${r.email}. O link vale por 7 dias.` }); setEnvio(null); setEmail("");
    } catch (e: any) { let m = "Não foi possível enviar agora."; try { m = JSON.parse(e.message).texto || m; } catch {} setMsg({ ok: false, t: m }); }
  };
  const acao = () => {
    if (f.proximo?.acao === "pagar" && f.proximo.url) abrirPagamento(f.proximo.url);
    else if (f.proximo?.acao === "servico" && f.proximo.slug) abrirServico(f.proximo.slug);
    else abrirServico(f.slug);  // documentos e resultado: tudo na página do serviço
  };
  return (
    <View style={s.card} testID={`funcao-${f.slug}`}>
      <Text style={s.t}>{f.nome}</Text>
      <Text style={[s.tag, { color: f.status_rotulo === "Resultado pronto" ? colors.success : colors.brandPrimary }]}>{f.status_rotulo}</Text>
      {f.assinatura ? <Text style={s.p}>Assinatura {f.assinatura.periodicidade} · {f.assinatura.status}{f.assinatura.cancelada && f.assinatura.acesso_ate ? ` · acesso até ${new Date(f.assinatura.acesso_ate).toLocaleDateString("pt-BR")}` : ""}</Text> : null}
      {f.assinatura?.pode_cancelar && !pro ? <CancelarAssinatura id={`funcao-${f.slug}`} url={`/assinaturas/${f.assinatura.pedido_id}/cancelar`} acessoAte={f.assinatura.acesso_ate} onDone={() => router.replace("/minhas-funcoes" as any)} /> : null}
      {f.proximo && f.proximo.acao ? (
        <View style={s.prox} testID={`funcao-${f.slug}-proximo`}>
          <Text style={s.proxL}>Próximo passo{f.proximo.passo ? ` · ${f.proximo.passo} de ${f.proximo.total}` : ""}</Text>
          {f.proximo.passo ? <View style={s.trilha}>{Array.from({ length: f.proximo.total }).map((_, i) => <View key={i} style={[s.seg, i < f.proximo.passo && { backgroundColor: colors.brandPrimary }]} />)}</View> : null}
          <Text style={s.proxT}>{f.proximo.texto}</Text>
          <Pressable testID={`funcao-${f.slug}-proximo-btn`} onPress={acao} style={s.btn} accessibilityRole="button"><Text style={s.btnT}>{f.proximo.botao || "Continuar"}</Text></Pressable>
        </View>
      ) : f.proximo ? (
        <View style={s.prox} testID={`funcao-${f.slug}-proximo`}>
          <Text style={s.proxL}>Próximo passo</Text>
          <Text style={s.proxT}>{f.proximo.texto}</Text>
        </View>
      ) : null}
      {f.resultados?.map((x: any) => (
        <View key={x.id} style={s.res} testID={`funcao-res-${x.id}`}>
          <Text style={[s.p, { color: colors.onSurface, fontWeight: "700" }]}>{x.tipo === "peca" ? `${x.titulo || "Documento"} (versão ${x.versao || 1})` : "Resultado"} · {new Date(x.em).toLocaleDateString("pt-BR")}</Text>
          {x.resumo?.map((l: string, i: number) => <Text key={i} style={s.p}>{l}</Text>)}
          {x.arquivo ? (
            <View style={s.row}>
              <Pressable testID={`funcao-res-${x.id}-abrir`} onPress={() => Linking.openURL(arquivo(x.arquivo))} style={s.btnO} accessibilityRole="button"><Text style={s.btnOT}>Abrir / baixar</Text></Pressable>
              <Pressable testID={`funcao-res-${x.id}-enviar`} onPress={() => setEnvio(envio === x.id ? null : x.id)} style={s.btnO} accessibilityRole="button"><Text style={s.btnOT}>Enviar por e-mail</Text></Pressable>
            </View>
          ) : <Text style={s.p}>Leia e emita o documento no serviço para liberar o download.</Text>}
          {envio === x.id ? (
            <View style={{ gap: spacing.xs }}>
              <TextInput testID={`funcao-res-${x.id}-email`} value={email} onChangeText={setEmail} keyboardType="email-address" autoCapitalize="none" style={s.input}
                placeholder={pro ? "E-mail do cliente" : "Seu e-mail (vazio = e-mail da conta)"} placeholderTextColor={colors.muted} />
              <BotaoAcao testID={`funcao-res-${x.id}-confirmar`} onPress={() => enviar(x)} icon="send-outline" title="Enviar" />
            </View>
          ) : null}
        </View>
      ))}
      {msg ? <Text style={[s.p, { color: msg.ok ? colors.success : colors.error }]} testID={`funcao-${f.slug}-msg`}>{msg.t}</Text> : null}
      {f.usar_em?.length ? (
        <View style={{ gap: spacing.xs }}>
          <Text style={s.lbl}>Usar este resultado em</Text>
          {f.usar_em.map((u: any) => (
            <Pressable key={u.slug} testID={`funcao-${f.slug}-usar-${u.slug}`} onPress={() => abrirServico(u.slug)} style={s.usar} accessibilityRole="button">
              <Text style={[s.p, { color: colors.onSurface, fontWeight: "700" }]}>{u.nome.split(" — ")[0]}{u.contratado ? " ✓" : ""} ›</Text>
              <Text style={s.p}>{u.motivo} Os documentos e a leitura já feitos são reaproveitados.</Text>
            </Pressable>
          ))}
        </View>
      ) : null}
      {f.resultados?.length && sugestoes.length ? <Sugestoes lista={sugestoes} pro={pro} plano={plano} onDone={onDone} titulo="Serviço concluído: combina com este resultado" /> : null}
    </View>
  );
}

const brl = (c: number) => `R$ ${(c / 100).toFixed(2).replace(".", ",")}`;
const FORMAS: [string, string][] = [["PIX", "Pix"], ["BOLETO", "Boleto"], ["CREDIT_CARD", "Cartão"]];

/** Sugestão com contratação em um toque: escolhe a forma e o pagamento abre na hora, sem sair da página. */
function SugestaoItem({ x, pro, plano, onDone }: { x: any; pro: boolean; plano?: boolean; onDone?: () => void }) {
  const router = useRouter();
  const [aberto, setAberto] = useState(false);
  const [busy, setBusy] = useState("");
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const preco = x.modelo === "assinatura" ? x.preco_mensal_centavos : x.preco_centavos;
  const pagar = async (forma: string) => {
    setBusy(forma); setMsg(null);
    try {
      const r = await api<any>(`/servicos/${x.slug}/pedido`, { method: "POST", body: JSON.stringify({ forma, periodicidade: "mensal" }) });
      if (r.status === "pago") { setMsg({ ok: true, t: "Serviço liberado. Ele já aparece nas suas funções." }); setTimeout(() => onDone?.(), 1200); return; }
      if (r.invoice_url) abrirPagamento(r.invoice_url);
      setMsg({ ok: true, t: r.invoice_url ? "Abrimos o pagamento. Assim que for confirmado, o serviço fica liberado aqui." : "Pedido registrado. A equipe envia o link de pagamento." });
      setTimeout(() => onDone?.(), 2500);
    } catch (e: any) {
      const m = String(e?.message || "");
      let t = "Não foi possível abrir o pagamento agora. Tente de novo.";
      try { t = JSON.parse(m).texto || t; } catch {}
      setMsg({ ok: false, t: m === "cpf_obrigatorio" ? "Para pagar, precisamos do seu CPF. Complete em Perfil > Dados pessoais." : m.includes("TE-12") ? "Existe um estorno em análise neste serviço. Contrate de novo quando ele for concluído." : m.includes("SV-02") ? "Você já tem este serviço ativo." : t });
    } finally { setBusy(""); }
  };
  const usarPlano = async () => {
    setBusy("plano"); setMsg(null);
    try { await api<any>(`/servicos/${x.slug}/usar-ilimitado`, { method: "POST" }); setMsg({ ok: true, t: "Liberado pela sua assinatura." }); setTimeout(() => onDone?.(), 1200); }
    catch (e: any) { setMsg({ ok: false, t: String(e?.message || "") === "limite_uso_mes" ? "Os créditos do mês acabaram. Compre um pacote adicional na página da assinatura." : "Não foi possível liberar agora." }); }
    finally { setBusy(""); }
  };
  const contratar = () => {
    if (pro) { router.push(("/espaco-servico/" + x.slug) as any); return; }
    if (x.gratuito) { pagar("PIX"); return; }  // grátis: um toque libera
    setAberto(!aberto);
  };
  return (
    <View style={s.usar} testID={`sugestao-${x.slug}`}>
      <Pressable onPress={() => router.push(((pro ? "/espaco-servico/" : "/previa/") + x.slug) as any)} accessibilityRole="link" testID={`sugestao-${x.slug}-detalhes`} style={{ gap: 2 }}>
        <Text style={[s.p, { color: colors.onSurface, fontWeight: "700" }]}>{x.nome.split(" — ")[0]} ›</Text>
        <Text style={s.p}>{x.porque}{x.por_causa_de ? ` (por causa de: ${x.por_causa_de.split(" — ")[0]})` : ""}</Text>
        {x.resultado ? <Text style={s.p}>O que você ganha: {x.resultado}</Text> : null}
      </Pressable>
      <View style={[s.row, { alignItems: "center" }]}>
        {!pro && !x.gratuito && x.preco_combo_centavos && x.modelo === "assinatura" ? (
          <View style={{ gap: 0, flexGrow: 1, flexShrink: 1, flexBasis: 200, minWidth: 0 }} testID={`sugestao-${x.slug}-combo`}>
            <Text style={[s.p, { textDecorationLine: "line-through" }]}>{brl(x.preco_centavos)}</Text>
            <Text style={s.tag}>{brl(x.preco_combo_centavos)}</Text>
            <Text style={[s.p, { color: colors.success, fontWeight: "700" }]}>{x.combo_pct}% de desconto por já ter {String(x.combo_de).split(" — ")[0]}</Text>
          </View>
        ) : !pro ? <Text style={s.tag}>{x.gratuito ? "Grátis" : preco ? (x.modelo === "assinatura" ? `${brl(preco)}/mês` : "Na assinatura") : ""}</Text> : null}
        {pro || x.gratuito || plano || compraNoApp() ? <Pressable testID={`sugestao-${x.slug}-contratar`} disabled={!!busy} onPress={contratar} style={[s.btn, { flex: 1, minWidth: 160, maxWidth: 320, paddingHorizontal: spacing.md }]} accessibilityRole="button">
          {busy && x.gratuito ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnT}>{pro ? "Usar agora" : x.gratuito ? "Liberar agora" : plano ? (compraNoApp() ? "Liberar ou contratar" : "Liberar") : "Contratar"}</Text>}
        </Pressable> : null}
      </View>
      {aberto ? (
        <View style={{ gap: spacing.xs }} testID={`sugestao-${x.slug}-pagamento`}>
          {plano && !x.gratuito ? (
            <Pressable testID={`sugestao-${x.slug}-plano`} disabled={!!busy} onPress={usarPlano} style={s.btnO} accessibilityRole="button">
              {busy === "plano" ? <ActivityIndicator color={colors.brandPrimary} /> : <Text style={s.btnOT}>Liberar pelo minha assinatura</Text>}
            </Pressable>
          ) : null}
          {x.gratuito ? (
            <Pressable testID={`sugestao-${x.slug}-liberar`} disabled={!!busy} onPress={() => pagar("PIX")} style={s.btnO} accessibilityRole="button">
              {busy ? <ActivityIndicator color={colors.brandPrimary} /> : <Text style={s.btnOT}>Confirmar</Text>}
            </Pressable>
          ) : !compraNoApp() ? null : (<>
            <Text style={s.lbl}>Pagar com</Text>
            <View style={s.row}>
              {FORMAS.map(([f, t]) => (
                <Pressable key={f} testID={`sugestao-${x.slug}-forma-${f}`} disabled={!!busy} onPress={() => pagar(f)} style={[s.btnO, { flex: 1, minWidth: 90 }]} accessibilityRole="button">
                  {busy === f ? <ActivityIndicator color={colors.brandPrimary} /> : <Text style={s.btnOT}>{t}</Text>}
                </Pressable>
              ))}
            </View>
          </>)}
        </View>
      ) : null}
      {msg ? <Text style={[s.p, { color: msg.ok ? colors.success : colors.error, fontWeight: "700" }]} testID={`sugestao-${x.slug}-msg`}>{msg.t}</Text> : null}
    </View>
  );
}

export function Sugestoes({ lista, pro, plano, onDone, titulo }: { lista: any[]; pro: boolean; plano?: boolean; onDone?: () => void; titulo?: string }) {
  if (!lista?.length) return null;
  return (
    <View style={s.card} testID="funcoes-sugestoes">
      <Text style={s.t}>{titulo || "Combina com o que você já usa"}</Text>
      {lista.map((x) => <SugestaoItem key={x.slug} x={x} pro={pro} plano={plano} onDone={onDone} />)}
    </View>
  );
}

const s = StyleSheet.create({
  card: { backgroundColor: colors.surface, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, padding: spacing.md, gap: spacing.sm },
  t: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  lbl: { fontSize: fontSize.sm, fontWeight: "700", color: colors.muted },
  tag: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary },
  prox: { backgroundColor: colors.brandTertiary, borderRadius: radius.sm, padding: spacing.sm, minHeight: 48, gap: spacing.xs },
  trilha: { flexDirection: "row", gap: 4 },
  seg: { flex: 1, height: 6, borderRadius: 3, backgroundColor: colors.border },
  proxL: { fontSize: 16, fontWeight: "800", color: colors.brandPrimary, textTransform: "uppercase" },
  proxT: { fontSize: fontSize.sm, color: colors.onSurface, lineHeight: 20 },
  res: { gap: spacing.xs, paddingTop: spacing.sm, borderTopWidth: 1, borderTopColor: colors.border },
  row: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  usar: { borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, padding: spacing.sm, minHeight: 48, gap: 2, backgroundColor: colors.surfaceSecondary },
  input: { borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, padding: spacing.sm, minHeight: 44, color: colors.onSurface, fontSize: fontSize.sm },
  btn: { minHeight: 48, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
  btnO: { minHeight: 44, borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.md },
  btnOT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.brandPrimary },
});
