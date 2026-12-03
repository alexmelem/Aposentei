import { useCallback, useState } from "react";
import { Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { useFocusEffect, useRouter } from "expo-router";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { BillingCard } from "@/src/components/office/BillingCard";
import { ConflictPanel } from "@/src/components/office/ConflictPanel";
import { BrandCard } from "@/src/components/office/BrandCard";

const ROLES = ["advogado", "apoio", "compliance", "contabil"] as const;
const ERR: Record<string, string> = {
  so_proprietario: "Só o proprietário pode fazer isso.", apoio_sem_conteudo: "O papel Apoio não pode registrar conteúdo de análise.",
  ja_convidado: "Esse e-mail já foi convidado.", convite_invalido: "Código inválido, vencido ou de outro e-mail.", membro_nao_encontrado: "Usuário não encontrado.",
  sem_permissao: "Seu papel não permite esta ação.",
};
const ROLE_LABEL: Record<string, string> = { proprietario: "Proprietário", advogado: "Advogado", apoio: "Apoio", compliance: "Compliance", contabil: "Contábil" };

/** Etapa 1: escritório (ou contábil/empresa), equipe com papéis fechados e clientes isolados por escritório. */
export default function Escritorio() {
  const insets = useSafeAreaInsets();
  const [mine, setMine] = useState<any[] | null>(null);
  const [d, setD] = useState<any>(null);
  const [clients, setClients] = useState<any[]>([]);
  const [name, setName] = useState("");
  const [kind, setKind] = useState<"escritorio" | "empresa">("escritorio");
  const router = useRouter();
  const [code, setCode] = useState("");
  const [inv, setInv] = useState({ email: "", role: "apoio" as string });
  const [cli, setCli] = useState({ name: "", contact: "" });
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [cur, setCur] = useState<string | null>(null);
  const [lastCode, setLastCode] = useState<string | null>(null);
  const [cases, setCases] = useState<any[]>([]);
  const [caseTitle, setCaseTitle] = useState("");
  const [proto, setProto] = useState<any>(null);
  const [check, setCheck] = useState<Record<string, boolean>>({});
  const oh = (id: string | null) => (id ? { headers: { "X-Office-Id": id } } : {});

  const load = useCallback(async () => {
    try {
      const m = await api<any[]>("/offices/mine"); setMine(m);
      const id = m.find((o) => o.office_id === cur)?.office_id || m[0]?.office_id || null;
      setCur(id);
      if (id) {
        setD(await api<any>("/office/members", oh(id))); setClients(await api<any[]>("/office/clients", oh(id)));
        setCases(await api<any[]>("/office/cases", oh(id))); api<any>("/protocolos").then(setProto).catch(() => {});
      } else { setD(null); setClients([]); setCases([]); }
    } catch { setMine([]); }
  }, [cur]);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  const run = async (fn: () => Promise<any>, ok: string, after?: (r: any) => void) => {
    setBusy(true); setMsg(null);
    try { const r = await fn(); after?.(r); setMsg({ ok: true, t: ok }); await load(); }
    catch (e: any) { setMsg({ ok: false, t: ERR[String(e?.message || "")] || "Não foi possível agora. Confira os dados." }); }
    finally { setBusy(false); }
  };

  const owner = d?.role === "proprietario";
  return (
    <View style={styles.root}>
      <ScreenHeader title="Meu escritório" />
      <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }}>
        {msg ? <Text testID="office-msg" style={[styles.t, { color: msg.ok ? colors.success : colors.error, fontWeight: "700" }]}>{msg.t}</Text> : null}
        {mine && mine.length > 1 ? (
          <View style={styles.wrap} testID="office-picker">
            {mine.map((o) => <PrimaryButton key={o.office_id} testID={`office-pick-${o.office_id}`} title={o.name} variant={o.office_id === cur ? "primary" : "outline"} onPress={() => setCur(o.office_id)} />)}
          </View>
        ) : null}
        {mine && !mine.length ? (<>
          <View style={styles.card}>
            <Text style={styles.h}>Cadastrar escritório ou empresa</Text>
            <View style={styles.wrap}>
              {([["escritorio", "Escritório"], ["empresa", "Empresa"]] as const).map(([k, t]) => (
                <PrimaryButton key={k} testID={`office-kind-${k}`} title={t} variant={kind === k ? "primary" : "outline"} onPress={() => setKind(k)} />
              ))}
            </View>
            <TextInput testID="office-name" style={styles.input} value={name} onChangeText={setName} placeholder="Nome" placeholderTextColor={colors.muted} />
            <PrimaryButton testID="office-create" title="Cadastrar" loading={busy} disabled={name.trim().length < 2}
              onPress={() => run(() => api("/offices", { method: "POST", body: JSON.stringify({ name, kind }) }), "Cadastro feito.")} />
          </View>
          <View style={styles.card}>
            <Text style={styles.h}>Recebi um convite</Text>
            <TextInput testID="office-code" style={styles.input} value={code} onChangeText={setCode} autoCapitalize="none" placeholder="Código do convite" placeholderTextColor={colors.muted} />
            <PrimaryButton testID="office-accept" title="Entrar no escritório" variant="outline" loading={busy} disabled={code.trim().length < 10}
              onPress={() => run(() => api(`/offices/invites/${code.trim()}/accept`, { method: "POST" }), "Você entrou no escritório.")} />
          </View>
        </>) : null}

        {d ? (<>
          <View style={styles.card} testID="office-team">
            <Text style={styles.h}>{d.office.name}</Text>
            <Text style={styles.small}>Seu papel: {ROLE_LABEL[d.role]}</Text>
            {d.members.map((m: any) => (
              <View key={m.email + m.status} style={styles.memberRow}>
                <View style={styles.memberInfo}>
                  <Text style={styles.t} numberOfLines={2} ellipsizeMode="middle">{m.email}</Text>
                  <Text style={styles.small}>{ROLE_LABEL[m.role]} · {m.status}</Text>
                </View>
                {owner && m.role !== "proprietario" && m.status !== "inativo" ? (
                  <Pressable testID={`office-deactivate-${m.email}`} accessibilityRole="button" accessibilityLabel={`Desativar ${m.email}`} disabled={busy}
                    style={({ pressed }) => [styles.smallBtn, { opacity: busy ? 0.5 : pressed ? 0.7 : 1 }]}
                    onPress={() => run(() => api(`/office/members/${encodeURIComponent(m.email)}/deactivate`, { method: "POST", ...oh(cur) }), "Usuário desativado.")}>
                    <Text style={styles.smallBtnText}>Desativar</Text>
                  </Pressable>
                ) : null}
              </View>
            ))}
            {owner ? (<>
              <TextInput testID="office-invite-email" style={styles.input} value={inv.email} onChangeText={(v) => setInv({ ...inv, email: v })} autoCapitalize="none" keyboardType="email-address" placeholder="E-mail do convidado" placeholderTextColor={colors.muted} />
              <View style={styles.wrap}>
                {ROLES.map((r) => (
                  <PrimaryButton key={r} testID={`office-role-${r}`} title={ROLE_LABEL[r]} variant={inv.role === r ? "primary" : "outline"} onPress={() => setInv({ ...inv, role: r })} />
                ))}
              </View>
              <PrimaryButton testID="office-invite" title="Enviar convite" loading={busy} disabled={!inv.email.includes("@")}
                onPress={() => run(() => api("/office/invites", { method: "POST", body: JSON.stringify(inv), ...oh(cur) }), "Convite enviado por e-mail.", (r) => { setLastCode(r.invite_token); setInv({ email: "", role: inv.role }); })} />
              {lastCode ? <Text style={styles.small} selectable testID="office-last-code">Código do último convite (vale 7 dias): {lastCode}</Text> : null}
            </>) : null}
          </View>
          {cur && ["proprietario", "contabil", "compliance"].includes(d.role) ? <BillingCard officeId={cur} owner={owner} /> : null}
          {cur && d.role !== "apoio" ? <BrandCard officeId={cur} owner={owner} /> : null}
          {cur && d.role !== "apoio" ? (
            <View style={styles.card} testID="office-tools-links">
              <Text style={styles.h}>Ferramentas</Text>
              <PrimaryButton testID="office-open-tools" title="Ler CNIS e PPP" variant="outline" onPress={() => router.push({ pathname: "/office-tools", params: { office: cur } } as any)} />
              {d.office.kind === "empresa" ? <PrimaryButton testID="office-open-empresa" title="Guia de orientação da empresa" variant="outline"
                onPress={() => router.push({ pathname: "/office-empresa", params: { office: cur } } as any)} /> : null}
            </View>
          ) : null}
          <View style={styles.card} testID="office-clients">
            <Text style={styles.h}>Clientes do escritório</Text>
            {clients.length ? clients.map((c) => <Text key={c.client_id} style={styles.t}>{c.name} · {c.contact || "sem contato"} · {c.situation}</Text>)
              : <Text style={styles.small}>Nenhum cliente ainda.</Text>}
            <TextInput testID="office-client-name" style={styles.input} value={cli.name} onChangeText={(v) => setCli({ ...cli, name: v })} placeholder="Nome do cliente" placeholderTextColor={colors.muted} />
            <TextInput testID="office-client-contact" style={styles.input} value={cli.contact} onChangeText={(v) => setCli({ ...cli, contact: v })} placeholder="Contato" placeholderTextColor={colors.muted} />
            <PrimaryButton testID="office-client-add" title="Adicionar cliente" variant="outline" loading={busy} disabled={cli.name.trim().length < 2}
              onPress={() => run(() => api("/office/clients", { method: "POST", body: JSON.stringify(cli), ...oh(cur) }), "Cliente adicionado.", () => setCli({ name: "", contact: "" }))} />
          </View>
          <View style={styles.card} testID="office-cases">
            <Text style={styles.h}>Casos (acervo com versões)</Text>
            <Text style={styles.small}>Cada análise vira uma versão nova, que não pode ser editada, com código de integridade e histórico.</Text>
            {cases.map((c) => (
              <View key={c.case_id} style={styles.member}>
                <Text style={styles.t}>{c.title} · {c.versions} versão(ões)</Text>
                <PrimaryButton testID={`office-verify-${c.case_id}`} title={check[c.case_id] === undefined ? "Verificar integridade" : check[c.case_id] ? "Íntegro ✓" : "Adulterado ✗"}
                  variant={check[c.case_id] === false ? "danger" : "outline"}
                  onPress={() => api<any>(`/office/cases/${c.case_id}/verify`, oh(cur)).then((r) => setCheck((k) => ({ ...k, [c.case_id]: r.ok })))
                    .catch(() => setMsg({ ok: false, t: "Não foi possível verificar agora. Tente de novo." }))} />
                {cur ? <ConflictPanel officeId={cur} caseId={c.case_id} /> : null}
              </View>
            ))}
            <TextInput testID="office-case-title" style={styles.input} value={caseTitle} onChangeText={setCaseTitle} placeholder="Título do caso" placeholderTextColor={colors.muted} />
            <PrimaryButton testID="office-case-add" title="Abrir caso" variant="outline" loading={busy} disabled={caseTitle.trim().length < 2}
              onPress={() => run(() => api("/office/cases", { method: "POST", body: JSON.stringify({ title: caseTitle }), ...oh(cur) }), "Caso aberto.", () => setCaseTitle(""))} />
          </View>
          {proto ? (
            <View style={styles.card} testID="office-protocols">
              <Text style={styles.h}>Protocolos de pontos</Text>
              {proto.protocolos.map((p: any) => <Text key={p.id} style={styles.t} testID={`proto-${p.id}`}>{p.nome}: {p.total} pontos</Text>)}
              {proto.provisorio ? <Text style={styles.small}>Enunciados provisórios: aguardam a base curada.</Text> : null}
            </View>
          ) : null}
        </>) : null}
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 24 },
  small: { fontSize: fontSize.sm, color: colors.muted },
  member: { gap: spacing.xs, paddingVertical: spacing.xs, borderBottomWidth: 1, borderBottomColor: colors.border },
  memberRow: { flexDirection: "row", alignItems: "center", gap: spacing.sm, paddingVertical: spacing.xs, borderBottomWidth: 1, borderBottomColor: colors.border },
  memberInfo: { flex: 1, minWidth: 0 },
  smallBtn: { flexShrink: 0, minHeight: 44, paddingHorizontal: spacing.sm, borderRadius: radius.md, borderWidth: 2, borderColor: colors.error, alignItems: "center", justifyContent: "center" },
  smallBtnText: { fontSize: fontSize.sm, fontWeight: "700", color: colors.error },
  wrap: { flexDirection: "row", flexWrap: "wrap", gap: spacing.xs },
  input: { minHeight: 56, borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.sm, fontSize: fontSize.base, color: colors.onSurface },
});
