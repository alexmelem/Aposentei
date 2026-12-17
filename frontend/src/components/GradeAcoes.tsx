import { ReactNode, useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";

export type Acao = { id: string; nome: string; sub?: string; grupo: string; icone?: string; off?: boolean };

/** Padrão das telas com muitas opções: busca, "Ações frequentes" em cartões e "Todas as ações" em grupos que abrem uma grade de 2 colunas. */
export function GradeAcoes({ acoes, frequentes, selecionada, onEscolher, busca = "Buscar ação ou documento", iconeGrupo, renderAberta, testID = "grade" }: {
  acoes: Acao[]; frequentes: string[]; selecionada?: string | null; onEscolher: (a: Acao) => void; busca?: string;
  iconeGrupo?: (g: string) => string; renderAberta?: (a: Acao) => ReactNode; testID?: string;
}) {
  const [q, setQ] = useState("");
  const [aberto, setAberto] = useState<string | null>(null);
  const [selPrev, setSelPrev] = useState(selecionada);
  if (selPrev !== selecionada) { setSelPrev(selecionada); setAberto(selecionada ? null : acoes.find((a) => a.id === selPrev)?.grupo ?? null); }  // nova escolha (inclusive de fora): o grupo dela abre
  const norm = (t: string) => t.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  const filtradas = q.trim() ? acoes.filter((a) => norm(`${a.nome} ${a.sub || ""} ${a.grupo}`).includes(norm(q.trim()))) : acoes;
  const grupos = Array.from(new Set(filtradas.map((a) => a.grupo)));
  const freq = frequentes.map((id) => acoes.find((a) => a.id === id)).filter(Boolean) as Acao[];
  const aberta = acoes.find((a) => a.id === selecionada);
  return (
    <View style={{ gap: spacing.md }} testID={testID}>
      <View style={s.busca}>
        <MaterialCommunityIcons name="magnify" size={24} color={colors.muted} />
        <TextInput testID={`${testID}-busca`} value={q} onChangeText={setQ} placeholder={busca} placeholderTextColor={colors.muted} style={s.buscaIn} />
      </View>
      {!q.trim() && freq.length ? (<>
        <Text style={s.h}>Ações frequentes</Text>
        {freq.map((a) => (
          <View key={a.id} style={{ gap: spacing.sm }}>
            <Pressable testID={`${testID}-freq-${a.id}`} onPress={() => onEscolher(a)} style={[s.freq, a.off && { opacity: 0.6 }]} accessibilityRole="button" accessibilityState={{ disabled: !!a.off }} aria-disabled={!!a.off}>
              <MaterialCommunityIcons name={(a.icone || "file-document-outline") as any} size={34} color={colors.brandPrimary} />
              <View style={{ flex: 1, minWidth: 0 }}>
                <Text style={s.freqT}>{a.nome}</Text>
                {a.sub ? <Text style={s.freqS}>{a.sub}</Text> : null}
              </View>
              <MaterialCommunityIcons name="chevron-right" size={26} color={colors.brandPrimary} />
            </Pressable>
            {selecionada === a.id && renderAberta ? renderAberta(a) : null}
          </View>
        ))}
      </>) : null}
      <Text style={s.h}>{q.trim() ? `Resultado da busca (${filtradas.length})` : "Todas as ações"}</Text>
      {grupos.map((g) => {
        const lista = filtradas.filter((a) => a.grupo === g);
        const on = !!q.trim() || aberto === g || (aberto === null && aberta?.grupo === g);  // serviço escolhido de fora (catálogo, tour): o grupo já abre
        return (
          <View key={g} style={{ gap: spacing.sm }}>
            <Pressable testID={`${testID}-grupo-${g}`} onPress={() => setAberto(on ? "__fechado" : g)} style={s.grupo} accessibilityRole="button" accessibilityState={{ expanded: on }}>
              <MaterialCommunityIcons name={(iconeGrupo?.(g) || "folder-outline") as any} size={26} color={colors.brandPrimary} />
              <Text style={s.grupoT}>{g}</Text>
              <Text style={s.n}>{lista.length}</Text>
              <MaterialCommunityIcons name={on ? "chevron-up" : "chevron-down"} size={26} color={colors.onSurface} />
            </Pressable>
            {on ? <View style={s.grade}>
              {lista.map((a) => (
                <Pressable key={a.id} testID={`${testID}-acao-${a.id}`} onPress={() => onEscolher(a)} accessibilityRole="button" accessibilityState={{ disabled: !!a.off }} aria-disabled={!!a.off}
                  style={[s.tile, selecionada === a.id && s.tileOn, a.off && { opacity: 0.6 }]}>
                  <MaterialCommunityIcons name={(a.icone || "file-document-outline") as any} size={26} color={selecionada === a.id ? colors.onBrandPrimary : colors.brandPrimary} />
                  <Text style={[s.tileT, selecionada === a.id && { color: colors.onBrandPrimary }]} numberOfLines={3}>{a.nome}</Text>
                </Pressable>
              ))}
            </View> : null}
            {aberta && aberta.grupo === g && on && !freq.some((f) => f.id === aberta.id && !q.trim()) && renderAberta ? renderAberta(aberta) : null}
          </View>
        );
      })}
    </View>
  );
}

/** Ícone pelo nome da ação (emitir, listar, consultar, baixar, cancelar...). */
export function iconeAcao(nome: string): string {
  const n = nome.toLowerCase();
  if (/inutiliz|cancel|deletar|excluir|renúncia|renuncia/.test(n)) return "cancel";
  if (/pdf|xml|baixar|download|logotipo/.test(n)) return "download";
  if (/emitir|gerar|emissão|emissao/.test(n)) return "file-check-outline";
  if (/transmi|entreg|declara/.test(n)) return "send-outline";
  if (/listar|lista/.test(n)) return "format-list-bulleted";
  if (/evento|apura/.test(n)) return "calendar-month-outline";
  if (/correção|correcao/.test(n)) return "file-edit-outline";
  if (/e-mail|email|mensag/.test(n)) return "email-outline";
  if (/config|alterar|cadastr|certificado/.test(n)) return "cog-outline";
  return "file-search-outline";
}

const s = StyleSheet.create({
  busca: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 52, paddingHorizontal: spacing.md, borderRadius: radius.pill, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  buscaIn: { flex: 1, fontSize: fontSize.base, color: colors.onSurface, minHeight: 48 },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  freq: { flexDirection: "row", alignItems: "center", gap: spacing.md, minHeight: 76, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.brandTertiary },
  freqT: { fontSize: fontSize.lg, fontWeight: "800", color: colors.brandPrimary },
  freqS: { fontSize: 16, color: colors.onSurface, lineHeight: 22 },
  grupo: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 56, paddingHorizontal: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.brandTertiary },
  grupoT: { flex: 1, fontSize: fontSize.lg, fontWeight: "800", color: colors.brandPrimary },
  n: { minWidth: 36, textAlign: "center", paddingHorizontal: spacing.sm, paddingVertical: 2, borderRadius: radius.pill, backgroundColor: colors.border, fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  grade: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  tile: { flexBasis: "47%", flexGrow: 1, minHeight: 76, alignItems: "center", justifyContent: "center", gap: 4, padding: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  tileOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  tileT: { fontSize: 15, fontWeight: "700", color: colors.brandPrimary, textAlign: "center" },
});
