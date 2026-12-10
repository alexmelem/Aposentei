import { useCallback, useState } from "react";
import { ActivityIndicator, Linking, Platform, Pressable, RefreshControl, ScrollView, StyleSheet, Text, View } from "react-native";
import { Stack, useFocusEffect, useRouter } from "expo-router";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { API_URL, api, getToken } from "@/src/utils/api";
import { FuncaoCard, Sugestoes } from "@/src/components/funcoes/FuncaoCard";
import { PagarJuntos } from "@/src/components/funcoes/PagarJuntos";
import { CreditosAviso } from "@/src/components/funcoes/CreditosAviso";
import { CancelarAssinatura } from "@/src/components/funcoes/CancelarAssinatura";
import { ProximoPasso } from "@/src/components/funcoes/ProximoPasso";
import { COMPRA_NO_APP } from "@/src/utils/compras";

/** Minhas funções: tudo o que foi contratado, o andamento e o próximo passo; no profissional, organizado por cliente ou caso. */
export default function MinhasFuncoes() {
  const router = useRouter();
  const insets = useSafeAreaInsets();
  const [d, setD] = useState<any>(null);
  const [pro, setPro] = useState(false);
  const [tok, setTok] = useState("");
  const [aberto, setAberto] = useState<string | null>(null);
  const load = useCallback(() => {
    setD(null);
    getToken().then((t) => setTok(t || ""));
    (async () => {
      const esp = await api<any>("/espacos").catch(() => null);
      const prof = !!esp?.espacos?.find((e: any) => e.atual && e.tipo !== "consumidor");
      setPro(prof);
      if (prof && Platform.OS !== "web") { setD({ nativo: true }); return; }  // Regra 07: o app só opera o espaço consumidor
      setD(await api<any>(prof ? "/espaco/funcoes" : "/minhas-funcoes"));
    })().catch(() => setD(false));
  }, []);
  useFocusEffect(load);
  const pl = d?.plano;
  return (
    <ScrollView style={s.root} contentContainerStyle={[s.body, { paddingTop: insets.top + spacing.md }]} refreshControl={<RefreshControl refreshing={false} onRefresh={load} />} testID="minhas-funcoes">
      <Stack.Screen options={{ title: "Meu caso" }} />
      {d === null ? <ActivityIndicator color={colors.brandPrimary} /> : d === false ? <Text style={s.p}>Não foi possível carregar. Puxe para tentar de novo.</Text> : d.nativo ? (
        <View style={s.card}>
          <Text style={s.t}>Funções do escritório</Text>
          <Text style={s.p}>O acompanhamento dos casos do seu espaço profissional fica no site.</Text>
          <Pressable testID="funcoes-abrir-site" onPress={() => Linking.openURL(`${API_URL}/api/web/minhas-funcoes`)} style={s.btn} accessibilityRole="button"><Text style={s.btnT}>Abrir no site</Text></Pressable>
        </View>
      ) : (<>
        <View style={s.card} testID="funcoes-plano">
          <Text style={s.t}>Seu plano</Text>
          <Text style={s.p}>{pl?.nome ? `${pl.nome}${pl.teste_24h ? " (teste de 24 horas)" : ""}${pl.renova ? ` · renova em ${new Date(pl.renova).toLocaleDateString("pt-BR")}` : ""}` : "Sem assinatura: você paga só o serviço que usar."}</Text>
          {pl?.adicionais?.filter((a: any) => a.ativo).map((a: any) => (
            <Text key={a.chave} style={s.p} testID={`funcoes-adicional-${a.chave}`}>✓ {a.nome} (ativo)</Text>
          ))}
          {pl?.uso ? <Text style={s.p} testID="funcoes-creditos">Créditos do mês: {pl.uso.usados} usados de {pl.uso.limite} · restam {pl.uso.restante}</Text> : null}
          {pl?.cancelada ? <Text style={[s.p, { color: colors.warning, fontWeight: "700" }]} testID="funcoes-plano-cancelada">Assinatura cancelada{pl.renova ? `: acesso até ${new Date(pl.renova).toLocaleDateString("pt-BR")}` : ""}. Nada mais será cobrado.</Text> : null}
          {COMPRA_NO_APP ? <Pressable testID="funcoes-gerenciar-plano" onPress={() => router.push((pl?.gerenciar || "/planos") as any)} style={s.btnO} accessibilityRole="button"><Text style={s.btnOT}>{pl?.nome ? "Gerenciar plano e adicionais" : "Ver planos"}</Text></Pressable> : null}
          {pl?.pode_cancelar ? <CancelarAssinatura id="funcoes-plano" url={pro ? "/office/assinatura/cancelar" : `/assinaturas/${pl.pedido_id}/cancelar`} acessoAte={pl.renova} onDone={load} /> : null}
          {pro && pl?.cancelada ? (
            <Pressable testID="funcoes-plano-reativar" onPress={() => api("/office/assinatura/reativar", { method: "POST" }).then(load).catch(() => {})} style={s.btnO} accessibilityRole="button"><Text style={s.btnOT}>Desfazer cancelamento</Text></Pressable>
          ) : null}
        </View>
        {pl?.ativo ? (
          <Pressable testID="funcoes-avisos" onPress={() => router.push("/notifications")} style={s.btnO} accessibilityRole="button">
            <Text style={s.btnOT}>Avisos de acompanhamento (no app e no celular)</Text>
          </Pressable>
        ) : null}
        {!pro && pl?.creditos_baixos && pl?.pacotes?.length ? <CreditosAviso uso={pl.uso} pacotes={pl.pacotes} onDone={load} /> : null}
        {!pro ? (<>
          <ProximoPasso itens={d.itens} />
          <PagarJuntos itens={d.itens} onDone={load} />
          {d.itens.length ? d.itens.map((f: any) => <FuncaoCard key={f.slug} f={f} pro={false} tok={tok} sugestoes={f.resultados?.length ? d.sugestoes.filter((x: any) => x.por_causa_de === f.nome) : []} plano={!!pl?.ativo} onDone={load} />) : (
            <View style={s.card}><Text style={s.p}>Você ainda não contratou nenhum serviço. Comece pelo diagnóstico grátis.</Text>
              <Pressable testID="funcoes-comecar" onPress={() => router.push("/servico/diagnostico-caso" as any)} style={s.btn} accessibilityRole="button"><Text style={s.btnT}>Fazer o diagnóstico grátis</Text></Pressable></View>
          )}
        </>) : (<>
          <Text style={s.lbl}>Por cliente ou caso</Text>
          {d.casos.length ? d.casos.map((c: any) => (
            <View key={c.case_id} style={s.card} testID={`funcoes-caso-${c.case_id}`}>
              <Pressable onPress={() => setAberto(aberto === c.case_id ? null : c.case_id)} style={{ minHeight: 44, gap: 2 }} accessibilityRole="button" testID={`funcoes-caso-${c.case_id}-abrir`}>
                <Text style={s.t}>{c.titulo}{c.cliente ? ` · ${c.cliente}` : ""} {aberto === c.case_id ? "▴" : "▾"}</Text>
                <Text style={s.p}>{c.funcoes.length ? `${c.funcoes.length} serviço(s) usado(s)` : "Nenhum serviço usado ainda"}</Text>
              </Pressable>
              {aberto === c.case_id ? (<>
                {c.funcoes.map((f: any) => <FuncaoCard key={f.slug} f={f} pro tok={tok} sugestoes={c.sugestoes.filter((x: any) => x.por_causa_de === f.nome)} />)}
                {c.funcoes.length ? null : <Sugestoes lista={c.sugestoes} pro titulo="Para começar este caso" />}
              </>) : null}
            </View>
          )) : <View style={s.card}><Text style={s.p}>Nenhum caso ainda. Crie um caso no escritório para organizar os serviços por cliente.</Text></View>}
          {d.sem_caso?.funcoes?.length ? (
            <View style={s.card}>
              <Text style={s.t}>Sem caso vinculado</Text>
              {d.sem_caso.funcoes.map((f: any) => <FuncaoCard key={f.slug} f={f} pro tok={tok} />)}
            </View>
          ) : null}
        </>)}
      </>)}
    </ScrollView>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surfaceSecondary },
  body: { padding: spacing.md, gap: spacing.md, paddingBottom: spacing.xl, width: "100%", maxWidth: 1200, alignSelf: "center" },
  card: { backgroundColor: colors.surface, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, padding: spacing.md, gap: spacing.sm },
  t: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  lbl: { fontSize: fontSize.sm, fontWeight: "800", color: colors.muted, textTransform: "uppercase" },
  btn: { minHeight: 48, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
  btnO: { minHeight: 48, borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.md, paddingVertical: spacing.sm },
  btnOT: { fontSize: fontSize.base, fontWeight: "700", color: colors.brandPrimary, textAlign: "center", lineHeight: 22 },
});
