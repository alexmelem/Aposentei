import { Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";

const brl = (v: number) => `R$ ${v.toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
type Cel = string | boolean;

/** Básico, Intermediário e Pró lado a lado; o CRM incluído fica em destaque. Toque numa coluna para escolher. */
export function ComparativoPlanos({ planos, sel, atual, onEscolher }: { planos: any[]; sel: string | null; atual?: string | null; onEscolher: (plano: string) => void }) {
  if (planos.length < 2) return null;
  const linhas: { k: string; t: string; v: (p: any) => Cel; destaque?: boolean }[] = [
    { k: "preco", t: "Preço por mês", v: (p) => brl(p.tabela_mensal) },
    { k: "usuarios", t: "Usuários incluídos", v: (p) => String(p.assentos) },
    { k: "creditos", t: "Créditos de IA por mês", v: (p) => String(p.limite_mes) },
    { k: "crm", t: "CRM (funil, tarefas e WhatsApp)", v: (p) => !p.plano.endsWith("_escritorio") && /_(inter|pro)$/.test(p.plano), destaque: true },
    { k: "marca", t: "Marca própria e peças judiciais", v: (p) => (p.plano.endsWith("_pro") ? true : "R$ 49,90 cada") },
    { k: "servicos", t: "Todos os serviços do perfil", v: () => true },
  ];
  return (
    <View style={s.box} testID="planos-comparativo">
      <Text style={s.h}>Compare os planos</Text>
      <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ flexGrow: 1 }}>
        <View style={{ flex: 1, minWidth: 340 }}>
          <View style={s.linha}>
            <View style={s.rot} />
            {planos.map((p) => (
              <Pressable key={p.plano} testID={`comparativo-col-${p.plano}`} onPress={() => onEscolher(p.plano)} accessibilityRole="button"
                style={[s.cab, sel === p.plano && s.cabOn]}>
                <Text style={[s.nivel, sel === p.plano && { color: colors.onBrandPrimary }]}>{p.nivel}</Text>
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
      </ScrollView>
      <Text style={s.mini}>Toque num plano para escolher. Os serviços com IA dentro do CRM gastam crédito.</Text>
    </View>
  );
}

const s = StyleSheet.create({
  box: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.lg, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  linha: { flexDirection: "row", alignItems: "stretch", borderBottomWidth: 1, borderBottomColor: colors.divider },
  destaque: { backgroundColor: colors.brandTertiary },
  rot: { flex: 1.4 },
  rotT: { flex: 1.4, fontSize: fontSize.sm, color: colors.muted, paddingVertical: spacing.sm, paddingRight: spacing.xs },
  cab: { flex: 1, minHeight: 56, alignItems: "center", justifyContent: "center", borderTopLeftRadius: radius.md, borderTopRightRadius: radius.md, paddingHorizontal: 4 },
  cabOn: { backgroundColor: colors.brandPrimary },
  nivel: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onSurface, textAlign: "center" },
  cel: { flex: 1, alignItems: "center", justifyContent: "center", paddingVertical: spacing.sm, paddingHorizontal: 4 },
  celOn: { borderLeftWidth: 2, borderRightWidth: 2, borderColor: colors.brandPrimary },
  val: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface, textAlign: "center" },
  incl: { fontSize: 12, fontWeight: "800", color: colors.success },
  mini: { fontSize: 13, color: colors.muted },
});
