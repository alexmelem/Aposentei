import { useCallback, useState } from "react";
import { Blocos } from "@/src/components/ui/Blocos";
import { ActivityIndicator, Pressable, RefreshControl, ScrollView, Share, StyleSheet, Switch, Text, TextInput, View } from "react-native";
import { useFocusEffect } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { RepassesPainel } from "@/src/components/admin/RepassesPainel";
import { RankingIndicadores } from "@/src/components/admin/RankingIndicadores";

const PIX_TIPOS = ["CPF", "CNPJ", "EMAIL", "PHONE", "EVP"];
const PIX_NOME: Record<string, string> = { CPF: "CPF", CNPJ: "CNPJ", EMAIL: "E-mail", PHONE: "Celular", EVP: "Aleatória" };

const ERR: Record<string, string> = {
  codigo_invalido: "O código precisa ter de 3 a 20 letras ou números.",
  percentual_invalido: "Informe um desconto entre 0% e 90%.",
  rateio_invalido: "A parte do dono do código vai de 0% a 50%.",
  carteira_invalida: "Confira o ID da carteira Asaas (walletId) do dono do código.",
  data_invalida: "Use a data no formato DD/MM/AAAA.",
  codigo_ja_existe: "Este código já existe. Escolha outro.",
  "RP-06": "Confira a chave PIX: ela não combina com o tipo escolhido.",
  "RP-09": "Confira o CPF ou CNPJ do indicador.",
};
const toIso = (d: string) => { const m = d.trim().match(/^(\d{2})\/(\d{2})\/(\d{4})$/); return m ? `${m[3]}-${m[2]}-${m[1]}` : d.trim() ? "x" : ""; };
const toBr = (d?: string) => (d ? d.split("-").reverse().join("/") : "");
const maskDate = (v: string) => { const n = v.replace(/\D/g, "").slice(0, 8); return [n.slice(0, 2), n.slice(2, 4), n.slice(4)].filter(Boolean).join("/"); };
const errMsg = (e: any) => { const k = String(e?.message || ""); return Object.keys(ERR).find((x) => k.includes(x)) ? ERR[Object.keys(ERR).find((x) => k.includes(x))!] : "Não foi possível salvar. Tente de novo."; };

/** Equipe cria códigos de desconto, cada um com o seu percentual, validade e liga/desliga. */
export function PromoCodesPanel({ bottom }: { bottom: number }) {
  const [items, setItems] = useState<any[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [code, setCode] = useState("");
  const [pct, setPct] = useState("");
  const [until, setUntil] = useState("");
  const [note, setNote] = useState("");
  const [parc, setParc] = useState("");
  const [rateio, setRateio] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [editing, setEditing] = useState<string | null>(null);
  const [edPct, setEdPct] = useState("");
  const [edUntil, setEdUntil] = useState("");
  const [edRateio, setEdRateio] = useState("");
  const [edParc, setEdParc] = useState("");
  const [edEmail, setEdEmail] = useState("");
  const [edCode, setEdCode] = useState("");
  const [edPix, setEdPix] = useState("");
  const [edDoc, setEdDoc] = useState("");
  const [edPixTipo, setEdPixTipo] = useState("CPF");
  const [pix, setPix] = useState("");
  const [pixTipo, setPixTipo] = useState("CPF");
  const [email, setEmail] = useState("");
  const [convite, setConvite] = useState<Record<string, { link: string; enviado: boolean; email: string } | "busy">>({});
  const convidar = async (c: string) => {
    setError(null); setConvite({ ...convite, [c]: "busy" });
    try { const r = await api<any>(`/admin/promo-codes/${c}/convite`, { method: "POST" }); setConvite((x) => ({ ...x, [c]: r })); }
    catch (e: any) { setConvite((x) => { const n = { ...x }; delete n[c]; return n; }); setError(String(e?.message || "").includes("PA-03") ? "Escreva o e-mail do dono do código antes de enviar o convite." : "Não foi possível enviar o convite. Tente de novo."); }
  };

  const load = useCallback(async () => { setLoading(true); try { setItems(await api("/admin/promo-codes")); } catch {} finally { setLoading(false); } }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  const create = async () => {
    const iso = toIso(until);
    if (iso === "x") return setError(ERR.data_invalida);
    setError(null); setSaving(true);
    try {
      await api("/admin/promo-codes", { method: "POST", body: JSON.stringify({ code, pct: Number(pct.replace(",", ".")), valid_until: iso || null, note,
        parceiro_nome: parc || null, parceiro_email: email || null, rateio_pct: rateio ? Number(rateio.replace(",", ".")) : null,
        parceiro_pix_chave: pix || null, parceiro_pix_tipo: pix ? pixTipo : null }) });
      setCode(""); setPct(""); setUntil(""); setNote(""); setParc(""); setPix(""); setRateio(""); setEmail(""); load();
    } catch (e) { setError(errMsg(e)); } finally { setSaving(false); }
  };
  const patch = async (c: string, body: any) => {
    try { await api(`/admin/promo-codes/${c}`, { method: "PATCH", body: JSON.stringify(body) }); setEditing(null); load(); } catch (e) { setError(errMsg(e)); }
  };
  const saveEdit = (c: string) => {
    const iso = toIso(edUntil);
    if (iso === "x") return setError(ERR.data_invalida);
    patch(c, { pct: Number(edPct.replace(",", ".")), valid_until: iso, rateio_pct: edRateio ? Number(edRateio.replace(",", ".")) : 0,
      parceiro_nome: edParc, parceiro_email: edEmail, parceiro_pix_chave: edPix, parceiro_pix_tipo: edPix ? edPixTipo : null, parceiro_doc: edDoc, novo_code: edCode && edCode !== c ? edCode : null });
  };

  return (
    <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: bottom + spacing.xl }} keyboardShouldPersistTaps="handled"
      refreshControl={<RefreshControl refreshing={loading} onRefresh={load} tintColor={colors.brandPrimary} />}><Blocos>
      <RepassesPainel />
      <RankingIndicadores />
      <View style={styles.card} testID="promo-form">
        <Text style={styles.title}>Novo código de desconto</Text>
        <Text style={styles.hint}>O cliente digita no cadastro (campo do código de indicação) ou ao escolher o plano. O desconto vale no preço do plano e no % do retroativo. Não soma com outros descontos: vale o maior.</Text>
        <TextInput testID="promo-code-input" style={styles.input} value={code} onChangeText={(v) => { setCode(v.toUpperCase().replace(/[^A-Z0-9]/g, "")); setError(null); }} placeholder="Código (ex.: SINDICATO10)" placeholderTextColor={colors.muted} autoCapitalize="characters" maxLength={20} />
        <View style={styles.row}>
          <TextInput testID="promo-pct-input" style={[styles.input, { flex: 1 }]} value={pct} onChangeText={(v) => { setPct(v); setError(null); }} placeholder="Desconto %" placeholderTextColor={colors.muted} keyboardType="decimal-pad" maxLength={5} />
          <TextInput testID="promo-until-input" style={[styles.input, { flex: 1.4 }]} value={until} onChangeText={(v) => { setUntil(maskDate(v)); setError(null); }} placeholder="Válido até (opcional)" placeholderTextColor={colors.muted} keyboardType="number-pad" />
        </View>
        <TextInput testID="promo-note-input" style={styles.input} value={note} onChangeText={setNote} placeholder="Parceiro / observação (opcional)" placeholderTextColor={colors.muted} maxLength={120} />
        <Text style={styles.title}>Rateio com o dono do código (opcional)</Text>
        <Text style={styles.hint}>A parte desta pessoa em cada pagamento do cliente que usou o código fica guardada. No último dia do mês ela recebe o total e o pedido da nota fiscal; com a NF enviada, o PIX sai sozinho para a chave abaixo.</Text>
        <TextInput testID="promo-email-input" style={styles.input} value={email} onChangeText={(v) => setEmail(v.trim())} placeholder="E-mail da conta do dono no app (vê o relatório)" placeholderTextColor={colors.muted} autoCapitalize="none" keyboardType="email-address" />
        <Text style={styles.hint}>O relatório fica preso à conta que já existe com esse e-mail. Se o dono ainda não tem conta, peça para ele se cadastrar e salve o e-mail de novo depois.</Text>
        <TextInput testID="promo-parceiro-input" style={styles.input} value={parc} onChangeText={setParc} placeholder="Nome do dono do código" placeholderTextColor={colors.muted} maxLength={120} />
        <View style={styles.row}>
          <TextInput testID="promo-pix-input" style={[styles.input, { flex: 1.6 }]} value={pix} onChangeText={(v) => { setPix(v.trim()); setError(null); }} placeholder="Chave PIX do dono (repasse)" placeholderTextColor={colors.muted} autoCapitalize="none" />
          <TextInput testID="promo-rateio-input" style={[styles.input, { flex: 1 }]} value={rateio} onChangeText={(v) => { setRateio(v); setError(null); }} placeholder="Parte %" placeholderTextColor={colors.muted} keyboardType="decimal-pad" maxLength={5} />
        </View>
        <TiposPix v={pixTipo} on={setPixTipo} id="promo-pixtipo" />
        {error ? <Text style={styles.err} testID="promo-error">{error}</Text> : null}
        <PrimaryButton testID="promo-create" title={saving ? "Salvando..." : "Salvar código"} onPress={create} disabled={saving || !code || !pct} />
      </View>

      {!items && loading ? <ActivityIndicator color={colors.brandPrimary} /> : null}
      {items && !items.length ? <Text style={styles.hint}>Nenhum código criado ainda.</Text> : null}
      {(items || []).map((p) => (
        <View key={p.code} style={styles.card} testID={`promo-item-${p.code}`}>
          <View style={styles.row}>
            <MaterialCommunityIcons name="ticket-percent" size={28} color={p.active && !p.expired ? colors.success : colors.muted} />
            <View style={{ flex: 1 }}>
              <Text style={styles.code}>{p.code}</Text>
              <Text style={styles.line}>{p.pct}% de desconto · {p.uses} {p.uses === 1 ? "uso" : "usos"}</Text>
              <Text style={[styles.line, p.expired && { color: colors.error }]}>{p.valid_until ? `${p.expired ? "Venceu em" : "Válido até"} ${toBr(p.valid_until)}` : "Sem data de validade"}</Text>
              {p.note ? <Text style={styles.line}>{p.note}</Text> : null}
              {p.rateio_pct ? <Text style={[styles.line, { color: colors.success, fontWeight: "700" }]} testID={`promo-rateio-${p.code}`}>Rateio: {String(p.rateio_pct).replace(".", ",")}% para {p.parceiro_nome || "o dono"} · {p.clientes || 0} cliente(s) · R$ {Number(p.rateado || 0).toFixed(2).replace(".", ",")} em partes (pagas só com a NF)</Text> : null}
              {p.parceiro_email ? (p.parceiro_user_id
                ? <Text style={[styles.line, { color: colors.success }]} testID={`promo-conta-${p.code}`}>Relatório ligado à conta {p.parceiro_email}</Text>
                : <Text style={[styles.line, { color: colors.warning }]} testID={`promo-conta-${p.code}`}>{p.parceiro_email} ainda não tem o relatório ligado</Text>) : null}
            </View>
            <Pressable testID={`promo-toggle-${p.code}`} onPress={() => patch(p.code, { active: !p.active })} style={styles.toggle} accessibilityRole="switch" accessibilityState={{ checked: !!p.active }}>
              <Switch value={!!p.active} onValueChange={(v) => patch(p.code, { active: v })} trackColor={{ true: colors.success, false: colors.border }} />
              <Text style={styles.line}>{p.active ? "Ligado" : "Desligado"}</Text>
            </Pressable>
          </View>
          {p.parceiro_email && !p.parceiro_user_id && editing !== p.code ? (() => {
            const cv = convite[p.code];
            return (
              <View style={{ gap: spacing.xs }} testID={`promo-convite-box-${p.code}`}>
                <Pressable testID={`promo-convite-${p.code}`} onPress={() => convidar(p.code)} disabled={cv === "busy"} style={styles.link} accessibilityRole="button">
                  {cv === "busy" ? <ActivityIndicator color={colors.brandPrimary} /> : <Text style={styles.linkText}>{cv ? "Enviar o convite de novo" : "Enviar convite ao dono do código"}</Text>}
                </Pressable>
                {cv && cv !== "busy" ? (
                  <>
                    <Text style={styles.hint} testID={`promo-convite-ok-${p.code}`}>{cv.enviado ? `Convite enviado para ${cv.email}.` : "O e-mail não saiu agora."} Você também pode mandar o link (vale 30 dias, só para a conta desse e-mail):</Text>
                    <Text style={styles.line} selectable testID={`promo-convite-link-${p.code}`}>{cv.link}</Text>
                    <Pressable testID={`promo-convite-share-${p.code}`} onPress={() => Share.share({ message: `Seu código ${p.code} no Aposentei!: crie a sua conta com o e-mail ${cv.email} e veja o seu relatório de parceiro: ${cv.link}` }).catch(() => {})} style={styles.link} accessibilityRole="button">
                      <Text style={styles.linkText}>Compartilhar o link</Text>
                    </Pressable>
                  </>
                ) : null}
              </View>
            );
          })() : null}
          {editing === p.code ? (
            <View style={{ gap: spacing.sm }}>
              <Text style={styles.line}>Código personalizado do indicador (os clientes já indicados continuam ligados a ele)</Text>
              <TextInput testID={`promo-edit-code-${p.code}`} style={styles.input} value={edCode} onChangeText={(v) => { setEdCode(v.toUpperCase().replace(/[^A-Z0-9]/g, "")); setError(null); }} placeholder="Código" placeholderTextColor={colors.muted} autoCapitalize="characters" maxLength={20} />
              <View style={styles.row}>
                <TextInput testID={`promo-edit-pct-${p.code}`} style={[styles.input, { flex: 1 }]} value={edPct} onChangeText={setEdPct} keyboardType="decimal-pad" placeholder="Desconto %" placeholderTextColor={colors.muted} />
                <TextInput testID={`promo-edit-until-${p.code}`} style={[styles.input, { flex: 1.4 }]} value={edUntil} onChangeText={(v) => setEdUntil(maskDate(v))} keyboardType="number-pad" placeholder="Válido até (vazio = sem)" placeholderTextColor={colors.muted} />
              </View>
              <Text style={styles.line}>Rateio com o dono do código (parte % de cada pagamento do cliente indicado; 0 = sem rateio)</Text>
              <View style={styles.row}>
                <TextInput testID={`promo-edit-rateio-${p.code}`} style={[styles.input, { flex: 1 }]} value={edRateio} onChangeText={setEdRateio} keyboardType="decimal-pad" placeholder="Parte %" placeholderTextColor={colors.muted} maxLength={5} />
                <TextInput testID={`promo-edit-parceiro-${p.code}`} style={[styles.input, { flex: 1.6 }]} value={edParc} onChangeText={setEdParc} placeholder="Nome do dono" placeholderTextColor={colors.muted} />
              </View>
              <TextInput testID={`promo-edit-doc-${p.code}`} style={styles.input} value={edDoc} onChangeText={(v) => setEdDoc(v.replace(/\D/g, ""))} placeholder="CPF/CNPJ que emite as notas do dono" placeholderTextColor={colors.muted} keyboardType="number-pad" maxLength={14} />
              <TextInput testID={`promo-edit-pix-${p.code}`} style={styles.input} value={edPix} onChangeText={(v) => setEdPix(v.trim())} placeholder="Chave PIX do dono (repasse)" placeholderTextColor={colors.muted} autoCapitalize="none" />
              <TiposPix v={edPixTipo} on={setEdPixTipo} id={`promo-edit-pixtipo-${p.code}`} />
              <TextInput testID={`promo-edit-email-${p.code}`} style={styles.input} value={edEmail} onChangeText={(v) => setEdEmail(v.trim())} placeholder="E-mail da conta do dono no app (vê o relatório)" placeholderTextColor={colors.muted} autoCapitalize="none" keyboardType="email-address" />
              <PrimaryButton testID={`promo-edit-save-${p.code}`} title="Salvar alterações" onPress={() => saveEdit(p.code)} />
            </View>
          ) : (
            <Pressable testID={`promo-edit-${p.code}`} onPress={() => { setEditing(p.code); setEdCode(p.code); setEdPct(String(p.pct)); setEdUntil(toBr(p.valid_until)); setEdRateio(p.rateio_pct ? String(p.rateio_pct) : "");
              setEdParc(p.parceiro_nome || ""); setEdPix(p.parceiro_pix_chave || ""); setEdDoc(p.parceiro_doc || ""); setEdPixTipo(p.parceiro_pix_tipo || "CPF"); setEdEmail(p.parceiro_email || ""); }} style={styles.link}>
              <Text style={styles.linkText}>Alterar código, desconto, validade ou repasse</Text>
            </Pressable>
          )}
        </View>
      ))}
    </Blocos></ScrollView>
  );
}

function TiposPix({ v, on, id }: { v: string; on: (t: string) => void; id: string }) {
  return (
    <View style={[styles.row, { flexWrap: "wrap" }]}>
      {PIX_TIPOS.map((t) => (
        <Pressable key={t} testID={`${id}-${t}`} onPress={() => on(t)} style={[styles.chip, v === t && { backgroundColor: colors.brandPrimary }]} accessibilityRole="radio" accessibilityState={{ checked: v === t }}>
          <Text style={[styles.line, { fontWeight: "700", color: v === t ? colors.onBrandPrimary : colors.brandPrimary }]}>{PIX_NOME[t]}</Text>
        </Pressable>
      ))}
    </View>
  );
}

const styles = StyleSheet.create({
  chip: { minHeight: 44, paddingHorizontal: spacing.md, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.brandPrimary, justifyContent: "center" },
  card: { backgroundColor: colors.surface, borderRadius: radius.lg, padding: spacing.md, gap: spacing.sm, borderWidth: 1, borderColor: colors.border },
  title: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  hint: { fontSize: fontSize.sm, color: colors.muted },
  input: { minWidth: 0, borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.md, minHeight: 52, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surfaceSecondary },
  row: { flexDirection: "row", gap: spacing.sm, alignItems: "center" },
  code: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface, letterSpacing: 1 },
  line: { fontSize: fontSize.sm, color: colors.muted },
  err: { color: colors.error, fontSize: fontSize.sm, fontWeight: "700" },
  toggle: { minWidth: 72, minHeight: 56, alignItems: "center", justifyContent: "center", gap: 2 },
  link: { minHeight: 44, justifyContent: "center" },
  linkText: { color: colors.brandPrimary, fontWeight: "700", fontSize: fontSize.base },
});
