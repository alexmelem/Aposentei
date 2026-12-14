import { useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

/** Escolher o estado ou o município na lista já cadastrada (sem digitar o nome inteiro). */
export function EscolherEnte({ tipo, valor, onEscolher, testID }: { tipo: "estado" | "municipio"; valor: string; onEscolher: (nome: string) => void; testID: string }) {
  const [q, setQ] = useState("");
  const [lista, setLista] = useState<any[]>([]);
  useEffect(() => {
    if (tipo === "municipio" && q.trim().length < 2) { setLista([]); return; }
    const t = setTimeout(() => api<any[]>(`/entes-rpps?tipo=${tipo}&q=${encodeURIComponent(q.trim())}`).then(setLista).catch(() => setLista([])), 250);
    return () => clearTimeout(t);
  }, [tipo, q]);
  return (
    <View style={{ gap: spacing.xs }}>
      {tipo === "municipio" ? (
        <TextInput value={q} onChangeText={setQ} placeholder="Digite parte do nome do município" style={s.input} placeholderTextColor={colors.muted} testID={`${testID}-busca`} />
      ) : null}
      {valor ? <Text style={s.sel} testID={`${testID}-escolhido`}>Escolhido: {valor}</Text> : null}
      <View style={s.grade}>
        {lista.map((x) => (
          <Pressable key={x.nome} onPress={() => onEscolher(x.nome)} style={[s.chip, valor === x.nome && s.on]} testID={`${testID}-op-${x.nome}`} accessibilityRole="button">
            <Text style={[s.chipT, valor === x.nome && { color: colors.onBrandPrimary }]}>{x.nome}{x.possui_rpps === false ? " · INSS" : ""}</Text>
          </Pressable>
        ))}
      </View>
      {tipo === "municipio" && q.trim().length >= 2 && !lista.length ? <Text style={s.small}>Não está na lista. Escreva o nome como “Cidade/UF” e responda a pergunta abaixo.</Text> : null}
      {tipo === "municipio" && q.trim().length >= 2 && !lista.length ? (
        <Pressable onPress={() => onEscolher(q.trim())} style={s.chip} testID={`${testID}-usar-digitado`} accessibilityRole="button"><Text style={s.chipT}>Usar “{q.trim()}”</Text></Pressable>
      ) : null}
    </View>
  );
}

const s = StyleSheet.create({
  input: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.md, fontSize: fontSize.base, color: colors.onSurface },
  grade: { flexDirection: "row", flexWrap: "wrap", gap: 6 },
  chip: { minHeight: 44, minWidth: 52, paddingHorizontal: 10, borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  on: { backgroundColor: colors.brandPrimary },
  chipT: { color: colors.brandPrimary, fontWeight: "700", fontSize: fontSize.sm },
  sel: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onSurface },
  small: { fontSize: fontSize.sm, color: colors.muted },
});
