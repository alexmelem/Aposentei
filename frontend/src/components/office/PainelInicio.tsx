import { Pressable, StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { ConsultasLista } from "@/src/components/consultas/ConsultasLista";
import { PainelClientes } from "@/src/components/office/PainelClientes";

type Props = {
  nome?: string; escritorio?: string; clients: any[]; cases: any[]; wide: boolean;
  onAbrirCliente: (id: string) => void; onNovoCasoCliente: (c: { client_id: string; nome: string }) => void;
  onNovoCliente: () => void; onImportarCnis: () => void; onNovoCaso: () => void; onVerClientes: () => void; onVerCasos: () => void;
};

const quando = (iso?: string) => {
  if (!iso) return "";
  const dias = Math.floor((Date.now() - new Date(iso).getTime()) / 86400000);
  return dias <= 0 ? "hoje" : dias === 1 ? "ontem" : dias < 30 ? `${dias} dias atrás` : new Date(iso).toLocaleDateString("pt-BR");
};

/** Início do escritório: saudação, números da carteira, ações rápidas e atualizações recentes. */
export function PainelInicio({ nome, escritorio, clients, cases, wide, onAbrirCliente, onNovoCasoCliente, onNovoCliente, onImportarCnis, onNovoCaso, onVerClientes, onVerCasos }: Props) {
  const versoes = cases.reduce((t, c) => t + (Number(c.versions) || 0), 0);
  const kpis = [
    { k: "clientes", rot: "Clientes", n: clients.length, icon: "account-group-outline", cor: colors.brandPrimary, onPress: onVerClientes },
    { k: "casos", rot: "Casos", n: cases.length, icon: "folder-account-outline", cor: colors.brandSecondary, onPress: onVerCasos },
    { k: "analises", rot: "Análises", n: versoes, icon: "check-decagram-outline", cor: colors.success, onPress: onVerCasos },
  ];
  const recentes = [
    ...cases.map((c) => ({ id: `c-${c.case_id}`, icon: "folder-outline", cor: colors.brandSecondary, t: c.title, s: `${c.versions || 0} versão(ões) da análise`, at: c.created_at, onPress: onVerCasos })),
    ...clients.map((c) => ({ id: `p-${c.client_id}`, icon: "account-plus-outline", cor: colors.brandPrimary, t: `Cliente cadastrado · ${c.name}`, s: c.contact || "sem contato", at: c.created_at, onPress: onVerClientes })),
  ].sort((a, b) => String(b.at || "").localeCompare(String(a.at || ""))).slice(0, 6);
  const primeiro = (nome || "").trim().split(/\s+/)[0];

  return (
    <View style={{ gap: spacing.lg }} testID="office-inicio">
      <View>
        <Text style={s.ola} testID="office-ola">Olá{primeiro ? `, ${primeiro}` : ""}</Text>
        <Text style={s.sub}>{escritorio || "Gestão previdenciária"}</Text>
      </View>
      <View style={s.kpis}>
        {kpis.map((x) => (
          <Pressable key={x.k} testID={`office-kpi-${x.k}`} onPress={x.onPress} style={({ pressed }) => [s.kpi, pressed && { opacity: 0.8 }]} accessibilityRole="button" accessibilityLabel={`${x.rot}: ${x.n}`}>
            <View style={[s.kIcon, { backgroundColor: colors.brandTertiary }]}><MaterialCommunityIcons name={x.icon as any} size={22} color={x.cor} /></View>
            <Text style={s.kRot} numberOfLines={1}>{x.rot}</Text>
            <Text style={[s.kN, { color: x.cor }]}>{x.n}</Text>
          </Pressable>
        ))}
      </View>
      <View style={{ gap: spacing.sm }}>
        <Text style={s.h}>Ações rápidas</Text>
        <View style={[s.acoes, wide && { flexWrap: "nowrap" }]}>
          {[{ k: "novo-cliente", t: "Novo cliente", icon: "plus", fn: onNovoCliente }, { k: "importar-cnis", t: "Importar CNIS", icon: "folder-open-outline", fn: onImportarCnis },
            { k: "novo-caso", t: "Abrir caso", icon: "folder-plus-outline", fn: onNovoCaso }].map((a) => (
            <Pressable key={a.k} testID={`office-acao-${a.k}`} onPress={a.fn} style={({ pressed }) => [s.acao, pressed && { opacity: 0.8 }]} accessibilityRole="button">
              <MaterialCommunityIcons name={a.icon as any} size={20} color={colors.brandPrimary} />
              <Text style={s.acaoT}>{a.t}</Text>
            </Pressable>
          ))}
        </View>
      </View>
      <PainelClientes wide={wide} onAbrirCliente={onAbrirCliente} onNovoCaso={onNovoCasoCliente} />
      <ConsultasLista modo="espaco" limite={6} titulo="Últimos serviços usados" vazio="Os serviços usados nos casos aparecem aqui para acompanhar. Toque num deles para emitir os relatórios do cliente." testID="office-ultimos" />
      <View style={{ gap: spacing.sm }} testID="office-clients">
        <Text style={s.h}>Atualizações recentes</Text>
        {recentes.length ? recentes.map((r) => (
          <Pressable key={r.id} testID={`office-recente-${r.id}`} onPress={r.onPress} style={({ pressed }) => [s.item, pressed && { opacity: 0.85 }]} accessibilityRole="button">
            <View style={[s.iIcon, { backgroundColor: colors.brandTertiary }]}><MaterialCommunityIcons name={r.icon as any} size={22} color={r.cor} /></View>
            <View style={{ flex: 1, minWidth: 0 }}>
              <Text style={s.iT} numberOfLines={2}>{r.t}</Text>
              <Text style={s.iS} numberOfLines={1}>{r.s}{r.at ? ` · ${quando(r.at)}` : ""}</Text>
            </View>
            <MaterialCommunityIcons name="chevron-right" size={22} color={colors.muted} />
          </Pressable>
        )) : (
          <View style={s.vazio}>
            <MaterialCommunityIcons name="briefcase-outline" size={36} color={colors.brandPrimary} />
            <Text style={s.iT}>Nada por aqui ainda</Text>
            <Text style={[s.iS, { textAlign: "center" }]}>Cadastre um cliente ou importe um CNIS para começar.</Text>
          </View>
        )}
      </View>
    </View>
  );
}

const s = StyleSheet.create({
  ola: { fontSize: 28, fontWeight: "800", color: colors.onSurface },
  sub: { fontSize: fontSize.sm, color: colors.muted, marginTop: 2 },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  kpis: { flexDirection: "row", gap: spacing.sm },
  kpi: { flex: 1, minWidth: 0, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface, gap: 4 },
  kIcon: { width: 40, height: 40, borderRadius: 10, alignItems: "center", justifyContent: "center", marginBottom: 4 },
  kRot: { fontSize: 16, color: colors.muted, fontWeight: "600" },
  kN: { fontSize: 28, fontWeight: "800" },
  acoes: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  acao: { flexGrow: 1, flexBasis: 140, flexDirection: "row", alignItems: "center", justifyContent: "center", gap: spacing.xs, minHeight: 52, paddingHorizontal: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  acaoT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  item: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 68, padding: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  iIcon: { width: 44, height: 44, borderRadius: 10, alignItems: "center", justifyContent: "center" },
  iT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  iS: { fontSize: 16, color: colors.muted, marginTop: 2 },
  vazio: { alignItems: "center", gap: spacing.xs, padding: spacing.lg, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, borderStyle: "dashed" },
});
