import { useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import * as ImagePicker from "expo-image-picker";
import { API_URL, getToken } from "@/src/utils/api";
import { uploadForm } from "@/src/utils/upload";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { PrimaryButton } from "./PrimaryButton";

const brl = (v: number) => `R$ ${Number(v || 0).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
type Sug = { adiantado: number; resultado_pct: number; nota: string; fee_mode?: "adiantado" | "resultado" | null; fee_value?: number | null };

/** Advogado ou médico define o próprio valor (mínimo da plataforma) e a carteira Asaas. O advogado também informa como cobra os honorários. */
export function ProSettings({ kind, price, minPrice, wallet, onSaved }: { kind: "lawyer" | "doctor"; price: number; minPrice: number; wallet: string; onSaved: () => void }) {
  const [p, setP] = useState(String(price || minPrice));
  const [w, setW] = useState(wallet || "");
  const [mode, setMode] = useState<"adiantado" | "resultado" | null>(null);
  const [fv, setFv] = useState("");
  const [sug, setSug] = useState<Sug | null>(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  useEffect(() => { setP(String(price || minPrice)); setW(wallet || ""); }, [price, minPrice, wallet]);
  useEffect(() => {
    if (kind !== "lawyer") return;
    api<Sug>("/pro/fee-suggestion").then((r) => { setSug(r); if (r.fee_mode) { setMode(r.fee_mode); setFv(String(r.fee_value ?? "")); } }).catch(() => {});
  }, [kind]);
  const save = async () => {
    const v = Number(p.replace(",", "."));
    if (!v || v < minPrice) return setMsg({ ok: false, t: `O valor mínimo é ${brl(minPrice)}.` });
    const f = Number(fv.replace(",", "."));
    if (kind === "lawyer" && !mode) return setMsg({ ok: false, t: "Escolha como você cobra os honorários." });
    if (kind === "lawyer" && (!f || (mode === "resultado" && f > 100))) return setMsg({ ok: false, t: mode === "resultado" ? "Informe o percentual (de 1 a 100)." : "Informe o valor dos honorários." });
    setBusy(true); setMsg(null);
    try {
      await api("/pro/settings", { method: "PUT", body: JSON.stringify({ price: v, asaas_wallet_id: w.trim(), ...(kind === "lawyer" ? { fee_mode: mode, fee_value: f } : {}) }) });
      setMsg({ ok: true, t: "Salvo." }); onSaved();
    } catch (e: any) { setMsg({ ok: false, t: String(e?.message || "").includes("carteira") ? "Código da carteira Asaas inválido." : "Não foi possível salvar." }); }
    finally { setBusy(false); }
  };
  return (
    <View style={styles.card} testID="pro-settings">
      <Text style={styles.h}>Valor da chamada de vídeo (adicional pré-pago)</Text>
      <Text style={styles.small}>Você define o valor (mínimo {brl(minPrice)}{kind === "lawyer" ? ", piso da OAB da sua seccional" : ""}). O cliente paga antes, por PIX ou boleto. O custo de uso do sistema é abatido no pagamento e o restante vai para a sua conta Asaas.</Text>
      <TextInput testID="pro-price" value={p} onChangeText={(t) => setP(t.replace(/[^\d.,]/g, ""))} keyboardType="decimal-pad" style={styles.input} placeholder="Valor em R$" placeholderTextColor={colors.muted} />
      {kind === "lawyer" ? (<>
        <Text style={styles.h}>Seus honorários</Text>
        <Text style={styles.small}>Valem para o atendimento padrão, por chat e documentos. O cliente vê no diretório e no mural como você cobra e o valor que você preencher.</Text>
        <View style={styles.row}>
          {(["adiantado", "resultado"] as const).map((m) => (
            <Pressable key={m} testID={`pro-fee-mode-${m}`} onPress={() => setMode(m)} style={[styles.seg, mode === m && styles.segOn]} accessibilityRole="radio" accessibilityState={{ selected: mode === m }}>
              <Text style={[styles.segT, mode === m && { color: colors.onBrandPrimary }]}>{m === "adiantado" ? "Adiantado" : "No resultado"}</Text>
            </Pressable>
          ))}
        </View>
        {mode ? <TextInput testID="pro-fee-value" value={fv} onChangeText={(t) => setFv(t.replace(/[^\d.,]/g, ""))} keyboardType="decimal-pad" style={styles.input} placeholderTextColor={colors.muted}
          placeholder={mode === "adiantado" ? "Valor dos honorários em R$" : "Percentual do que o cliente receber (%)"} /> : null}
        {sug ? (
          <View style={styles.sug} testID="pro-fee-suggestion">
            <Text style={styles.b}>Sugestão (só você vê)</Text>
            <Text style={styles.small}>Adiantado: {brl(sug.adiantado)} · No resultado: {sug.resultado_pct}% dos atrasados</Text>
            <Text style={styles.small}>{sug.nota}</Text>
          </View>
        ) : null}
      </>) : null}
      {kind === "lawyer" ? <PrimaryButton testID="pro-logo" title="Enviar a logo do escritório (vai na procuração)" variant="outline" onPress={async () => {
        const r = await ImagePicker.launchImageLibraryAsync({ mediaTypes: ["images"], quality: 0.8 });
        if (r.canceled || !r.assets?.[0]) return;
        const a = r.assets[0]; const tk = await getToken();
        const up = await uploadForm(`${API_URL}/api/lawyer/logo`, { files: { file: { uri: a.uri, name: "logo.png", mimeType: a.mimeType || "image/png" } }, headers: { Authorization: `Bearer ${tk || ""}` } });
        setMsg(up.ok ? { ok: true, t: "Logo salva. Ela aparece nas próximas procurações." } : { ok: false, t: "Não foi possível enviar a logo." });
      }} /> : null}
      <Text style={styles.small}>ID da carteira Asaas (Wallet ID, em Minha Conta {">"} Integrações no Asaas). Sem ela, o pagamento entra na conta do app e a equipe repassa a você o valor, já abatido o custo do sistema.</Text>
      <TextInput testID="pro-wallet" value={w} onChangeText={setW} autoCapitalize="none" style={styles.input} placeholder="ex.: 0b2c...-...." placeholderTextColor={colors.muted} />
      {msg ? <Text style={[styles.small, { color: msg.ok ? colors.success : colors.error, fontWeight: "700" }]} testID="pro-settings-msg">{msg.t}</Text> : null}
      <PrimaryButton testID="pro-settings-save" title="Salvar" loading={busy} onPress={save} />
    </View>
  );
}

const styles = StyleSheet.create({
  card: { gap: spacing.xs, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  b: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  small: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 21 },
  row: { flexDirection: "row", gap: spacing.sm },
  seg: { flex: 1, minHeight: 48, borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  segOn: { backgroundColor: colors.brandPrimary },
  segT: { fontSize: fontSize.base, fontWeight: "800", color: colors.brandPrimary },
  sug: { gap: 4, padding: spacing.sm, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary },
  input: { minHeight: 52, borderWidth: 2, borderColor: colors.borderStrong, borderRadius: radius.md, paddingHorizontal: spacing.sm, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surface },
});
