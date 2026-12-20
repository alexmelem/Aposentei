import { Pressable, StyleSheet, Text, View, useWindowDimensions } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";

const brl = (v: number) => `R$ ${v.toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
type Cel = string | boolean;

/** Básico, Intermediário e Pró lado a lado; o CRM incluído fica em destaque. Toque numa coluna para escolher. */
export function ComparativoPlanos({ planos, sel, atual, adicional, onEscolher }: { planos: any[]; sel: string | null; atual?: string | null; adicional: number; onEscolher: (plano: string) => void }) {
  const estreito = useWindowDimensions().width < 480;  // no celular o nome longo quebra em duas linhas
  if (planos.length < 2) return null;
  const linhas: { k: string; t: string; v: (p: any) => Cel; destaque?: boolean }[] = [
    { k: "preco", t: "Preço por mês", v: (p) => brl(p.tabela_mensal) },
    { k: "usuarios", t: "Usuários incluídos", v: (p) => String(p.assentos) },
    { k: "creditos", t: "Créditos de IA por mês", v: (p) => String(p.limite_mes) },
    { k: "crm", t: "CRM (funil, tarefas e WhatsApp)", v: (p) => !p.plano.endsWith("_escritorio") && /_(inter|pro)$/.test(p.plano), destaque: true },
    { k: "marca", t: "White Label (sua marca)", v: (p) => (p.plano.endsWith("_pro") ? true : `${brl(adicional)} por mês`) },
    { k: "inclusos", t: "Serviços do perfil e conversa com a IA", v: () => true },
    { k: "servicos", t: "Todos os serviços do perfil", v: () => true },
  ];
  return (
    <View style={s.box} testID="planos-comparativo">
      <Text style={s.h}>Compare os planos</Text>
      <View>
          <View style={s.linha}>
            <View style={s.rot} />
            {planos.map((p) => (
              <Pressable key={p.plano} testID={`comparativo-col-${p.plano}`} onPress={() => onEscolher(p.plano)} accessibilityRole="button"
                style={[s.cab, sel === p.plano && s.cabOn]}>
                <Text style={[s.nivel, sel === p.plano && { color: colors.onBrandPrimary }]} >{estreito && p.nivel === "Intermediário" ? "Interme-\ndiário" : p.nivel}</Text>
                {atual === p.plano ? <Text style={[s.mini, sel === p.plano && { color: colors.onBrandPrimary }]}>Seu plano</Text> : null}
              </Pressable>
            ))}
          </View>
          {linhas.map((l) => (
            <View key={l.k} style={[s.linha, l.destaque && s.destaque]} testID={`comparativo-linha-${l.k}`}>
              <Text style={[s.rotT, l.destaque && { fontWeight: "800", color: colors.onSurface }]}>{l.t}</Text>
              {planos.map((p) => {
                const v = l.v(p);
                return (
                  <View key={p.plano} style={[s.cel, sel === p.plano && s.celOn]}>
                    {typeof v === "boolean"
                      ? <MaterialCommunityIcons name={v ? "check-circle" : "close-circle-outline"} size={22} color={v ? colors.success : colors.muted} accessibilityLabel={v ? "Incluído" : "Não incluído"} />
                      : <Text style={s.val}>{v}</Text>}
                    {l.destaque && v === true ? <Text style={s.incl}>Incluído</Text> : null}
                  </View>
                );
              })}
            </View>
          ))}
      </View>
      <Text style={s.mini}>Toque num plano para escolher. Os serviços com IA dentro do CRM gastam crédito.</Text>
    </View>
  );
}

const s = StyleSheet.create({
  box: { gap: spacing.sm, padding: spacing.sm, borderRadius: radius.lg, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  linha: { flexDirection: "row", alignItems: "stretch", borderBottomWidth: 1, borderBottomColor: colors.divider },
  destaque: { backgroundColor: colors.brandTertiary },
  rot: { flex: 1.05 },
  rotT: { flex: 1.05, alignSelf: "center", fontSize: 13, color: colors.muted, paddingVertical: spacing.sm, paddingRight: spacing.xs },
  cab: { flex: 1, minHeight: 56, alignItems: "center", justifyContent: "center", borderTopLeftRadius: radius.md, borderTopRightRadius: radius.md, paddingHorizontal: 2 },
  cabOn: { backgroundColor: colors.brandPrimary },
  nivel: { fontSize: 12, fontWeight: "800", color: colors.onSurface, textAlign: "center" },
  cel: { flex: 1, alignItems: "center", justifyContent: "center", paddingVertical: spacing.sm, paddingHorizontal: 2 },
  celOn: { borderLeftWidth: 2, borderRightWidth: 2, borderColor: colors.brandPrimary },
  val: { fontSize: 13, fontWeight: "700", color: colors.onSurface, textAlign: "center" },
  incl: { fontSize: 12, fontWeight: "800", color: colors.success },
  mini: { fontSize: 13, color: colors.muted },
});
