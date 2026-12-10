import { useCallback, useState } from "react";
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { KeyboardAvoidingView } from "react-native-keyboard-controller";
import { useFocusEffect, useRouter } from "expo-router";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { DocsResponsibility } from "@/src/components/PreviewNotice";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { PersonalDocsGate } from "@/src/components/PersonalDocsGate";
import { api } from "@/src/utils/api";

const CONDICOES = ["Proprietário", "Arrendatário", "Meeiro ou parceiro", "Posseiro", "Com os pais ou família"];

/** Poucas perguntas para emitir as declarações que acompanham o pedido no INSS (IN 128/2022); depois o cliente assina. */
export default function Declarations() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const [info, setInfo] = useState<any>(null);
  const [recebe, setRecebe] = useState<boolean | null>(null);
  const [detalhe, setDetalhe] = useState("");
  const [rural, setRural] = useState({ periodos: "", local: "", condicao: "", grupo: "" });
  const [uniao, setUniao] = useState({ falecido: "", relacao: "", desde: "", dependentes: "" });
  const [propria, setPropria] = useState("");
  const [membros, setMembros] = useState<{ nome: string; parentesco: string; nascimento: string; renda: string }[]>([]);
  const updM = (i: number, k: string, v: string) => setMembros((ms) => ms.map((m, j) => (j === i ? { ...m, [k]: v } : m)));
  const num = (t: string) => { const n = Number(t.trim().includes(",") ? t.replace(/\./g, "").replace(",", ".") : t.trim()); return Number.isFinite(n) && n >= 0 ? n : NaN; };
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  useFocusEffect(useCallback(() => {
    api<any>("/declarations").then((r) => {
      setInfo(r);
      const a = r.answers || {};
      if (a.outro_regime) { setRecebe(a.outro_regime.recebe); setDetalhe(a.outro_regime.detalhe || ""); }
      if (a.rural) setRural({ grupo: "", ...a.rural });
      if (a.uniao) setUniao({ dependentes: "", ...a.uniao });
      if (a.grupo_familiar) { setPropria(String(a.grupo_familiar.renda_propria ?? "").replace(".", ",")); setMembros((a.grupo_familiar.membros || []).map((m: any) => ({ nome: m.nome, parentesco: m.parentesco, nascimento: m.nascimento || "", renda: String(m.renda ?? "").replace(".", ",") }))); }
    }).catch(() => setErr("Não foi possível carregar. Tente de novo."));
  }, []));

  const needs = (k: string) => !info?.blocked_missing?.length && (info?.needed || []).includes(k);

  const save = async () => {
    setErr(null);
    const body: any = {};
    if (needs("outro_regime")) {
      if (recebe === null) return setErr("Responda se você recebe aposentadoria ou pensão de outro lugar.");
      if (recebe && detalhe.trim().length < 3) return setErr("Escreva de onde você recebe.");
      body.outro_regime = { recebe, detalhe: recebe ? detalhe.trim() : "" };
    }
    if (needs("rural")) {
      if (rural.periodos.trim().length < 4 || rural.local.trim().length < 3 || !rural.condicao) return setErr("Preencha quando, onde e como você trabalhou na roça.");
      body.rural = rural;
    }
    if (needs("uniao")) {
      if (uniao.falecido.trim().length < 5 || !uniao.relacao || uniao.desde.trim().length < 4) return setErr("Preencha o nome de quem faleceu, se eram casados e desde quando.");
      body.uniao = uniao;
    }
    if (needs("grupo_familiar")) {
      const own = propria.trim() === "" ? 0 : num(propria);
      if (Number.isNaN(own)) return setErr("Confira o valor da sua renda (use só números).");
      const ms = [];
      for (const m of membros) {
        const r = m.renda.trim() === "" ? 0 : num(m.renda);
        if (m.nome.trim().length < 3 || m.parentesco.trim().length < 2) return setErr("Preencha o nome e o parentesco de cada pessoa da casa.");
        if (Number.isNaN(r)) return setErr(`Confira a renda de ${m.nome} (use só números).`);
        ms.push({ nome: m.nome.trim(), parentesco: m.parentesco.trim(), nascimento: m.nascimento.trim(), renda: r });
      }
      body.grupo_familiar = { renda_propria: own, membros: ms };
    }
    setBusy(true);
    try { await api("/declarations", { method: "POST", body: JSON.stringify(body) }); router.replace("/documents"); }
    catch { setErr("Não foi possível salvar. Confira as respostas e tente de novo."); }
    finally { setBusy(false); }
  };

  if (!info) return <View style={styles.root}><ScreenHeader title="Declarações para o INSS" />{err ? <Text style={[styles.err, { padding: spacing.md }]}>{err}</Text> : <ActivityIndicator style={{ marginTop: spacing.xl }} size="large" color={colors.brandPrimary} />}</View>;

  return (
    <View style={styles.root}>
      <ScreenHeader title="Declarações para o INSS" />
      <KeyboardAvoidingView behavior="padding" style={{ flex: 1 }}>
        <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }} keyboardShouldPersistTaps="handled">
          <Text style={styles.lead}>O INSS exige algumas declarações junto com o pedido. Responda aqui e nós preparamos os documentos para você assinar.</Text>

          {info.blocked_missing?.length ? <PersonalDocsGate missing={info.blocked_missing} /> : null}
          {info.blocked_missing?.length ? null : info.needed.length === 0 ? (
            <View style={styles.card} testID="decl-none">
              <Text style={styles.t}>Para o seu pedido não há perguntas. Continue enviando os seus documentos.</Text>
              <PrimaryButton testID="decl-go-sign" title="Ir para Documentos" onPress={() => router.replace("/documents")} />
            </View>
          ) : null}

          {needs("outro_regime") ? (
            <View style={styles.card} testID="decl-outro-regime">
              <Text style={styles.h}>Você recebe aposentadoria ou pensão de prefeitura, estado, governo federal ou militar?</Text>
              <Choice testID="decl-recebe" value={recebe === null ? "" : recebe ? "sim" : "nao"} options={[{ v: "sim", l: "Sim" }, { v: "nao", l: "Não" }]} onChange={(v) => setRecebe(v === "sim")} />
              {recebe ? <TextInput testID="decl-detalhe" style={styles.input} value={detalhe} onChangeText={setDetalhe} placeholder="De onde? (ex.: pensão da Prefeitura de Belém)" placeholderTextColor={colors.muted} /> : null}
            </View>
          ) : null}

          {needs("rural") ? (
            <View style={styles.card} testID="decl-rural">
              <Text style={styles.h}>Seu trabalho na roça</Text>
              <Text style={styles.label}>De quando até quando?</Text>
              <TextInput testID="decl-rural-periodos" style={styles.input} value={rural.periodos} onChangeText={(v) => setRural({ ...rural, periodos: v })} placeholder="Ex.: de 1985 a 2010" placeholderTextColor={colors.muted} />
              <Text style={styles.label}>Onde? (sítio, cidade e estado)</Text>
              <TextInput testID="decl-rural-local" style={styles.input} value={rural.local} onChangeText={(v) => setRural({ ...rural, local: v })} placeholder="Ex.: Sítio Boa Vista, Castanhal/PA" placeholderTextColor={colors.muted} />
              <Text style={styles.label}>A terra era:</Text>
              <Choice testID="decl-rural-condicao" wrap value={rural.condicao} options={CONDICOES.map((c) => ({ v: c, l: c }))} onChange={(v) => setRural({ ...rural, condicao: v })} />
              <Text style={styles.label}>Quem da família trabalhava com você? (opcional)</Text>
              <TextInput testID="decl-rural-grupo" style={styles.input} value={rural.grupo} onChangeText={(v) => setRural({ ...rural, grupo: v })} placeholder="Ex.: esposa e dois filhos" placeholderTextColor={colors.muted} />
            </View>
          ) : null}

          {needs("grupo_familiar") ? (
            <View style={styles.card} testID="decl-grupo">
              <Text style={styles.h}>Quem mora com você e quanto ganha</Text>
              <Text style={styles.t}>Conte todas as pessoas que moram na mesma casa e toda renda: salário, aposentadoria, pensão, bico. Tem que ser igual ao seu CadÚnico.</Text>
              <Text style={styles.label}>Quanto você ganha por mês? (R$)</Text>
              <TextInput testID="decl-grupo-propria" style={styles.input} value={propria} onChangeText={setPropria} keyboardType="decimal-pad" placeholder="0 se não tem renda" placeholderTextColor={colors.muted} />
              {membros.map((m, i) => (
                <View key={i} style={styles.member} testID={`decl-membro-${i}`}>
                  <View style={styles.row}>
                    <Text style={[styles.label, { flex: 1 }]}>Pessoa {i + 2}</Text>
                    <Pressable testID={`decl-membro-remove-${i}`} onPress={() => setMembros((ms) => ms.filter((_, j) => j !== i))} style={styles.remove} accessibilityRole="button"><Text style={styles.removeT}>Remover</Text></Pressable>
                  </View>
                  <TextInput testID={`decl-membro-nome-${i}`} style={styles.input} value={m.nome} onChangeText={(v) => updM(i, "nome", v)} placeholder="Nome completo" placeholderTextColor={colors.muted} />
                  <TextInput testID={`decl-membro-parentesco-${i}`} style={styles.input} value={m.parentesco} onChangeText={(v) => updM(i, "parentesco", v)} placeholder="Parentesco (ex.: filho, esposa, mãe)" placeholderTextColor={colors.muted} />
                  <TextInput testID={`decl-membro-nascimento-${i}`} style={styles.input} value={m.nascimento} onChangeText={(v) => updM(i, "nascimento", v)} placeholder="Nascimento (dd/mm/aaaa) — opcional" placeholderTextColor={colors.muted} />
                  <TextInput testID={`decl-membro-renda-${i}`} style={styles.input} value={m.renda} onChangeText={(v) => updM(i, "renda", v)} keyboardType="decimal-pad" placeholder="Renda por mês em R$ (0 se não tem)" placeholderTextColor={colors.muted} />
                </View>
              ))}
              {membros.length < 15 ? <PrimaryButton testID="decl-membro-add" title={membros.length === 0 ? "Adicionar pessoa que mora comigo" : "Adicionar outra pessoa"} variant="outline" onPress={() => setMembros((ms) => [...ms, { nome: "", parentesco: "", nascimento: "", renda: "" }])} /> : null}
              <Text style={styles.fine}>Mora sozinho(a)? Não adicione ninguém e toque em gerar.</Text>
            </View>
          ) : null}

          {needs("uniao") ? (
            <View style={styles.card} testID="decl-uniao">
              <Text style={styles.h}>Sobre quem faleceu</Text>
              <Text style={styles.label}>Nome completo de quem faleceu</Text>
              <TextInput testID="decl-uniao-falecido" style={styles.input} value={uniao.falecido} onChangeText={(v) => setUniao({ ...uniao, falecido: v })} placeholder="Nome completo" placeholderTextColor={colors.muted} />
              <Text style={styles.label}>Vocês eram:</Text>
              <Choice testID="decl-uniao-relacao" value={uniao.relacao} options={[{ v: "casamento", l: "Casados" }, { v: "uniao_estavel", l: "União estável" }]} onChange={(v) => setUniao({ ...uniao, relacao: v })} />
              <Text style={styles.fine}>{uniao.relacao === "uniao_estavel" ? "Com esta declaração de união estável, você não precisa enviar certidão de casamento. Separe provas da vida em comum (contas no mesmo endereço, filhos, fotos)." : "Se eram casados, envie também a certidão de casamento em “Enviar documentos”."}</Text>
              <Text style={styles.label}>Desde quando estavam juntos?</Text>
              <TextInput testID="decl-uniao-desde" style={styles.input} value={uniao.desde} onChangeText={(v) => setUniao({ ...uniao, desde: v })} placeholder="Ex.: 03/1998" placeholderTextColor={colors.muted} />
              <Text style={styles.label}>Filhos menores de 21 anos ou outros dependentes (opcional)</Text>
              <TextInput testID="decl-uniao-dependentes" style={styles.input} value={uniao.dependentes} onChangeText={(v) => setUniao({ ...uniao, dependentes: v })} placeholder="Nome, parentesco e nascimento" placeholderTextColor={colors.muted} />
            </View>
          ) : null}

          <DocsResponsibility testID="decl-responsibility" />
          {err ? <Text style={styles.err} testID="decl-error">{err}</Text> : null}
          {info.needed.length > 0 && !info.blocked_missing?.length ? <PrimaryButton testID="decl-save" title="Gerar declarações e assinar" onPress={save} loading={busy} /> : null}
        </ScrollView>
      </KeyboardAvoidingView>
    </View>
  );
}

function Choice({ value, options, onChange, testID, wrap }: { value: string; options: { v: string; l: string }[]; onChange: (v: string) => void; testID: string; wrap?: boolean }) {
  return (
    <View style={[styles.row, wrap && { flexWrap: "wrap" }]}>
      {options.map((o, i) => (
        <Pressable key={o.v} testID={`${testID}-${wrap ? i : o.v}`} onPress={() => onChange(o.v)} style={[styles.opt, wrap && styles.optWrap, value === o.v && styles.optOn]} accessibilityRole="button" accessibilityState={{ selected: value === o.v }}>
          <Text style={[styles.optT, wrap && { fontSize: fontSize.base }, value === o.v && { color: colors.onBrandPrimary }]}>{o.l}</Text>
        </Pressable>
      ))}
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  lead: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.border },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
  label: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  fine: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 22 },
  row: { flexDirection: "row", gap: spacing.sm },
  opt: { flex: 1, minHeight: 56, borderRadius: radius.md, borderWidth: 2, borderColor: colors.border, alignItems: "center", justifyContent: "center", backgroundColor: colors.surface, paddingHorizontal: spacing.sm },
  optWrap: { flex: 0, flexGrow: 0, minHeight: 48 },
  optOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  optT: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface, textAlign: "center" },
  input: { minHeight: 56, borderWidth: 2, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.md, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surface },
  err: { color: colors.error, fontSize: fontSize.base, fontWeight: "700" },
  member: { gap: spacing.xs, padding: spacing.sm, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary },
  remove: { minHeight: 44, justifyContent: "center", paddingHorizontal: spacing.sm },
  removeT: { color: colors.error, fontWeight: "800", fontSize: fontSize.base, textDecorationLine: "underline" },
});
