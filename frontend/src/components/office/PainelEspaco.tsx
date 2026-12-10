import { useCallback, useState } from "react";
import { UsoIaCard } from "@/src/components/office/UsoIaCard";
import { ActivityIndicator, Linking, Pressable, StyleSheet, Text, View } from "react-native";
import { router, useFocusEffect } from "expo-router";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { compraNoApp } from "@/src/utils/compras";
import { abrirPagamento } from "@/src/utils/pagamento";

const COR: Record<string, string> = { vencido: colors.onSurface, urgente: colors.error, atencao: colors.warning, no_prazo: colors.success };
const dt = (iso: string) => iso.split("-").reverse().join("/");

/** Painel do espaço: prazos de defesa dos autos (do mais urgente ao mais distante), processos do mês e usuários conectados. */
export function PainelEspaco() {
  const [p, setP] = useState<any>(null);
  const [proc, setProc] = useState<any>(null);
  const [seats, setSeats] = useState<any>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [sub, setSub] = useState<any>(null);
  const [teste, setTeste] = useState<any>(null);
  const load = useCallback(() => {
    // os usuários conectados são lidos depois das outras chamadas, que registram quem está usando agora
    Promise.allSettled([api<any>("/office/prazos-autos").then(setP).catch(() => setP({ prazos: [] })), api<any>("/office/processos").then(setProc).catch(() => setProc(null))])
      .then(() => api<any>("/office/seats").then(setSeats).catch(() => setSeats(null)));
    api<any>("/office/billing").then((b) => setSub(b.assinatura || null)).catch(() => setSub(null));
    api<any>("/espaco/teste-gratis").then(setTeste).catch(() => setTeste(null));
  }, []);
  useFocusEffect(load);

  const encerrar = async (uid: string) => {
    setMsg(null);
    try { await api(`/office/seats/sessions/${uid}/close`, { method: "POST" }); load(); }
    catch (e: any) { setMsg(msgErro(e, "Não foi possível encerrar a sessão.")); }
  };

  if (p === null) return <ActivityIndicator color={colors.brandPrimary} />;
  return (
    <View style={{ gap: spacing.md }}>
      {sub?.bloqueado || sub?.aviso_cobranca ? (
        <View style={[s.card, { borderColor: sub.bloqueado ? colors.error : colors.warning }]} testID="painel-cobranca">
          <Text style={[s.h, sub.bloqueado && { color: colors.error }]}>{sub.bloqueado ? "Uso dos serviços bloqueado" : sub.aviso_cobranca.titulo}</Text>
          <Text style={s.small}>{sub.aviso_cobranca?.texto || "A assinatura está com atraso. Você continua entrando, vendo e baixando o que já fez."}</Text>
          {compraNoApp() && sub.aviso_cobranca?.invoice_url ? <Pressable testID="painel-cobranca-pagar" onPress={() => abrirPagamento(sub.aviso_cobranca.invoice_url)} style={s.pay} accessibilityRole="button"><Text style={s.payT}>Pagar agora</Text></Pressable> : null}
        </View>
      ) : null}
      <UsoIaCard />
      {teste?.disponivel && !sub?.ilimitado ? (
        <Pressable testID="painel-teste-gratis" onPress={() => router.push(`/espaco-servico/${teste.slug}` as any)} style={[s.card, { borderColor: colors.brandPrimary }]} accessibilityRole="button">
          <Text style={s.h}>Seu teste grátis</Text>
          <Text style={s.small}>Use {teste.nome} uma vez sem custo para conhecer o Aposentei!.</Text>
        </Pressable>
      ) : null}
      {p.prazos.length ? (
        <View style={s.card} testID="painel-prazos">
          <Text style={s.h}>Prazos de defesa dos autos</Text>
          {p.prazos.map((x: any) => (
            <Pressable key={x.numero} testID={`prazo-${x.numero}`} onPress={() => router.push("/espaco-servico/mapa-auto-infracao" as any)} style={s.row} accessibilityRole="button">
              <View style={[s.dot, { backgroundColor: COR[x.situacao] }]} />
              <View style={{ flex: 1 }}>
                <Text style={s.t}>{x.contribuinte || "Auto"} · nº {x.numero}</Text>
                <Text style={s.small}>Impugnar até {dt(x.prazo)} · {x.faltam < 0 ? `vencido há ${-x.faltam} dia(s)` : x.faltam === 0 ? "vence hoje" : `faltam ${x.faltam} dia(s)`}</Text>
              </View>
            </Pressable>
          ))}
        </View>
      ) : null}
      {proc?.limite ? (
        <View style={s.card} testID="painel-processos">
          <Text style={s.h}>Processos do mês</Text>
          <Text style={[s.small, proc.alerta_80 && { color: colors.warning, fontWeight: "700" }]}>{proc.texto}{proc.alerta_80 && !proc.excedente ? " · você já usou 80% do plano." : ""}</Text>
        </View>
      ) : null}
      {seats ? (
        <View style={s.card} testID="painel-assentos">
          <Text style={s.h}>Usuários conectados: {seats.ocupados} de {seats.limite}</Text>
          {seats.sessoes.map((x: any) => (
            <View key={x.user_id} style={s.row}>
              <Text style={[s.small, { flex: 1 }]}>{x.nome || x.email}{x.voce ? " (você)" : ""}</Text>
              {seats.pode_gerir && !x.voce ? <Pressable testID={`assento-encerrar-${x.user_id}`} onPress={() => encerrar(x.user_id)} style={s.out} accessibilityRole="button"><Text style={s.outT}>Encerrar</Text></Pressable> : null}
            </View>
          ))}
          <Text style={s.small}>Usuário extra: R$ {Number(seats.preco_assento_extra).toFixed(2).replace(".", ",")} por mês, em Conta &gt; Plano.</Text>
          {msg ? <Text style={[s.small, { color: colors.error }]}>{msg}</Text> : null}
        </View>
      ) : null}
    </View>
  );
}

const s = StyleSheet.create({
  card: { padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, gap: spacing.sm, backgroundColor: colors.surface },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  small: { fontSize: fontSize.sm, lineHeight: 20, color: colors.muted },
  row: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 48 },
  dot: { width: 12, height: 12, borderRadius: 6 },
  out: { minHeight: 44, paddingHorizontal: spacing.md, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.error, justifyContent: "center" },
  outT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.error },
  pay: { minHeight: 48, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  payT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onBrandPrimary },
});
