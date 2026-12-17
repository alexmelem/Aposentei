import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Platform, Pressable, StyleSheet, Text, View } from "react-native";
import { useFocusEffect, useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ListRow } from "@/src/components/ui/ListRow";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

type Kind = "contabil" | "empresa" | "escritorio";
const TXT = {
  escritorio: { h: "Ferramentas do escritório", sem: "Crie o espaço do escritório para cadastrar clientes e usar os serviços." },
  contabil: { h: "Ferramentas contábeis", sem: "Crie o espaço da sua contabilidade para usar as ferramentas e cadastrar clientes." },
  empresa: { h: "Serviços para a sua empresa", sem: "Crie o espaço da empresa para contratar os serviços com o CNPJ." },
};

/** Início do contador (ferramentas, créditos e clientes) e da empresa (serviços), sempre do espaço ativo da sessão. */
export function PainelPerfil({ kind, rk = 0 }: { kind: Kind; rk?: number }) {
  const router = useRouter();
  const [st, setSt] = useState<{ ok: boolean; erro?: boolean; trocar?: any; suspenso?: string | null; site?: boolean; nome?: string; servicos: any[]; clientes: any[]; saldo: number | null } | null>(null);

  const load = useCallback(async () => {
    try {
      const mine = await api<any[]>("/offices/mine");
      const esp = mine.length ? await api<any>("/espacos").catch(() => null) : null;
      const ativo = esp?.espacos?.find((e: any) => e.atual)?.office_id;
      const off = mine.find((m) => m.office_id === ativo) || mine[0];
      if (!off || off.kind !== kind) {  // espaço ativo é de outro tipo: oferece a troca antes de criar um novo
        setSt({ ok: false, trocar: mine.find((m) => m.kind === kind) || null, servicos: [], clientes: [], saldo: null }); return;
      }
      const suspenso = esp?.espacos?.find((e: any) => e.office_id === off.office_id)?.suspenso || null;
      if (Platform.OS !== "web") { setSt({ ok: true, suspenso, nome: off.name, servicos: [], clientes: [], saldo: null, site: true }); return; }  // Regra 07: o app só opera o espaço consumidor
      const [sv, cl, bi] = await Promise.all([
        api<any>("/espaco/servicos").catch(() => ({ servicos: [] })),
        kind === "contabil" ? api<any[]>("/office/clients").catch(() => []) : Promise.resolve([]),
        api<any>("/office/billing").catch(() => null),
      ]);
      setSt({ ok: true, suspenso, nome: off.name, servicos: (sv.servicos || []).filter((x: any) => !x.outro_perfil).sort((a: any, b: any) => a.ordem - b.ordem), clientes: cl || [], saldo: bi?.saldo?.total ?? null });
    } catch { setSt({ ok: false, erro: true, servicos: [], clientes: [], saldo: null }); }
  }, [kind]);
  useEffect(() => { if (rk) load(); }, [rk, load]);
  const trocar = async (id: string) => {
    setSt(null);
    try { await api("/espacos/ativo", { method: "POST", body: JSON.stringify({ office_id: id }) }); } catch {}
    load();
  };
  useFocusEffect(useCallback(() => { load(); }, [load]));

  if (!st) return <ActivityIndicator color={colors.brandPrimary} testID="painel-loading" />;
  if (st.erro) return (
    <Pressable testID="painel-erro" onPress={() => { setSt(null); load(); }} style={s.cta} accessibilityRole="button">
      <View style={{ flex: 1, gap: 4 }}><Text style={s.ctaT}>Não foi possível carregar</Text><Text style={s.sub}>Toque para tentar de novo.</Text></View>
      <MaterialCommunityIcons name="refresh" size={28} color={colors.brandPrimary} />
    </Pressable>
  );
  if (st.trocar) return (
    <Pressable testID="painel-trocar-espaco" onPress={() => trocar(st.trocar.office_id)} style={s.cta} accessibilityRole="button">
      <View style={{ flex: 1, gap: 4 }}><Text style={s.ctaT}>Trocar para {st.trocar.name}</Text><Text style={s.sub}>O espaço aberto agora é de outro tipo. Troque para ver suas ferramentas {kind === "contabil" ? "contábeis" : kind === "escritorio" ? "do escritório" : "da empresa"}.</Text></View>
      <MaterialCommunityIcons name="swap-horizontal" size={28} color={colors.brandPrimary} />
    </Pressable>
  );
  if (!st.ok) return (
    <Pressable testID="painel-criar-espaco" onPress={() => router.push({ pathname: "/escritorio", params: { perfil: kind } } as any)} style={s.cta} accessibilityRole="button">
      <View style={{ flex: 1, gap: 4 }}><Text style={s.ctaT}>Criar meu espaço</Text><Text style={s.sub}>{TXT[kind].sem}</Text></View>
      <MaterialCommunityIcons name="chevron-right" size={28} color={colors.brandPrimary} />
    </Pressable>
  );

  if (st.site) return (
    <View style={s.cta} testID="painel-so-site">
      <MaterialCommunityIcons name="monitor" size={28} color={colors.brandPrimary} />
      <View style={{ flex: 1, gap: 4 }}><Text style={s.ctaT}>{st.nome}</Text><Text style={s.sub}>As ferramentas {kind === "contabil" ? "contábeis" : kind === "escritorio" ? "do escritório" : "da empresa"} abrem no site do Aposentei!, pelo navegador do computador ou do celular, com a mesma conta.</Text></View>
    </View>
  );
  const abrir = (x: any) => router.push(x.pode ? ({ pathname: "/espaco-servico/[slug]", params: { slug: x.slug } } as any) : "/escritorio");
  return (
    <View style={{ gap: spacing.xl }} testID={`painel-${kind}`}>
      <View style={s.topo}>
        <View style={{ flex: 1 }}><Text style={s.sub}>Espaço ativo</Text><Text style={s.nome} numberOfLines={2}>{st.nome}</Text></View>
        {st.saldo !== null ? <Pressable testID="painel-saldo" onPress={() => router.push("/escritorio")} style={s.saldo} accessibilityRole="button" accessibilityLabel={`${st.saldo} créditos`}>
          <Text style={s.saldoN}>{st.saldo}</Text><Text style={s.sub}>créditos</Text>
        </Pressable> : null}
      </View>

      {st.suspenso ? <Pressable testID="painel-suspenso" onPress={() => router.push("/registro" as any)} style={s.aviso} accessibilityRole="button">
        <MaterialCommunityIcons name="alert-outline" size={24} color={colors.error} />
        <Text style={[s.sub, { flex: 1, color: colors.onSurface }]}>{st.suspenso}. Toque para declarar.</Text>
      </Pressable> : null}
      <View testID="painel-servicos">
        <Text style={s.h2}>{TXT[kind].h}</Text>
        <View style={s.grid}>
          {st.servicos.map((x) => (
            <Pressable key={x.slug} testID={`painel-servico-${x.slug}`} onPress={() => abrir(x)} accessibilityRole="button" accessibilityLabel={x.pode ? x.nome : `${x.nome}. Travado: ${x.texto || ""}`}
              style={({ pressed }) => [s.tile, !x.pode && { borderStyle: "dashed" }, pressed && { borderColor: colors.brandPrimary }]}>
              <MaterialCommunityIcons name={x.pode ? "briefcase-check-outline" : "lock-outline"} size={24} color={colors.brandPrimary} />
              <Text style={s.tileT}>{x.nome}</Text>
              {!x.pode && x.texto ? <Text style={[s.sub, { color: colors.onSurface }]}>{x.texto.replace(/ Quer abrir esse espaço agora\?/, "")}</Text> : null}
            </Pressable>
          ))}
        </View>
        {!st.servicos.length ? <Text style={s.sub}>Nenhum serviço disponível neste espaço.</Text> : null}
        <ListRow testID="painel-outros-perfis" title="Serviços dos outros perfis" sub="Use no mesmo espaço, sem criar outra empresa ou escritório" onPress={() => router.push("/escritorio")} />
        {kind === "contabil" ? <ListRow testID="painel-ler-cnis" title="Ler CNIS e PPP" sub="Leitura dos documentos dos clientes" onPress={() => router.push("/office-tools" as any)} />
          : <ListRow testID="painel-empresa-ppp" title="Guia de orientação da empresa" sub="Perguntas sobre exposição, PPP e laudos" onPress={() => router.push("/office-empresa" as any)} />}
      </View>

      {kind === "contabil" ? <View testID="painel-clientes">
        <Text style={s.h2}>Clientes</Text>
        {st.clientes.slice(0, 5).map((c) => <ListRow key={c.client_id} testID={`painel-cliente-${c.client_id}`} title={c.name} sub={c.contact || "Sem contato"} onPress={() => router.push("/escritorio")} />)}
        {!st.clientes.length ? <Text style={s.sub}>Nenhum cliente ainda.</Text> : null}
        <ListRow testID="painel-ver-clientes" title={st.clientes.length > 5 ? `Ver todos (${st.clientes.length})` : "Adicionar ou ver clientes"} onPress={() => router.push("/escritorio")} />
      </View> : null}
    </View>
  );
}

const s = StyleSheet.create({
  topo: { flexDirection: "row", alignItems: "center", gap: spacing.md, padding: spacing.lg, borderRadius: radius.lg, backgroundColor: colors.surfaceSecondary, borderWidth: 1, borderColor: colors.brandTertiary },
  nome: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  saldo: { alignItems: "center", minWidth: 72, minHeight: 56, justifyContent: "center" },
  saldoN: { fontSize: 28, fontWeight: "800", color: colors.brandPrimary },
  h2: { fontSize: fontSize.lg, fontWeight: "700", color: colors.onSurface, marginBottom: spacing.sm },
  grid: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm, marginBottom: spacing.sm },
  tile: { flexGrow: 1, flexBasis: "46%", minHeight: 96, padding: spacing.md, gap: spacing.xs, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary },
  tileT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface, lineHeight: 20 },
  sub: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  aviso: { flexDirection: "row", alignItems: "center", gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.error, minHeight: 56 },
  cta: { flexDirection: "row", alignItems: "center", gap: spacing.md, padding: spacing.lg, borderRadius: radius.lg, borderWidth: 1, borderColor: colors.brandPrimary, minHeight: 96 },
  ctaT: { fontSize: fontSize.lg, fontWeight: "800", color: colors.brandPrimary },
});
