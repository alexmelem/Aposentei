import { useCallback, useState } from "react";
import { Blocos } from "@/src/components/ui/Blocos";
import { Platform, Pressable, ScrollView, Share, StyleSheet, Text, TextInput, View } from "react-native";
import { useFocusEffect } from "expo-router";
import * as Clipboard from "expo-clipboard";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

const PERFIS: [string, string][] = [["todos", "Todos os perfis"], ["escritorio", "Advogado / escritório"], ["contabil", "Contador"], ["empresa", "Empresa"]];

const MSG_PADRAO = (dias: number) => `Olá! Preparamos para você um acesso completo ao Aposentei!, liberado por ${dias === 30 ? "30 dias" : "24 horas"} e sem custo. Nenhum cartão é pedido. Toque no link para ativar:`;

/** Equipe: cria e envia links de teste grátis (30 dias com créditos limitados, ou 24 horas). */
export default function TesteLinks() {
  const [lista, setLista] = useState<any[]>([]);
  const [f, setF] = useState({ perfil: "todos", nome: "", email: "", dias: 30, creditos: "20", mensagem: MSG_PADRAO(30) });
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const load = useCallback(() => { api<any>("/admin/teste-links").then((r) => setLista(r.links)).catch(() => {}); }, []);
  useFocusEffect(load);
  const criar = async () => {
    setMsg(null);
    try {
      const texto = f.mensagem.trim();
      const r = await api<any>("/admin/teste-links", { method: "POST", body: JSON.stringify({ perfil: f.perfil, dias: f.dias, creditos: Math.max(1, Math.min(500, Number(f.creditos) || 20)), nome: f.nome.trim() || null, email: f.email.trim() || null, mensagem: texto || null }) });
      setMsg({ ok: true, t: r.enviado ? `Link enviado para ${f.email}.` : `Link criado: ${r.url}` });
      setF({ ...f, nome: "", email: "" }); load();
      if (!r.enviado) Share.share({ message: `${texto || MSG_PADRAO(f.dias)}\n${r.url}` }).catch(() => {});
    } catch { setMsg({ ok: false, t: "Confira o e-mail e tente de novo." }); }
  };
  return (
    <View style={s.root}>
      <ScreenHeader title="Links de teste grátis" />
      <ScrollView contentContainerStyle={s.scroll} keyboardShouldPersistTaps="handled"><Blocos>
        <View style={s.card} testID="teste-form">
          <Text style={s.t}>Novo link</Text>
          <View style={s.row}>
            {PERFIS.map(([k, t]) => (
              <Pressable key={k} testID={`teste-perfil-${k}`} onPress={() => setF({ ...f, perfil: k })} style={[s.chip, f.perfil === k && s.chipOn]} accessibilityRole="radio" accessibilityState={{ checked: f.perfil === k }}>
                <Text style={[s.chipT, f.perfil === k && { color: colors.onBrandPrimary }]}>{t}</Text>
              </Pressable>
            ))}
          </View>
          <View style={s.row}>
            {([[30, "30 dias grátis"], [1, "24 horas"]] as const).map(([k, t]) => (
              <Pressable key={k} testID={`teste-dias-${k}`} onPress={() => setF({ ...f, dias: k, mensagem: f.mensagem === MSG_PADRAO(f.dias) ? MSG_PADRAO(k) : f.mensagem })} style={[s.chip, f.dias === k && s.chipOn]} accessibilityRole="radio" accessibilityState={{ checked: f.dias === k }}>
                <Text style={[s.chipT, f.dias === k && { color: colors.onBrandPrimary }]}>{t}</Text>
              </Pressable>
            ))}
          </View>
          {f.dias === 30 ? <TextInput testID="teste-creditos" value={f.creditos} onChangeText={(v) => setF({ ...f, creditos: v.replace(/\D/g, "").slice(0, 3) })} placeholder="Créditos liberados no teste (ex.: 20)" keyboardType="number-pad" placeholderTextColor={colors.muted} style={s.input} /> : null}
          <TextInput testID="teste-nome" value={f.nome} onChangeText={(v) => setF({ ...f, nome: v })} placeholder="Nome do convidado (opcional)" placeholderTextColor={colors.muted} style={s.input} />
          <TextInput testID="teste-email" value={f.email} onChangeText={(v) => setF({ ...f, email: v })} placeholder="E-mail para enviar (opcional)" placeholderTextColor={colors.muted} style={s.input} autoCapitalize="none" keyboardType="email-address" />
          <Text style={s.d}>Mensagem que vai junto com o link (no e-mail e ao compartilhar). O link curto é colocado no final.</Text>
          <TextInput testID="teste-mensagem" value={f.mensagem} onChangeText={(v) => setF({ ...f, mensagem: v.slice(0, 1500) })} placeholder="Escreva a mensagem para o convidado" placeholderTextColor={colors.muted} style={[s.input, { minHeight: 110, paddingTop: spacing.sm, textAlignVertical: "top" }]} multiline />
          <Pressable testID="teste-criar" onPress={criar} style={s.cta}><Text style={s.ctaT}>{f.email.trim() ? "Criar e enviar por e-mail" : "Criar link para compartilhar"}</Text></Pressable>
          {msg ? <Text testID="teste-admin-msg" selectable style={[s.d, { color: msg.ok ? colors.success : colors.error }]}>{msg.t}</Text> : null}
          <Text style={s.d}>O link vale 7 dias para ativar e é de uso único. 30 dias: libera a Assinatura completa sem cobrança, com os créditos informados (não renovam); acabou o prazo ou os créditos, o app oferece os planos pagos. "Todos os perfis" vale para cada espaço do convidado (jurídico, contador e empresa) que ainda não assina.</Text>
        </View>
        {lista.map((l) => (
          <View key={l.token} style={s.card} testID={`teste-link-${l.token}`}>
            <Text style={s.t}>{l.nome || l.email || "Sem nome"} · {PERFIS.find(([k]) => k === l.perfil)?.[1]} · {l.dias === 30 ? `30 dias, ${l.creditos} créditos` : "24 horas"}</Text>
            <Text style={s.d} selectable>{l.url}</Text>
            {l.mensagem ? <Text style={s.d} numberOfLines={3}>“{l.mensagem}”</Text> : null}
            <View style={s.row}>
              <Pressable testID={`teste-copiar-${l.token}`} onPress={() => Clipboard.setStringAsync(l.url).then(() => setMsg({ ok: true, t: "Link copiado." }))} style={s.chip}><Text style={s.chipT}>Copiar link</Text></Pressable>
              <Pressable testID={`teste-compartilhar-${l.token}`} onPress={() => { const t = `${l.mensagem || MSG_PADRAO(l.dias)}\n${l.url}`; if (Platform.OS === "web") Clipboard.setStringAsync(t).then(() => setMsg({ ok: true, t: "Mensagem com o link copiada. Cole no WhatsApp ou no e-mail." })); else Share.share({ message: t }).catch(() => {}); }} style={s.chip}><Text style={s.chipT}>Compartilhar com a mensagem</Text></Pressable>
            </View>
            <Text style={s.d}>{l.usado_em ? `Ativado em ${new Date(l.usado_em).toLocaleString("pt-BR")}` : new Date(l.valido_ate) < new Date() ? "Venceu sem uso" : `Aguardando ativação até ${new Date(l.valido_ate).toLocaleDateString("pt-BR")}`}</Text>
          </View>
        ))}
      </Blocos></ScrollView>
    </View>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  scroll: { gap: spacing.md, padding: spacing.lg, width: "100%", maxWidth: "100%", alignSelf: "center" },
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
