import { useCallback, useState } from "react";
import { ActivityIndicator, Pressable, RefreshControl, ScrollView, StyleSheet, Text, View } from "react-native";
import * as DocumentPicker from "expo-document-picker";
import { useFocusEffect } from "expo-router";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api, API_URL, getToken } from "@/src/utils/api";
import { uploadForm } from "@/src/utils/upload";

const brl = (n: number) => n.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
const dt = (iso?: string | null) => (iso ? new Date(iso).toLocaleDateString("pt-BR", { timeZone: "America/Sao_Paulo" }) : "—");

/** Relatório do dono do código: clientes indicados e quanto já recebeu (o Asaas separa a parte em cada pagamento). */
export default function Parceiro() {
  const insets = useSafeAreaInsets();
  const [d, setD] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [erro, setErro] = useState(false);
  const load = useCallback(async () => { setLoading(true); setErro(false); try { setD(await api("/parceiro/resumo")); } catch { setErro(true); } finally { setLoading(false); } }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));
  return (
    <View style={{ flex: 1, backgroundColor: colors.surfaceSecondary }}>
      <ScreenHeader title="Meu relatório de parceiro" />
      <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }}
        refreshControl={<RefreshControl refreshing={loading} onRefresh={load} tintColor={colors.brandPrimary} />}>
        {!d && loading ? <ActivityIndicator color={colors.brandPrimary} /> : null}
        {erro ? <Text style={[s.p, { color: colors.error }]} testID="parceiro-erro">Não foi possível carregar agora. Puxe a tela para baixo para tentar de novo.</Text> : null}
        {d && !d.codigos.length ? <Text style={s.p} testID="parceiro-vazio">Nenhum código ligado à sua conta. Fale com a equipe Aposentei! para receber o seu.</Text> : null}
        {(d?.codigos || []).map((c: any) => (
          <View key={c.code} style={{ gap: spacing.sm }} testID={`parceiro-codigo-${c.code}`}>
            <View style={s.card}>
              <Text style={s.code}>{c.code}</Text>
              <Text style={s.small}>Você recebe {String(c.rateio_pct).replace(".", ",")}% de cada pagamento dos clientes indicados{c.desconto_pct ? ` · eles têm ${c.desconto_pct}% de desconto` : ""}{c.ativo ? "" : " · código desligado"}</Text>
              <View style={s.grade}>
                <View style={s.kpi}><Text style={s.kr}>Total recebido</Text><Text style={s.kv} testID={`parceiro-total-${c.code}`}>{brl(c.total_recebido)}</Text></View>
                <View style={s.kpi}><Text style={s.kr}>Neste mês</Text><Text style={s.kv}>{brl(c.recebido_mes)}</Text></View>
                <View style={s.kpi}><Text style={s.kr}>Clientes</Text><Text style={s.kv}>{c.clientes.length}</Text></View>
                <View style={s.kpi}><Text style={s.kr}>Pagamentos</Text><Text style={s.kv}>{c.pagamentos}</Text></View>
              </View>
            </View>
            <View style={s.card}>
              <Text style={s.t}>Clientes indicados</Text>
              {c.clientes.length ? c.clientes.map((x: any, i: number) => (
                <View key={i} style={s.linha}><MaterialCommunityIcons name="account-outline" size={20} color={colors.muted} /><Text style={[s.p, { flex: 1 }]}>{x.nome}</Text><Text style={s.small}>desde {dt(x.desde)}</Text></View>
              )) : <Text style={s.small}>Ainda ninguém usou o seu código.</Text>}
            </View>
            {c.ultimos.length ? (
              <View style={s.card}>
                <Text style={s.t}>Últimos repasses pagos</Text>
                {c.ultimos.map((r: any, i: number) => (
                  <View key={i} style={s.linha}><Text style={[s.p, { flex: 1 }]}>{dt(r.em)}</Text><Text style={[s.p, { fontWeight: "800", color: colors.success }]}>{brl(r.valor)}</Text></View>
                ))}
              </View>
            ) : null}
            <View style={s.card} testID={`parceiro-repasses-${c.code}`}>
              <Text style={s.t}>Repasses do mês e nota fiscal</Text>
              <Text style={s.small}>Acumulando neste mês: {brl(c.acumulando || 0)}. No último dia do mês você recebe o valor por e-mail e aqui; envie a nota fiscal desse valor e o PIX sai logo depois.</Text>
              {(c.repasses || []).map((r: any) => <RepasseLinha key={r.repasse_id} r={r} onMudou={load} />)}
            </View>
          </View>
        ))}
        <Text style={s.small}>O pagamento sai por PIX somente depois do envio da nota fiscal do mês. Só aparece o primeiro nome dos clientes, para proteger os dados deles.</Text>
      </ScrollView>
    </View>
  );
}

function RepasseLinha({ r, onMudou }: { r: any; onMudou: () => void }) {
  const [env, setEnv] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const pode = ["aguardando_nf", "sem_pix", "erro_pix"].includes(r.status) && !r.nf_em;
  const enviar = async () => {
    setMsg(null);
    const p = await DocumentPicker.getDocumentAsync({ type: ["application/pdf", "text/xml", "application/xml", "image/jpeg", "image/png"], copyToCacheDirectory: true });
    if (p.canceled || !p.assets?.[0]) return;
    const a = p.assets[0];
    setEnv(true);
    try {
      const res = await uploadForm(`${API_URL}/api/parceiro/repasses/${r.repasse_id}/nf`, { files: { file: { uri: a.uri, name: a.name, mimeType: a.mimeType || "application/pdf" } },
        headers: { Authorization: `Bearer ${await getToken()}` } });
      const j = await res.json().catch(() => ({}));
      if (!res.ok) setMsg(j?.detail?.texto || "Não foi possível enviar a nota. Tente de novo.");
      else onMudou();
    } catch { setMsg("Não foi possível enviar a nota. Confira a internet e tente de novo."); }
    finally { setEnv(false); }
  };
  const cor = r.status === "pago" ? colors.success : r.status === "aguardando_nf" ? colors.warning : r.status === "erro_pix" || r.status === "sem_pix" ? colors.error : colors.brandPrimary;
  return (
    <View style={[s.linha, { flexWrap: "wrap", paddingVertical: spacing.xs }]} testID={`repasse-${r.repasse_id}`}>
      <View style={{ flex: 1, minWidth: 180 }}>
        <Text style={[s.p, { fontWeight: "700" }]}>{r.mes.split("-").reverse().join("/")} · {brl(r.valor)}</Text>
        <Text style={[s.small, { color: cor }]}>{r.status_texto}{r.nf_nome ? ` · ${r.nf_nome}` : ""}</Text>
      </View>
      {pode ? <Pressable testID={`repasse-nf-${r.repasse_id}`} onPress={enviar} disabled={env} style={s.btn} accessibilityRole="button">
        {env ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnT}>Enviar nota fiscal</Text>}
      </Pressable> : null}
      {msg ? <Text style={[s.small, { color: colors.error, width: "100%" }]}>{msg}</Text> : null}
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.xs, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  code: { fontSize: fontSize.xl, fontWeight: "800", color: colors.onSurface, letterSpacing: 1 },
  t: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.base, color: colors.onSurface },
  small: { fontSize: 15, lineHeight: 21, color: colors.muted },
  grade: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm, marginTop: spacing.xs },
  kpi: { flexGrow: 1, flexBasis: 140, padding: spacing.sm, borderRadius: radius.sm, backgroundColor: colors.surfaceSecondary },
  kr: { fontSize: 14, color: colors.muted },
  kv: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  linha: { flexDirection: "row", alignItems: "center", gap: spacing.xs, minHeight: 40, borderTopWidth: 1, borderTopColor: colors.divider },
  btn: { minHeight: 44, paddingHorizontal: spacing.md, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onBrandPrimary },
});
