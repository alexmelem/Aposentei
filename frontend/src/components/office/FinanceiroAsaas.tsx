import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Linking, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

const brl = (v?: number | null) => (v || v === 0 ? Number(v).toLocaleString("pt-BR", { style: "currency", currency: "BRL" }) : "—");

/** Financeiro da empresa: a conta Asaas do próprio escritório (saldo, recebido, a receber e vencidas). */
export function FinanceiroAsaas({ owner }: { owner: boolean }) {
  const [d, setD] = useState<any>(null);
  const [chave, setChave] = useState("");
  const [amb, setAmb] = useState<"producao" | "sandbox">("producao");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => { api<any>("/office/financeiro").then(setD).catch(() => setD({ ligado: false, erro: "Não foi possível abrir o financeiro." })); }, []);
  useEffect(() => { load(); }, [load]);
  const ligar = async () => {
    setBusy(true); setErr(null);
    try { await api("/office/financeiro/asaas", { method: "PUT", body: JSON.stringify({ api_key: chave, ambiente: amb }) }); setChave(""); load(); }
    catch (e: any) { const f = String(e?.message || "").match(/"texto":\s*"([^"]+)"/); setErr(f ? f[1] : "Não foi possível ligar a conta."); }
    finally { setBusy(false); }
  };
  if (!d) return <ActivityIndicator color={colors.brandPrimary} />;
  return (
    <View style={s.card} testID="fin-asaas">
      <Text style={s.h}>Financeiro da empresa (Asaas)</Text>
      {!d.ligado ? (<>
        <Text style={s.p}>Ligue a conta Asaas do seu escritório para ver saldo, o que entrou no mês, o que está a receber e as cobranças vencidas. O app só lê os dados.</Text>
        {owner ? (<>
          <TextInput testID="fin-chave" value={chave} onChangeText={setChave} secureTextEntry autoCapitalize="none" placeholder="Chave de API do Asaas" placeholderTextColor={colors.muted} style={s.in} />
          <View style={{ flexDirection: "row", gap: spacing.xs }}>
            {(["producao", "sandbox"] as const).map((k) => (
              <Pressable key={k} testID={`fin-amb-${k}`} onPress={() => setAmb(k)} style={[s.chip, amb === k && s.chipOn]} accessibilityRole="radio" accessibilityState={{ selected: amb === k }}>
                <Text style={[s.chipT, amb === k && { color: colors.onBrandPrimary }]}>{k === "producao" ? "Conta real" : "Teste (sandbox)"}</Text>
              </Pressable>
            ))}
          </View>
          <Pressable testID="fin-ligar" onPress={ligar} disabled={busy || chave.trim().length < 20} style={[s.btn, (busy || chave.trim().length < 20) && { opacity: 0.6 }]} accessibilityRole="button">
            {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnT}>Ligar conta Asaas</Text>}
          </Pressable>
          <Pressable onPress={() => Linking.openURL("https://www.asaas.com/customerApiAccessToken/index")} style={{ minHeight: 44, justifyContent: "center" }} accessibilityRole="link" testID="fin-onde">
            <Text style={s.link}>Onde encontro a chave? (Asaas › Integrações › Chave de API)</Text>
          </Pressable>
        </>) : <Text style={s.p}>Só o proprietário liga a conta.</Text>}
      </>) : d.erro ? <Text style={[s.p, { color: colors.error }]}>{d.erro}</Text> : (<>
        <View style={s.grid}>
          {[["Saldo", d.saldo, ""], ["Recebido no mês", d.recebido_mes, `${d.n_recebido_mes} cobranças`], ["A receber", d.a_receber, `${d.n_a_receber} cobranças`], ["Vencidas", d.vencidas, `${d.n_vencidas} cobranças`]].map(([t, v, n]) => (
            <View key={String(t)} style={s.box} testID={`fin-${String(t).split(" ")[0].toLowerCase()}`}>
              <Text style={s.p}>{t}</Text><Text style={[s.v, t === "Vencidas" && Number(v) > 0 && { color: colors.error }]}>{brl(v as number)}</Text>{n ? <Text style={s.p}>{n}</Text> : null}
            </View>
          ))}
        </View>
        {d.lista_vencidas?.length ? d.lista_vencidas.map((x: any, i: number) => <Text key={i} style={s.p}>• {brl(x.valor)} · venceu {x.vencimento?.split("-").reverse().join("/")} · {x.descricao || "Cobrança"}</Text>) : null}
        <Text style={s.p}>Conta {d.ambiente === "producao" ? "real" : "de teste"} · chave final {d.fim}</Text>
        {owner ? <Pressable testID="fin-desligar" onPress={async () => { await api("/office/financeiro/asaas", { method: "DELETE" }).catch(() => {}); load(); }} style={{ minHeight: 44, justifyContent: "center" }} accessibilityRole="button"><Text style={s.link}>Desligar a conta</Text></Pressable> : null}
      </>)}
      {err ? <Text style={[s.p, { color: colors.error }]} testID="fin-erro">{err}</Text> : null}
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  v: { fontSize: fontSize.xl, fontWeight: "800", color: colors.onSurface },
  in: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, paddingHorizontal: spacing.md, color: colors.onSurface, backgroundColor: colors.surface },
  chip: { minHeight: 44, justifyContent: "center", paddingHorizontal: spacing.md, borderRadius: 22, borderWidth: 1, borderColor: colors.border },
  chipOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  chipT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  btn: { minHeight: 52, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onBrandPrimary },
  link: { fontSize: fontSize.sm, fontWeight: "700", color: colors.brandPrimary, textDecorationLine: "underline" },
  grid: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  box: { flexGrow: 1, flexBasis: 150, gap: 2, padding: spacing.sm, borderRadius: radius.sm, backgroundColor: colors.surfaceSecondary },
});
