import { useCallback, useState } from "react";
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useFocusEffect, useRouter } from "expo-router";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { DocLampada } from "@/src/components/DocLampada";
import { Logo } from "@/src/components/Logo";
import { MarcaEscritorio } from "@/src/components/office/MarcaEscritorio";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { useAuth } from "@/src/utils/auth";

const PASSOS = ["Coleta", "Análise", "Conferência", "Concluído"];

/** Acesso simples do cliente de um escritório: documentos pedidos, andamento de cada serviço e novidades, sem detalhes internos. */
export function ClienteInicio() {
  const router = useRouter();
  const insets = useSafeAreaInsets();
  const { user } = useAuth() as any;
  const [lista, setLista] = useState<any[] | null>(null);
  useFocusEffect(useCallback(() => { api<any[]>("/app/cliente/painel").then(setLista).catch(() => setLista([])); }, []));
  return (
    <ScrollView style={s.root} contentContainerStyle={[s.scroll, { paddingTop: insets.top + spacing.lg }]} testID="cliente-inicio">
      <Logo size={44} horizontal />
      <Text style={s.h1}>{user?.name ? `Olá, ${user.name.split(" ")[0]}.` : "Olá."}</Text>
      <Text style={s.lead}>Aqui você envia os documentos e acompanha o caso que o escritório cuida para você.</Text>
      {lista === null ? <ActivityIndicator color={colors.brandPrimary} /> : !lista.length ? (
        <View style={s.card} testID="cliente-sem-escritorio">
          <Text style={s.t}>Ainda não há escritório ligado ao seu caso</Text>
          <Text style={s.d}>Abra o link do convite que o escritório enviou ou gere um código e passe a ele.</Text>
          <Pressable testID="cliente-compartilhar" onPress={() => router.push("/levar-advogado" as any)} style={s.btn} accessibilityRole="button"><Text style={s.btnT}>Ligar meu caso ao escritório</Text></Pressable>
        </View>
      ) : lista.map((t) => {
        const falta = t.pedidos.filter((p: any) => !p.enviado);
        return (
          <View key={t.transf_id} style={{ gap: spacing.md }} testID={`cliente-caso-${t.transf_id}`}>
            <MarcaEscritorio marca={t.marca} legenda="Escritório que cuida do seu caso" testID={`cliente-marca-${t.transf_id}`} />
            <Text style={s.h2}>{t.escritorio || "Escritório"}</Text>
            {t.pedidos.length ? (
              <View style={[s.card, falta.length && { borderColor: colors.warning, borderWidth: 2 }]} testID="cliente-pedidos">
                <Text style={s.t}>{falta.length ? `O escritório pediu ${falta.length} documento(s)` : "Todos os documentos pedidos foram enviados"}</Text>
                {t.nota ? <Text style={s.d}>Recado: {t.nota}</Text> : null}
                {t.pedidos.map((p: any) => (
                  <View key={p.kind} style={s.pedido} testID={`cliente-pedido-${p.kind}`}>
                    <View style={s.row}>
                      <MaterialCommunityIcons name={p.enviado ? "check-circle" : "alert-circle-outline"} size={22} color={p.enviado ? colors.success : colors.warning} />
                      <Text style={[s.t, { flex: 1 }]}>{p.label}</Text>
                      {p.enviado ? <Text style={[s.d, { color: colors.success }]}>Enviado</Text> : (
                        <Pressable testID={`cliente-enviar-${p.kind}`} onPress={() => router.push({ pathname: "/documents", params: { kind: p.kind } } as any)} style={s.mini} accessibilityRole="button"><Text style={s.miniT}>Enviar</Text></Pressable>
                      )}
                    </View>
                    {p.enviado ? null : <DocLampada kind={p.kind} nome={p.label} testID={`cliente-lampada-${p.kind}`} />}
                  </View>
                ))}
              </View>
            ) : null}
            <View style={s.card} testID="cliente-andamento">
              <Text style={s.t}>Andamento</Text>
              {!t.andamento.length ? <Text style={s.d}>O escritório ainda não iniciou um serviço no seu caso.</Text> : t.andamento.map((a: any, i: number) => (
                <View key={`${a.servico}-${i}`} style={{ gap: spacing.xs }} testID={`cliente-andamento-${i}`}>
                  <Text style={s.t}>{a.servico}</Text>
                  <View style={s.passos}>
                    {PASSOS.map((n, k) => { const feito = k < a.passo; return (
                      <View key={n} style={s.passo}><View style={[s.bola, feito && s.bolaOn]} /><Text style={[s.mini2, feito && { color: colors.onSurface, fontWeight: "700" }]}>{n}</Text></View>); })}
                  </View>
                  <Text style={s.d}>Etapa atual: {a.etapa}{a.atualizado ? ` · atualizado em ${new Date(a.atualizado).toLocaleDateString("pt-BR")}` : ""}</Text>
                </View>
              ))}
            </View>
            {t.devolutivas.length ? (
              <View style={s.card} testID="cliente-novidades">
                <Text style={s.t}>Novidades do escritório</Text>
                {t.devolutivas.map((d: any) => <View key={d.id} style={s.dev}><Text style={s.t}>{d.titulo}</Text><Text style={s.d}>{d.texto}</Text></View>)}
              </View>
            ) : null}
          </View>
        );
      })}
      <Pressable testID="cliente-docs" onPress={() => router.push("/(tabs)/documentos" as any)} style={s.item} accessibilityRole="button">
        <MaterialCommunityIcons name="folder-upload-outline" size={28} color={colors.brandPrimary} />
        <View style={{ flex: 1 }}><Text style={s.t}>Meus documentos</Text><Text style={s.d}>Veja o que já enviou ou envie outro documento.</Text></View>
        <MaterialCommunityIcons name="chevron-right" size={24} color={colors.muted} />
      </Pressable>
      {lista?.length ? <Pressable testID="cliente-compartilhamentos" onPress={() => router.push("/levar-advogado" as any)} style={s.item} accessibilityRole="button">
        <MaterialCommunityIcons name="share-variant-outline" size={28} color={colors.brandPrimary} />
        <View style={{ flex: 1 }}><Text style={s.t}>O que o escritório pode ver</Text><Text style={s.d}>Veja ou cancele o compartilhamento.</Text></View>
        <MaterialCommunityIcons name="chevron-right" size={24} color={colors.muted} />
      </Pressable> : null}
    </ScrollView>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  scroll: { paddingHorizontal: spacing.lg, gap: spacing.md, width: "100%", maxWidth: "100%", alignSelf: "center", paddingBottom: spacing.xxl },
  h1: { fontSize: 30, lineHeight: 38, fontWeight: "800", color: colors.onSurface },
  h2: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  lead: { fontSize: fontSize.base, color: colors.muted, lineHeight: 24 },
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary },
  pedido: { gap: 2, paddingVertical: spacing.xs, borderTopWidth: 1, borderTopColor: colors.border },
  row: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  passos: { flexDirection: "row", gap: spacing.xs },
  passo: { flex: 1, alignItems: "center", gap: 4 },
  bola: { width: 16, height: 16, borderRadius: 8, borderWidth: 2, borderColor: colors.border, backgroundColor: colors.surface },
  bolaOn: { backgroundColor: colors.success, borderColor: colors.success },
  mini2: { fontSize: 12, color: colors.muted },
  dev: { padding: spacing.sm, borderRadius: radius.sm, backgroundColor: colors.surface, gap: 2 },
  item: { flexDirection: "row", alignItems: "center", gap: spacing.md, minHeight: 72, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary },
  t: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  d: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  mini: { minHeight: 44, paddingHorizontal: spacing.md, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  miniT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onBrandPrimary },
  btn: { minHeight: 52, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.md },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
});
