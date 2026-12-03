import { useCallback, useState } from "react";
import { ActivityIndicator, Image, Linking, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { useFocusEffect, useRouter, useLocalSearchParams } from "expo-router";
import { KeyboardAwareScrollView } from "react-native-keyboard-controller";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { ConsentPro } from "@/src/components/ConsentPro";

type Pro = { kind: "lawyer" | "doctor"; id: string; name: string; title?: string; specialty?: string; bio?: string; photo_url?: string; price: number; fee_mode?: "adiantado" | "resultado" | null; fee_value?: number | null };
type Post = { post_id: string; area: "juridico" | "medico"; text: string; status: string; target_name?: string; pro_name?: string; pro_fee_mode?: "adiantado" | "resultado" | null; pro_fee_value?: number | null; created_at: string };
type Dir = { lawyers: Pro[]; doctors: Pro[]; system_whatsapp_url?: string | null; posts: Post[] };
const brl = (v: number) => `R$ ${Number(v || 0).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
const fee = (m?: string | null, v?: number | null) => !m ? null : m === "adiantado" ? `Honorários: cobra adiantado · ${brl(v || 0)}` : `Honorários: cobra só no resultado · ${Number(v || 0).toLocaleString("pt-BR")}% do que você receber`;

/** Diretório de advogados e médicos cadastrados + mural de pedidos de contato. O cliente contrata e paga direto ao profissional. */
export default function Profissionais() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const [d, setD] = useState<Dir | null>(null);
  const { tipo } = useLocalSearchParams<{ tipo?: string }>();
  const [tab, setTab] = useState<"lawyer" | "doctor">(tipo === "doctor" ? "doctor" : "lawyer");
  const [text, setText] = useState("");
  const [target, setTarget] = useState<Pro | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const [consent, setConsent] = useState(false);
  const [uf, setUf] = useState("");
  const [optin, setOptin] = useState(false);
  const onConsent = useCallback(() => setConsent(true), []);
  const load = useCallback(() => { api<Dir>("/directory").then(setD).catch(() => setMsg({ ok: false, t: "Não foi possível carregar. Verifique a internet." })); }, []);
  useFocusEffect(load);
  const area = tab === "lawyer" ? "juridico" : "medico";
  const list = d ? (tab === "lawyer" ? d.lawyers : d.doctors) : [];
  const open = (d?.posts || []).find((p) => p.area === area && p.status === "aberto");

  const send = async () => {
    if (text.trim().length < 10) return setMsg({ ok: false, t: "Conte em poucas palavras o que você precisa (mínimo 10 letras)." });
    if (!/^[A-Za-z]{2}$/.test(uf.trim())) return setMsg({ ok: false, t: "Informe o seu estado (UF), por exemplo SP." });
    if (!optin) return setMsg({ ok: false, t: "Marque a autorização de contato para publicar." });
    setBusy("send"); setMsg(null);
    try {
      await api("/mural", { method: "POST", body: JSON.stringify({ area, text: text.trim(), pro_id: target?.id, uf: uf.trim().toUpperCase(), optin_contato: optin }) });
      setText(""); setTarget(null); setMsg({ ok: true, t: target ? `Pedido enviado para ${target.name}. Você recebe um aviso quando ele(a) aceitar.` : "Pedido publicado no mural. Você recebe um aviso quando um profissional aceitar." }); load();
    } catch (e: any) { setMsg({ ok: false, t: String(e?.message || "").includes("em_aberto") ? "Você já tem um pedido aberto nesta área. Cancele para fazer outro." : "Não foi possível enviar." }); }
    finally { setBusy(null); }
  };
  const cancel = async (id: string) => { setBusy(id); try { await api(`/mural/${id}/cancel`, { method: "POST" }); load(); } catch {} finally { setBusy(null); } };
  const wa = d?.system_whatsapp_url || "";

  return (
    <View style={styles.root}>
      <ScreenHeader title="Advogados e médicos" />
      <KeyboardAwareScrollView bottomOffset={24} contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }} testID="profissionais-screen" keyboardShouldPersistTaps="handled">
        <View style={styles.bubble} testID="pro-contact-bubble">
          <MaterialCommunityIcons name="robot-happy" size={30} color={colors.brandPrimary} />
          <View style={{ flex: 1, gap: 4 }}>
            <Text style={styles.b}>Fale com o nosso atendimento automático</Text>
            <Text style={styles.small}>Tira dúvidas sobre o app e mostra como escolher um profissional. A contratação é direta com ele.</Text>
            <View style={styles.row}>
              {wa ? <Pressable testID="pro-whatsapp-system" accessibilityRole="button" onPress={() => Linking.openURL(wa)} style={styles.chip}><MaterialCommunityIcons name="whatsapp" size={20} color={colors.brandPrimary} /><Text style={styles.chipT}>WhatsApp</Text></Pressable> : null}
              <Pressable testID="pro-open-chatbot" onPress={() => router.push("/support")} style={styles.chip}><MaterialCommunityIcons name="chat" size={20} color={colors.brandPrimary} /><Text style={styles.chipT}>Chat no app</Text></Pressable>
            </View>
          </View>
        </View>
        <Text style={styles.small}>A Aposentei! é só a tecnologia. Você escolhe e contrata o profissional direto, e paga pelo app na conta dele. A plataforma não fica com percentual.</Text>
        <View style={styles.row}>
          {(["lawyer", "doctor"] as const).map((k) => (
            <Pressable key={k} testID={`pro-tab-${k}`} onPress={() => { setTab(k); setTarget(null); setMsg(null); }} style={[styles.seg, tab === k && styles.segOn]} accessibilityRole="tab" accessibilityState={{ selected: tab === k }}>
              <Text style={[styles.segT, tab === k && { color: colors.onBrandPrimary }]}>{k === "lawyer" ? "Advogados" : "Médicos"}</Text>
            </Pressable>
          ))}
        </View>
        {!d ? <ActivityIndicator size="large" color={colors.brandPrimary} /> : (<>
          {!list.length ? <Text style={styles.t} testID="pro-empty">Nenhum profissional cadastrado nesta área ainda. Publique o seu pedido no mural abaixo.</Text> : list.map((p) => (
            <View key={p.id} style={[styles.card, target?.id === p.id && styles.cardOn]} testID={`pro-card-${p.id}`}>
              <View style={styles.row}>
                {p.photo_url ? <Image source={{ uri: p.photo_url }} style={styles.photo} /> : <View style={styles.photo}><MaterialCommunityIcons name={p.kind === "lawyer" ? "scale-balance" : "stethoscope"} size={26} color={colors.brandPrimary} /></View>}
                <View style={{ flex: 1 }}>
                  <Text style={styles.b}>{p.name}</Text>
                  <Text style={styles.small}>{[p.title, p.specialty].filter(Boolean).join(" · ")}</Text>
                </View>
              </View>
              {p.bio ? <Text style={styles.small}>{p.bio}</Text> : null}
              <Text style={styles.t}>{p.kind === "lawyer" ? "Reunião por vídeo" : "Consulta"}: <Text style={styles.b}>{brl(p.price)}</Text> · pago direto ao profissional</Text>
              {p.kind === "lawyer" && fee(p.fee_mode, p.fee_value) ? <Text style={styles.t} testID={`pro-fee-${p.id}`}>{fee(p.fee_mode, p.fee_value)}</Text> : null}
              <PrimaryButton testID={`pro-pick-${p.id}`} title={target?.id === p.id ? "Escolhido — escreva abaixo" : "Pedir contato"} variant={target?.id === p.id ? "secondary" : "outline"} onPress={() => setTarget(target?.id === p.id ? null : p)} />
            </View>
          ))}
          <View style={styles.card} testID="mural-form">
            <Text style={styles.h}>{target ? `Pedido para ${target.name}` : "Mural: peça contato a qualquer profissional"}</Text>
            {!consent ? <ConsentPro onDone={onConsent} /> : open ? (<>
              <Text style={styles.t} testID="mural-open">Pedido aberto{open.target_name ? ` para ${open.target_name}` : " no mural"}: “{open.text}”</Text>
              <PrimaryButton testID="mural-cancel" title="Cancelar pedido" variant="outline" loading={busy === open.post_id} onPress={() => cancel(open.post_id)} />
            </>) : (<>
              <TextInput testID="mural-text" value={text} onChangeText={setText} multiline maxLength={1000} style={styles.input} placeholderTextColor={colors.muted}
                placeholder={tab === "lawyer" ? "Ex.: meu pedido de aposentadoria foi negado e quero recorrer." : "Ex.: preciso de laudo para auxílio por incapacidade."} />
              <TextInput testID="mural-uf" value={uf} onChangeText={(t) => setUf(t.replace(/[^A-Za-z]/g, "").slice(0, 2).toUpperCase())} autoCapitalize="characters" maxLength={2} style={[styles.input, { minHeight: 52 }]} placeholder="Seu estado (UF), ex.: SP" placeholderTextColor={colors.muted} />
              <Pressable testID="mural-optin" onPress={() => setOptin(!optin)} style={styles.row} accessibilityRole="checkbox" accessibilityState={{ checked: optin }}>
                <MaterialCommunityIcons name={optin ? "checkbox-marked" : "checkbox-blank-outline"} size={30} color={colors.brandPrimary} />
                <Text style={[styles.t, { flex: 1 }]}>Autorizo o profissional que aceitar e o atendimento da plataforma a falarem comigo pelo WhatsApp.</Text>
              </Pressable>
              <Text style={styles.small}>Seu nome completo e telefone só aparecem para o profissional que aceitar.</Text>
              <PrimaryButton testID="mural-send" title={target ? "Enviar pedido" : "Publicar no mural"} loading={busy === "send"} onPress={send} />
            </>)}
            {msg ? <Text style={[styles.small, { color: msg.ok ? colors.success : colors.error, fontWeight: "700" }]} testID="mural-msg">{msg.t}</Text> : null}
          </View>
          {(d.posts || []).filter((p) => p.area === area && p.status === "aceito").map((p) => (
            <View key={p.post_id} style={styles.card} testID={`mural-accepted-${p.post_id}`}>
              <Text style={styles.b}>{p.pro_name} aceitou o seu pedido</Text>
              {p.area === "juridico" && fee(p.pro_fee_mode, p.pro_fee_value) ? <Text style={styles.t} testID={`mural-fee-${p.post_id}`}>{fee(p.pro_fee_mode, p.pro_fee_value)}</Text> : null}
              <PrimaryButton testID={`mural-go-${p.post_id}`} title={p.area === "juridico" ? "Falar com o meu advogado" : "Contratar a consulta"} onPress={() => router.push(p.area === "juridico" ? "/juridico" : "/laudo")} />
            </View>
          ))}
        </>)}
      </KeyboardAwareScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  bubble: { flexDirection: "row", gap: spacing.sm, padding: spacing.md, borderRadius: 20, borderBottomLeftRadius: radius.sm, backgroundColor: colors.surfaceSecondary },
  row: { flexDirection: "row", alignItems: "center", gap: spacing.sm, flexWrap: "wrap" },
  chip: { flexDirection: "row", alignItems: "center", gap: 6, minHeight: 44, paddingHorizontal: spacing.sm, borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary, backgroundColor: colors.surface },
  chipT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary },
  seg: { flex: 1, minHeight: 48, borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  segOn: { backgroundColor: colors.brandPrimary },
  segT: { fontSize: fontSize.base, fontWeight: "800", color: colors.brandPrimary },
  card: { gap: spacing.xs, padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.border },
  cardOn: { borderColor: colors.brandPrimary },
  photo: { width: 52, height: 52, borderRadius: 26, backgroundColor: colors.brandTertiary, alignItems: "center", justifyContent: "center" },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  b: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 24 },
  small: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 21 },
  input: { minHeight: 110, textAlignVertical: "top", borderWidth: 2, borderColor: colors.borderStrong, borderRadius: radius.md, padding: spacing.sm, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surface },
});
