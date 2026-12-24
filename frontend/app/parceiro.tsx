import { useCallback, useState } from "react";
import { ActivityIndicator, Pressable, RefreshControl, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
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
              <PixParceiro code={c.code} atual={c.pix} tipoAtual={c.pix_tipo} onMudou={load} />
              <DocParceiro code={c.code} atual={c.doc} tomador={d?.tomador_cnpj} onMudou={load} />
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

const TIPOS: [string, string][] = [["CPF", "CPF"], ["CNPJ", "CNPJ"], ["EMAIL", "E-mail"], ["PHONE", "Celular"], ["EVP", "Aleatória"]];

function PixParceiro({ code, atual, tipoAtual, onMudou }: { code: string; atual?: string | null; tipoAtual?: string | null; onMudou: () => void }) {
  const [aberto, setAberto] = useState(!atual);
  const [chave, setChave] = useState("");
  const [tipo, setTipo] = useState(tipoAtual || "CPF");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const salvar = async () => {
    setBusy(true); setMsg(null);
    try {
      const r = await api<any>(`/parceiro/codigos/${code}/pix`, { method: "PUT", body: JSON.stringify({ chave: chave.trim(), tipo }) });
      setMsg({ ok: true, t: `Chave salva: ${r.chave}.${r.pagos ? ` ${r.pagos} repasse(s) pago(s) agora.` : ""}` }); setChave(""); setAberto(false); onMudou();
    } catch (e: any) { setMsg({ ok: false, t: String(e?.message || "").includes("RP-06") ? "Confira a chave PIX: ela não combina com o tipo escolhido." : "Não foi possível salvar. Tente de novo." }); }
    finally { setBusy(false); }
  };
  return (
    <View style={{ gap: spacing.xs }} testID={`parceiro-pix-${code}`}>
      <Text style={s.p}>Chave PIX para receber: <Text style={{ fontWeight: "800" }} testID={`parceiro-pix-atual-${code}`}>{atual ? `${atual} (${TIPOS.find(([k]) => k === tipoAtual)?.[1] || tipoAtual})` : "não cadastrada"}</Text></Text>
      {!aberto ? <Pressable testID={`parceiro-pix-trocar-${code}`} onPress={() => setAberto(true)} style={{ minHeight: 44, justifyContent: "center" }} accessibilityRole="button"><Text style={{ color: colors.brandPrimary, fontWeight: "700" }}>{atual ? "Trocar a chave PIX" : "Cadastrar a chave PIX"}</Text></Pressable> : (
        <>
          <View style={{ flexDirection: "row", flexWrap: "wrap", gap: spacing.xs }}>
            {TIPOS.map(([k, t]) => (
              <Pressable key={k} testID={`parceiro-pix-tipo-${k}`} onPress={() => setTipo(k)} style={[s.chip, tipo === k && { backgroundColor: colors.brandPrimary }]} accessibilityRole="radio" accessibilityState={{ checked: tipo === k }}>
                <Text style={{ fontSize: fontSize.sm, fontWeight: "700", color: tipo === k ? colors.onBrandPrimary : colors.brandPrimary }}>{t}</Text>
              </Pressable>
            ))}
          </View>
          <TextInput testID={`parceiro-pix-input-${code}`} value={chave} onChangeText={setChave} placeholder="Digite a chave PIX" placeholderTextColor={colors.muted} autoCapitalize="none" style={s.input}
            keyboardType={tipo === "EMAIL" ? "email-address" : tipo === "EVP" ? "default" : "number-pad"} />
          <Text style={s.small}>Confira bem: o PIX dos repasses sai para esta chave, que deve estar no mesmo CPF ou CNPJ da nota fiscal.</Text>
          <View style={{ flexDirection: "row", gap: spacing.sm, flexWrap: "wrap" }}>
          <Pressable testID={`parceiro-pix-salvar-${code}`} onPress={salvar} disabled={busy || chave.trim().length < 3} style={[s.btn, { opacity: busy || chave.trim().length < 3 ? 0.5 : 1 }]} accessibilityRole="button">
            {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnT}>Salvar a chave PIX</Text>}
          </Pressable>
          {atual ? <Pressable testID={`parceiro-pix-cancelar-${code}`} onPress={() => { setAberto(false); setChave(""); setMsg(null); }} style={[s.btn, { backgroundColor: colors.surfaceSecondary }]} accessibilityRole="button"><Text style={[s.btnT, { color: colors.brandPrimary }]}>Cancelar</Text></Pressable> : null}
          </View>
        </>
      )}
      {msg ? <Text style={[s.small, { color: msg.ok ? colors.success : colors.error }]} testID={`parceiro-pix-msg-${code}`}>{msg.t}</Text> : null}
    </View>
  );
}

function DocParceiro({ code, atual, tomador, onMudou }: { code: string; atual?: string | null; tomador?: string; onMudou: () => void }) {
  const [v, setV] = useState("");
  const [aberto, setAberto] = useState(!atual);
  const [busy, setBusy] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const salvar = async () => {
    setBusy(true); setErro(null);
    try { await api(`/parceiro/codigos/${code}/doc`, { method: "PUT", body: JSON.stringify({ doc: v }) }); setV(""); setAberto(false); onMudou(); }
    catch { setErro("Confira o CPF ou CNPJ."); }
    finally { setBusy(false); }
  };
  return (
    <View style={{ gap: spacing.xs }} testID={`parceiro-doc-${code}`}>
      <Text style={s.p}>CPF/CNPJ que emite as suas notas: <Text style={{ fontWeight: "800" }} testID={`parceiro-doc-atual-${code}`}>{atual || "não informado"}</Text></Text>
      {!aberto ? <Pressable testID={`parceiro-doc-trocar-${code}`} onPress={() => setAberto(true)} style={{ minHeight: 44, justifyContent: "center" }} accessibilityRole="button"><Text style={{ color: colors.brandPrimary, fontWeight: "700" }}>Trocar o CPF/CNPJ</Text></Pressable> : (
        <View style={{ flexDirection: "row", flexWrap: "wrap", gap: spacing.sm, alignItems: "center" }}>
          <TextInput testID={`parceiro-doc-input-${code}`} value={v} onChangeText={setV} placeholder="CPF ou CNPJ do emissor" placeholderTextColor={colors.muted} keyboardType="number-pad" style={[s.input, { flex: 1, minWidth: 200 }]} />
          <Pressable testID={`parceiro-doc-salvar-${code}`} onPress={salvar} disabled={busy || v.replace(/\D/g, "").length < 11} style={[s.btn, { opacity: busy || v.replace(/\D/g, "").length < 11 ? 0.5 : 1 }]} accessibilityRole="button">
            {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnT}>Salvar</Text>}
          </Pressable>
          {atual ? <Pressable testID={`parceiro-doc-cancelar-${code}`} onPress={() => { setAberto(false); setV(""); setErro(null); }} style={[s.btn, { backgroundColor: colors.surfaceSecondary }]} accessibilityRole="button"><Text style={[s.btnT, { color: colors.brandPrimary }]}>Cancelar</Text></Pressable> : null}
        </View>
      )}
      <Text style={s.small}>A nota deve ser emitida por este CPF/CNPJ para a empresa do app (CNPJ {tomador || "do app"}), com o valor exato do repasse. Assim o PIX sai na hora.</Text>
      {erro ? <Text style={[s.small, { color: colors.error }]} testID={`parceiro-doc-erro-${code}`}>{erro}</Text> : null}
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
        {r.recusa ? <Text style={[s.small, { color: colors.error }]} testID={`repasse-recusa-${r.repasse_id}`}>Envie de novo: {r.recusa}</Text> : null}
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
  chip: { minHeight: 44, paddingHorizontal: spacing.md, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.brandPrimary, justifyContent: "center" },
  input: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, paddingHorizontal: spacing.md, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surface, maxWidth: 480 },
});
