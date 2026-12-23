import { useCallback, useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from "react-native";
import { useFocusEffect } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { PainelConta } from "./PainelConta";
import { api } from "@/src/utils/api";
import { brl } from "./ui";

const ST: Record<string, [string, string]> = { APPROVED: ["Aprovada", "success"], PENDING: ["Em análise", "warning"], AWAITING_APPROVAL: ["Em análise", "warning"], REJECTED: ["Recusada", "error"] };

/** Cartão grande da Conta Digital (Asaas) no Financeiro: abrir a conta, enviar os documentos da verificação e, depois de aberta, os dados e conferências. */
export function ResumoConta() {
  const [d, setD] = useState<any>(null);
  const [ver, setVer] = useState(false);
  useFocusEffect(useCallback(() => { api<any>("/office/conta-digital/resumo").then(setD).catch(() => setD({ erro: true })); }, []));
  const [aberto, setAberto] = useState(false);  // a Conta Digital abre aqui mesmo, dentro do Financeiro
  const ir = () => setAberto((v) => !v);
  if (!d) return <View style={s.card}><ActivityIndicator color={colors.brandPrimary} /></View>;
  if (d.erro) return null;
  const [stT, stC] = ST[d.status] || ["Em análise", "warning"];
  const cor = (colors as any)[stC] || colors.warning;
  return (
    <View style={s.card} testID="fin-conta-digital">
      <View style={s.topo}>
        <View style={s.ic}><MaterialCommunityIcons name="bank-outline" size={30} color={colors.brandPrimary} /></View>
        <View style={{ flex: 1, minWidth: 180 }}>
          <Text style={s.h}>Conta Digital</Text>
          <Text style={s.p}>{d.aberta ? d.nome : "Receba por Pix, boleto e cartão e transfira pela conta do espaço, com conferência automática no Financeiro."}</Text>
        </View>
        {d.aberta ? <View style={[s.selo, { borderColor: cor }]}><Text style={[s.seloT, { color: cor }]} testID="fin-cd-status">{stT}</Text></View> : null}
      </View>
      {!d.aberta ? (
        <Pressable onPress={ir} style={s.cta} testID="fin-cd-abrir" accessibilityRole="button">
          <Text style={s.ctaT}>{d.criando ? "Acompanhar a abertura" : d.dono ? "Abrir a Conta Digital" : "Ver a Conta Digital"}</Text>
          <MaterialCommunityIcons name={aberto ? "chevron-up" : "chevron-down"} size={22} color={colors.onBrandPrimary} />
        </Pressable>
      ) : (<>
        {d.pendencias ? (
          <Pressable onPress={ir} style={s.pend} testID="fin-cd-docs" accessibilityRole="button">
            <MaterialCommunityIcons name="file-upload-outline" size={22} color={colors.warning} />
            <Text style={[s.t, { flex: 1 }]}>{d.pendencias} documento(s) para o Asaas validar a conta. Toque para enviar.</Text>
          </Pressable>
        ) : null}
        <View style={s.grade}>
          {d.dono ? (
            <Pressable onPress={() => setVer(!ver)} style={s.kpi} testID="fin-cd-saldo" accessibilityLabel={ver ? "Ocultar saldo" : "Mostrar saldo"}>
              <Text style={s.kL}>Saldo</Text><Text style={s.kV}>{d.saldo == null ? "—" : ver ? brl(d.saldo) : "R$ ••••"}</Text>
            </Pressable>
          ) : null}
          <View style={s.kpi}><Text style={s.kL}>Recebido no mês</Text><Text style={[s.kV, { color: colors.success }]} testID="fin-cd-recebido">{brl(d.recebido_mes)}</Text></View>
          <View style={s.kpi}><Text style={s.kL}>Cobranças em aberto</Text><Text style={s.kV}>{brl(d.a_receber_mes)}</Text></View>
          <View style={s.kpi}><Text style={s.kL}>Transferido no mês</Text><Text style={s.kV}>{brl(d.transferido_mes)}</Text></View>
        </View>
        <Text style={[s.p, d.acertos ? { color: colors.warning, fontWeight: "700" } : null]} testID="fin-cd-conferencia">
          {d.conferida_em ? `Conferência com o Asaas em ${new Date(d.conferida_em).toLocaleDateString("pt-BR")}: ${d.acertos ? `${d.acertos} ponto(s) para conferir` : "tudo certo"}.` : "A conferência com o Asaas roda sozinha todo dia."}
          {d.pix_chave ? ` · Pix: ${d.pix_chave}` : ""}
        </Text>
        {d.bloqueada ? <Text style={[s.p, { color: colors.error }]}>Conta bloqueada pela equipe. Fale com o suporte.</Text> : null}
        <Pressable onPress={ir} style={s.cta} testID="fin-cd-ir" accessibilityRole="button">
          <Text style={s.ctaT}>{aberto ? "Fechar a Conta Digital" : "Abrir a Conta Digital (cobrar, transferir, extrato)"}</Text>
          <MaterialCommunityIcons name={aberto ? "chevron-up" : "chevron-down"} size={22} color={colors.onBrandPrimary} />
        </Pressable>
      </>)}
      {aberto ? <View style={s.painel} testID="fin-cd-painel"><PainelConta /></View> : null}
    </View>
  );
}

const s = StyleSheet.create({
  painel: { padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.surface },
  card: { gap: spacing.md, padding: spacing.lg, borderRadius: radius.lg, borderWidth: 2, borderColor: colors.brandPrimary, backgroundColor: colors.brandTertiary },
  topo: { flexDirection: "row", alignItems: "center", gap: spacing.md, flexWrap: "wrap" },
  ic: { width: 56, height: 56, borderRadius: 28, alignItems: "center", justifyContent: "center", backgroundColor: colors.surface },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  selo: { paddingHorizontal: spacing.sm, paddingVertical: 4, borderRadius: radius.sm, borderWidth: 1.5, backgroundColor: colors.surface },
  seloT: { fontSize: 12, fontWeight: "800" },
  pend: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 48, padding: spacing.sm, borderRadius: radius.md, backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.warning },
  grade: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  kpi: { flexGrow: 1, flexBasis: 140, padding: spacing.sm, borderRadius: radius.md, backgroundColor: colors.surface, gap: 2 },
  kL: { fontSize: 12, color: colors.muted, fontWeight: "700" },
  kV: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  cta: { flexDirection: "row", alignItems: "center", justifyContent: "center", gap: spacing.xs, minHeight: 52, height: undefined, paddingVertical: spacing.sm, paddingHorizontal: spacing.md, borderRadius: radius.md, backgroundColor: colors.brandPrimary },
  ctaT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onBrandPrimary, textAlign: "center", flexShrink: 1 },
});
