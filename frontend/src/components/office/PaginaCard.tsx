import { useEffect, useState } from "react";
import { ActivityIndicator, Linking, Pressable, StyleSheet, Switch, Text, TextInput, View } from "react-native";
import * as Clipboard from "expo-clipboard";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api, API_URL } from "@/src/utils/api";

/** Página pública do escritório: endereço, apresentação e contatos para divulgar aos clientes (com a marca própria, se ativa). */
const limpaSlug = (v: string) => (v || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 40);

export function PaginaCard({ officeId, owner }: { officeId: string; owner: boolean }) {
  const h = { headers: { "X-Office-Id": officeId } };
  const [f, setF] = useState<any>(null);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const load = () => api<any>("/office/pagina", h).then((r) => setF({ ...r, slug: r.slug || r.sugestao_slug || "" })).catch(() => setF(false));
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => { load(); }, [officeId]);
  if (f === null) return <View style={s.card}><ActivityIndicator color={colors.brandPrimary} /></View>;
  if (f === false) return null;
  const link = f.caminho ? `${API_URL}${f.caminho}` : "";
  const salvar = async (publicada: boolean) => {
    setBusy(true); setMsg(null);
    try {
      await api("/office/pagina", { method: "POST", body: JSON.stringify({ slug: limpaSlug(f.slug), sobre: f.sobre, whatsapp: f.whatsapp, email: f.email, cidade: f.cidade, publicada }), ...h });
      setMsg({ ok: true, t: publicada ? "Página publicada. Copie o link e divulgue." : "Página salva (fora do ar)." }); load();
    } catch (e: any) { let t = "Não foi possível salvar."; try { t = JSON.parse(String(e?.message)).texto || t; } catch {} setMsg({ ok: false, t }); }
    finally { setBusy(false); }
  };
  const campo = (k: string, rot: string, extra: any = {}) => (
    <View style={{ gap: 4 }}>
      <Text style={s.lbl}>{rot}</Text>
      <TextInput testID={`pagina-${k}`} editable={owner} value={f[k] || ""} onChangeText={(v) => setF({ ...f, [k]: k === "slug" ? v.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/\s+/g, "-") : v })} placeholderTextColor={colors.muted} style={[s.input, !owner && s.ro, extra.multiline && { minHeight: 96, textAlignVertical: "top" }]} {...extra} />
    </View>
  );
  return (
    <View style={s.card} testID="pagina-card">
      <Text style={s.t}>Página do escritório</Text>
      <Text style={s.small}>Uma página na internet com a sua marca, para divulgar aos clientes. Ela explica como o cliente compartilha o caso com vocês pelo app.</Text>
      {campo("slug", "Endereço da página (letras, números e hífen)", { autoCapitalize: "none", placeholder: "ex.: meu-escritorio" })}
      {campo("sobre", "Apresentação (até 600 caracteres)", { multiline: true, maxLength: 600, placeholder: "Atendimento em aposentadorias, BPC e recursos ao INSS." })}
      {campo("cidade", "Cidade (opcional)", { placeholder: "ex.: Campinas/SP" })}
      {campo("whatsapp", "WhatsApp com DDD (opcional)", { keyboardType: "phone-pad", placeholder: "ex.: 11 98765-4321" })}
      {campo("email", "E-mail de contato (opcional)", { keyboardType: "email-address", autoCapitalize: "none" })}
      {owner ? (
        <View style={[s.row, { minHeight: 48, alignItems: "center", gap: spacing.md, alignSelf: "flex-start" }]} testID="pagina-publicada-linha">
          <Text style={[s.small, { flexShrink: 1 }]}>{f.publicada ? "Página no ar" : "Página fora do ar"}</Text>
          <Switch style={{ transform: [{ scale: 1.25 }], marginRight: spacing.sm }} testID="pagina-publicada" value={!!f.publicada} onValueChange={(v) => salvar(v)} disabled={busy} trackColor={{ true: colors.brandPrimary }} />
        </View>
      ) : <Text style={s.small}>Só o dono do escritório altera a página.</Text>}
      {owner ? <Pressable testID="pagina-salvar" onPress={() => salvar(!!f.publicada)} style={s.btn} disabled={busy} accessibilityRole="button">
        {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnT}>Salvar</Text>}
      </Pressable> : null}
      {msg ? <Text testID="pagina-msg" style={[s.small, { color: msg.ok ? colors.success : colors.error }]}>{msg.t}</Text> : null}
      {f.publicada && link ? (
        <View style={s.row}>
          <Pressable testID="pagina-abrir" onPress={() => Linking.openURL(link)} style={s.btnO} accessibilityRole="link"><Text style={s.btnOT}>Ver página</Text></Pressable>
          <Pressable testID="pagina-copiar" onPress={async () => { await Clipboard.setStringAsync(link); setMsg({ ok: true, t: "Link copiado." }); }} style={s.btnO} accessibilityRole="button"><Text style={s.btnOT}>Copiar link</Text></Pressable>
        </View>
      ) : null}
    </View>
  );
}

const s = StyleSheet.create({
  card: { backgroundColor: colors.surface, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, padding: spacing.md, gap: spacing.sm },
  t: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  small: { fontSize: 14, lineHeight: 20, color: colors.muted },
  lbl: { fontSize: 14, fontWeight: "700", color: colors.onSurface },
  input: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, paddingHorizontal: spacing.sm, color: colors.onSurface, fontSize: fontSize.base },
  ro: { backgroundColor: colors.surfaceSecondary, color: colors.muted },
  row: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  btn: { minHeight: 48, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
  btnO: { flex: 1, minHeight: 48, borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnOT: { fontSize: fontSize.base, fontWeight: "700", color: colors.brandPrimary },
});
