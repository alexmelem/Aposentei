import { useMemo, useState } from "react";
import { Pressable, Text, TextInput, View } from "react-native";
import { useRouter } from "expo-router";
import { colors, fontSize, spacing } from "@/src/theme";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { GRUPOS_FINALIDADE, listarServicosParaPerfil, type PerfilAposentei } from "@/src/screens/AposenteiTelaServicosTrilha";
import { atalhosDoPerfil, FAMILIAS_EXTRAS, type Atalho, type PerfilEspaco } from "@/src/catalogoUnificado";
import { cs } from "./crm/estilo";
import { api } from "@/src/utils/api";

const PERFIL: Record<string, PerfilAposentei> = { escritorio: "escritorio_advogado", contabil: "contador", empresa: "empresa" };

/** Aba Serviços do espaço, sempre pelo cliente: 1) consultar ou cadastrar o cliente, 2) escolher o serviço, 3) trilha (no caso aberto do cliente ou num caso novo). */
export function CasosTrilha({ kind, casos: todos, clientes, officeId, onNovoCliente, onCasoCriado }: { kind: string; casos: any[]; clientes: any[]; officeId?: string | null; onNovoCliente: () => void; onCasoCriado?: () => void }) {
  const router = useRouter();
  const perfil = PERFIL[kind] || "escritorio_advogado";
  const casos = todos.filter((c) => !["encerrado", "arquivado"].includes(c.status));
  const [cli, setCli] = useState<string>("");
  const [buscaCli, setBuscaCli] = useState("");
  const [abrindo, setAbrindo] = useState(false);
  const [erro, setErro] = useState("");
  const [busca, setBusca] = useState("");
  const cliente = clientes.find((c) => c.client_id === cli);
  const achados = clientes.filter((c) => { const t = buscaCli.trim().toLowerCase(); return !t || `${c.name} ${c.cpf || ""} ${c.contact || ""}`.toLowerCase().includes(t); }).slice(0, 30);
  const casoDoCliente = async (titulo: string): Promise<string> => {  // usa o caso aberto mais recente do cliente; sem caso, abre um
    const ab = casos.find((c) => c.client_id === cli);
    if (ab) return ab.case_id;
    const r = await api<{ case_id: string }>("/office/cases", { method: "POST", ...(officeId ? { headers: { "X-Office-Id": officeId } } : {}), body: JSON.stringify({ client_id: cli, title: `${titulo} — ${cliente?.name || "cliente"}`.slice(0, 120) }) });
    onCasoCriado?.();
    return r.case_id;
  };
  const comCaso = async (titulo: string, ir: (caso: string) => void) => {
    if (!cli || abrindo) return;
    setAbrindo(true); setErro("");
    try { ir(await casoDoCliente(titulo)); } catch { setErro("Não foi possível abrir o caso deste cliente agora."); } finally { setAbrindo(false); }
  };
  const servicos = useMemo(() => listarServicosParaPerfil(perfil, busca), [perfil, busca]);
  const atalhos = useMemo(() => atalhosDoPerfil((["escritorio", "contabil", "empresa"].includes(kind) ? kind : "escritorio") as PerfilEspaco, busca), [kind, busca]);
  const [abertas, setAbertas] = useState<Set<string>>(new Set());  // famílias começam recolhidas
  const familias = [
    ...GRUPOS_FINALIDADE.map((g) => ({ id: g.id as string, titulo: g.titulo, sub: g.subtitulo, itens: servicos.filter((x) => x.grupo === g.id).map((x) => ({ slug: x.slug, nome: x.nome, resumo: x.resumoDemanda, at: null as Atalho | null })) })),
    ...FAMILIAS_EXTRAS.map((f) => ({ id: f.id as string, titulo: f.titulo, sub: atalhos.filter((a) => a.familia === f.id).map((a) => a.nome).join(" · "), itens: atalhos.filter((a) => a.familia === f.id).map((a) => ({ slug: a.slug, nome: a.nome, resumo: a.resumo, at: a as Atalho | null })) })),
  ].filter((f) => f.itens.length);
  const abrirAtalho = (a: Atalho) => comCaso(a.nome, (caso) => {
    if (a.rota) router.push({ pathname: a.rota, params: { caso } } as any);
    else router.push({ pathname: "/espaco-servico/[slug]", params: { slug: a.slug, caso } } as any);
  });
  const alternar = (id: string) => setAbertas((x) => { const n = new Set(x); if (n.has(id)) n.delete(id); else n.add(id); return n; });
  const abrir = (servico: string, nome: string) => comCaso(nome, (caso) => router.push({ pathname: "/trilha", params: { caso, perfil, servico } } as any));
  return (
    <View style={[cs.card, { gap: spacing.sm }]} testID="office-casos-trilha">
      <Text style={cs.nome}>1. Cliente</Text>
      {cliente ? (
        <View style={{ flexDirection: "row", alignItems: "center", gap: spacing.sm, padding: spacing.sm, borderRadius: 10, borderWidth: 1.5, borderColor: colors.brandPrimary, backgroundColor: colors.brandTertiary }} testID="office-cliente-escolhido">
          <MaterialCommunityIcons name="account-check-outline" size={26} color={colors.brandPrimary} />
          <Text style={{ flex: 1, fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface }} numberOfLines={1}>{cliente.name}</Text>
          <Pressable onPress={() => setCli("")} style={{ minHeight: 44, justifyContent: "center" }} testID="office-cliente-trocar" accessibilityRole="button"><Text style={{ color: colors.brandPrimary, fontWeight: "800" }}>Trocar</Text></Pressable>
        </View>
      ) : (
        <View style={{ gap: spacing.sm }}>
          <View style={{ flexDirection: "row", gap: spacing.sm, flexWrap: "wrap" }}>
            <TextInput value={buscaCli} onChangeText={setBuscaCli} placeholder="Consultar cliente: nome, CPF ou contato" placeholderTextColor={colors.muted} testID="office-cliente-busca"
              style={{ flex: 1, minWidth: 200, minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: 10, paddingHorizontal: spacing.md, color: colors.onSurface, backgroundColor: colors.surface }} />
            <Pressable onPress={onNovoCliente} testID="office-cliente-novo" accessibilityRole="button"
              style={{ minHeight: 48, paddingHorizontal: spacing.md, borderRadius: 10, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", flexDirection: "row", gap: 6 }}>
              <MaterialCommunityIcons name="account-plus-outline" size={20} color={colors.onBrandPrimary} />
              <Text style={{ color: colors.onBrandPrimary, fontWeight: "800" }}>Cadastrar novo cliente</Text>
            </Pressable>
          </View>
          {clientes.length === 0 ? <Text style={cs.p} testID="office-casos-vazio">Nenhum cliente ainda. Cadastre o primeiro para começar um serviço.</Text> : (
            <View style={{ flexDirection: "row", flexWrap: "wrap", gap: spacing.sm }} testID="office-clientes-lista">
              {achados.map((c) => (
                <Pressable key={c.client_id} onPress={() => setCli(c.client_id)} testID={`office-cliente-${c.client_id}`} accessibilityRole="button"
                  style={{ minHeight: 44, justifyContent: "center", paddingHorizontal: spacing.md, borderRadius: 10, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface, maxWidth: "100%" }}>
                  <Text style={[cs.p, { color: colors.onSurface, fontWeight: "700" }]} numberOfLines={1}>{c.name}</Text>
                </Pressable>
              ))}
              {!achados.length ? <Text style={cs.p}>Nenhum cliente encontrado. Cadastre um novo.</Text> : null}
            </View>
          )}
        </View>
      )}
      <Text style={[cs.nome, { marginTop: spacing.sm }]}>2. Serviço que o cliente precisa</Text>
      <Text style={cs.p}>{cliente ? "Escolha o serviço: abre a trilha no caso do cliente (se não houver caso aberto, um novo é criado). No previdenciário, a trilha segue para Tempo e Salários de contribuição." : "Escolha o cliente acima para liberar os serviços."}</Text>
      {abrindo ? <Text style={cs.p}>Abrindo o caso…</Text> : null}
      {erro ? <Text style={[cs.p, { color: colors.error, fontWeight: "700" }]}>{erro}</Text> : null}
      <TextInput value={busca} onChangeText={setBusca} placeholder="Buscar serviço" placeholderTextColor={colors.muted} testID="office-servicos-busca"
        style={{ minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: 10, paddingHorizontal: spacing.md, color: colors.onSurface, backgroundColor: colors.surface }} />
      {familias.length === 0 ? <Text style={cs.p} testID="office-servicos-vazio">Nenhum serviço encontrado para “{busca}”.</Text> : null}
      <View style={{ gap: spacing.sm }} testID="office-servicos-lista">
        {familias.map((f) => {
          const on = abertas.has(f.id) || !!busca.trim();  // na busca, mostra o que achou
          return (
            <View key={f.id} style={{ borderWidth: 1, borderColor: on ? colors.brandPrimary : colors.border, borderRadius: 12, backgroundColor: colors.surface, overflow: "hidden" }} testID={`office-familia-${f.id}`}>
              <Pressable onPress={() => alternar(f.id)} accessibilityRole="button" accessibilityState={{ expanded: on }} aria-expanded={on} testID={`office-familia-${f.id}-abrir`}
                style={({ pressed }) => [{ flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 64, padding: spacing.md, backgroundColor: on ? colors.brandTertiary : colors.surface }, pressed && { opacity: 0.85 }]}>
                <View style={{ flex: 1, gap: 2 }}>
                  <Text style={{ fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface }}>{f.titulo}</Text>
                  <Text style={cs.p} numberOfLines={2}>{f.itens.length} {f.itens.length === 1 ? "serviço" : "serviços"} · {f.sub}</Text>
                </View>
                <MaterialCommunityIcons name={on ? "chevron-up" : "chevron-down"} size={28} color={colors.brandPrimary} />
              </Pressable>
              {on ? (
                <View style={{ flexDirection: "row", flexWrap: "wrap", gap: spacing.sm, padding: spacing.sm }}>
                  {f.itens.map((sv) => (
                    <Pressable key={sv.slug} onPress={() => (sv.at ? abrirAtalho(sv.at) : abrir(sv.slug, sv.nome))} disabled={!cli || abrindo} testID={`office-servico-${sv.slug}`} accessibilityRole="button"
                      style={({ pressed }) => [{ flexGrow: 1, flexBasis: 260, maxWidth: 520, minHeight: 64, padding: spacing.sm, borderRadius: 10, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface, gap: 2, opacity: cli ? 1 : 0.6 }, pressed && { opacity: 0.8 }]}>
                      <Text style={{ color: colors.onSurface, fontWeight: "800" }} numberOfLines={2}>{sv.nome}</Text>
                      <Text style={cs.p} numberOfLines={2}>{sv.resumo}</Text>
                    </Pressable>
                  ))}
                </View>
              ) : null}
            </View>
          );
        })}
      </View>
    </View>
  );
}
