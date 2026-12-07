import { useCallback, useState } from "react";
import { Pressable, ScrollView, Share, StyleSheet, Text, TextInput, View } from "react-native";
import { useFocusEffect } from "expo-router";
import * as Clipboard from "expo-clipboard";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

const PERFIS: [string, string][] = [["escritorio", "Advogado / escritório"], ["contabil", "Contador"], ["empresa", "Empresa"]];

/** Equipe: cria e envia links de teste grátis de 24 horas. */
export default function TesteLinks() {
  const [lista, setLista] = useState<any[]>([]);
  const [f, setF] = useState({ perfil: "escritorio", nome: "", email: "" });
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const load = useCallback(() => { api<any>("/admin/teste-links").then((r) => setLista(r.links)).catch(() => {}); }, []);
  useFocusEffect(load);
  const criar = async () => {
    setMsg(null);
    try {
      const r = await api<any>("/admin/teste-links", { method: "POST", body: JSON.stringify({ perfil: f.perfil, nome: f.nome.trim() || null, email: f.email.trim() || null }) });
      setMsg({ ok: true, t: r.enviado ? `Link enviado para ${f.email}.` : `Link criado: ${r.url}` });
      setF({ ...f, nome: "", email: "" }); load();
      if (!r.enviado) Share.share({ message: `Seu teste grátis de 24 horas do Aposentei!: ${r.url}` }).catch(() => {});
    } catch { setMsg({ ok: false, t: "Confira o e-mail e tente de novo." }); }
  };
  return (
    <View style={s.root}>
      <ScreenHeader title="Links de teste grátis (24 h)" />
      <ScrollView contentContainerStyle={s.scroll} keyboardShouldPersistTaps="handled">
        <View style={s.card} testID="teste-form">
          <Text style={s.t}>Novo link</Text>
          <View style={s.row}>
            {PERFIS.map(([k, t]) => (
              <Pressable key={k} testID={`teste-perfil-${k}`} onPress={() => setF({ ...f, perfil: k })} style={[s.chip, f.perfil === k && s.chipOn]} accessibilityRole="radio" accessibilityState={{ checked: f.perfil === k }}>
                <Text style={[s.chipT, f.perfil === k && { color: colors.onBrandPrimary }]}>{t}</Text>
              </Pressable>
            ))}
          </View>
          <TextInput testID="teste-nome" value={f.nome} onChangeText={(v) => setF({ ...f, nome: v })} placeholder="Nome do convidado (opcional)" placeholderTextColor={colors.muted} style={s.input} />
          <TextInput testID="teste-email" value={f.email} onChangeText={(v) => setF({ ...f, email: v })} placeholder="E-mail para enviar (opcional)" placeholderTextColor={colors.muted} style={s.input} autoCapitalize="none" keyboardType="email-address" />
          <Pressable testID="teste-criar" onPress={criar} style={s.cta}><Text style={s.ctaT}>{f.email.trim() ? "Criar e enviar por e-mail" : "Criar link para compartilhar"}</Text></Pressable>
          {msg ? <Text testID="teste-admin-msg" selectable style={[s.d, { color: msg.ok ? colors.success : colors.error }]}>{msg.t}</Text> : null}
          <Text style={s.d}>O link vale 7 dias para ativar e é de uso único. Ativado, libera o Plano Recorrente completo do perfil por 24 horas, sem cobrança.</Text>
        </View>
        {lista.map((l) => (
          <View key={l.token} style={s.card} testID={`teste-link-${l.token}`}>
            <Text style={s.t}>{l.nome || l.email || "Sem nome"} · {PERFIS.find(([k]) => k === l.perfil)?.[1]}</Text>
            <Text style={s.d} selectable>{l.url}</Text>
            <Pressable testID={`teste-copiar-${l.token}`} onPress={() => Clipboard.setStringAsync(l.url).then(() => setMsg({ ok: true, t: "Link copiado." }))} style={[s.chip, { alignSelf: "flex-start" }]}><Text style={s.chipT}>Copiar link</Text></Pressable>
            <Text style={s.d}>{l.usado_em ? `Ativado em ${new Date(l.usado_em).toLocaleString("pt-BR")}` : new Date(l.valido_ate) < new Date() ? "Venceu sem uso" : `Aguardando ativação até ${new Date(l.valido_ate).toLocaleDateString("pt-BR")}`}</Text>
          </View>
        ))}
      </ScrollView>
    </View>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  scroll: { gap: spacing.md, padding: spacing.lg, width: "100%", maxWidth: 900, alignSelf: "center" },
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary },
  t: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  d: { fontSize: fontSize.sm, lineHeight: 20, color: colors.muted },
  row: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  chip: { minHeight: 44, paddingHorizontal: spacing.md, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.brandPrimary, justifyContent: "center" },
  chipOn: { backgroundColor: colors.brandPrimary },
  chipT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.brandPrimary },
  input: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, paddingHorizontal: spacing.md, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surface },
  cta: { minHeight: 52, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  ctaT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onBrandPrimary },
});
