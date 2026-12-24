import { useCallback, useMemo, useState } from "react";
import { Blocos } from "@/src/components/ui/Blocos";
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { useFocusEffect } from "expo-router";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { SUFIXO_PERFIL, nomePerfil } from "@/src/utils/nomePerfil";

const PERFIS = ["escritorio", "contabil", "empresa"] as const;
type Linha = { chave: string; nome: string; perfis: Record<string, { ligado: boolean; padrao: boolean } | null> };

/** Equipe interna: liga e desliga cada função em cada perfil (Aposentei! Jurídico, Contador e Empresa). */
export default function PerfilFuncoes() {
  const [dados, setDados] = useState<{ modulos: Linha[]; servicos: Linha[] } | null>(null);
  const [busca, setBusca] = useState("");
  const [busy, setBusy] = useState("");
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const load = useCallback(() => { api<any>("/admin/perfil-funcoes").then(setDados).catch((e) => setMsg({ ok: false, t: msgErro(e) })); }, []);
  useFocusEffect(load);
  const filtrar = useCallback((l: Linha[]) => l.filter((x) => x.nome.toLowerCase().includes(busca.trim().toLowerCase())), [busca]);
  const mods = useMemo(() => filtrar(dados?.modulos || []), [dados, filtrar]);
  const svcs = useMemo(() => filtrar(dados?.servicos || []), [dados, filtrar]);

  const trocar = async (l: Linha, p: string) => {
    const atual = l.perfis[p];
    if (!atual) return;
    const id = `${l.chave}:${p}`;
    setBusy(id); setMsg(null);
    try {
      await api("/admin/perfil-funcoes", { method: "PUT", body: JSON.stringify({ perfil: p, chave: l.chave, ligado: !atual.ligado }) });
      setMsg({ ok: true, t: `${l.nome}: ${!atual.ligado ? "ligado" : "desligado"} no ${nomePerfil(p)}.` });
      load();
    } catch (e) { setMsg({ ok: false, t: msgErro(e) }); } finally { setBusy(""); }
  };

  const bloco = (titulo: string, lista: Linha[], tid: string) => (
    <View style={s.card} testID={tid}>
      <Text style={s.t}>{titulo}</Text>
      {lista.length ? lista.map((l) => (
        <View key={l.chave} style={s.linha} testID={`pf-${l.chave}`}>
          <Text style={s.nome}>{l.nome}</Text>
          <View style={s.row}>
            {PERFIS.map((p) => {
              const st = l.perfis[p];
              const id = `${l.chave}:${p}`;
              if (!st) return <View key={p} style={[s.chip, s.chipNa]}><Text style={s.naT}>{SUFIXO_PERFIL[p]}: não existe</Text></View>;
              return (
                <Pressable key={p} testID={`pf-${l.chave}-${p}`} disabled={!!busy} onPress={() => trocar(l, p)} accessibilityRole="switch" accessibilityState={{ checked: st.ligado }}
                  accessibilityLabel={`${l.nome} no ${nomePerfil(p)}`} style={[s.chip, st.ligado && s.chipOn]}>
                  {busy === id ? <ActivityIndicator color={st.ligado ? colors.onBrandPrimary : colors.brandPrimary} /> : (
                    <Text style={[s.chipT, st.ligado && { color: colors.onBrandPrimary }]}>{SUFIXO_PERFIL[p]} {st.ligado ? "✓" : "✕"}{st.ligado !== st.padrao ? " *" : ""}</Text>
                  )}
                </Pressable>
              );
            })}
          </View>
        </View>
      )) : <Text style={s.d}>{busca.trim() ? "Nada encontrado." : "Nenhuma função."}</Text>}
    </View>
  );

  return (
    <View style={s.root}>
      <ScreenHeader title="Funções por perfil" />
      <ScrollView contentContainerStyle={s.scroll} keyboardShouldPersistTaps="handled"><Blocos>
        <Text style={s.d}>Toque no perfil para ligar ou desligar a função. Vale para todos os espaços desse perfil em até 30 segundos. * = diferente do padrão. — = não existe nesse perfil.</Text>
        <TextInput testID="pf-busca" value={busca} onChangeText={setBusca} placeholder="Buscar função" placeholderTextColor={colors.muted} style={s.input} />
        {msg ? <Text style={msg.ok ? s.ok : s.err} testID="pf-msg">{msg.t}</Text> : null}
        {!dados ? <ActivityIndicator color={colors.brandPrimary} /> : (
          <>
            {bloco("Módulos de gestão", mods, "pf-modulos")}
            {bloco("Serviços", svcs, "pf-servicos")}
          </>
        )}
      </Blocos></ScrollView>
    </View>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  scroll: { gap: spacing.md, padding: spacing.lg, width: "100%", maxWidth: "100%", alignSelf: "center" },
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary },
  t: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  d: { fontSize: fontSize.sm, lineHeight: 20, color: colors.muted },
  linha: { gap: spacing.xs, paddingVertical: spacing.sm, borderTopWidth: 1, borderTopColor: colors.divider },
  nome: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  row: { flexDirection: "row", gap: spacing.xs },
  chip: { flex: 1, minHeight: 44, paddingHorizontal: spacing.xs, borderRadius: radius.pill, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  chipOn: { backgroundColor: colors.brandPrimary },
  chipNa: { borderColor: colors.divider, borderStyle: "dashed", backgroundColor: colors.surface },
  chipT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.brandPrimary },
  naT: { fontSize: fontSize.sm, color: colors.muted },
  input: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, paddingHorizontal: spacing.md, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surface },
  ok: { fontSize: fontSize.sm, color: colors.success, fontWeight: "700" },
  err: { fontSize: fontSize.sm, color: colors.error, fontWeight: "700" },
});
