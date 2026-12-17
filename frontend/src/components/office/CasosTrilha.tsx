import { useEffect, useMemo, useState } from "react";
import { Pressable, ScrollView, Text, TextInput, View } from "react-native";
import { useRouter } from "expo-router";
import { colors, fontSize, spacing } from "@/src/theme";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { GRUPOS_FINALIDADE, listarServicosParaPerfil, type PerfilAposentei } from "@/src/screens/AposenteiTelaServicosTrilha";
import { atalhosDoPerfil, FAMILIAS_EXTRAS, type Atalho, type PerfilEspaco } from "@/src/catalogoUnificado";
import { cs } from "./crm/estilo";
import { api } from "@/src/utils/api";

const PERFIL: Record<string, PerfilAposentei> = { escritorio: "escritorio_advogado", contabil: "contador", empresa: "empresa" };

/** Aba Serviços do espaço, sempre pelo cliente: 1) consultar ou cadastrar o cliente, 2) escolher o serviço, 3) trilha (no caso aberto do cliente ou num caso novo). */
// tipo de cada família de serviços (todos os perfis têm acesso a todos)
export const TIPOS = [{ id: "prev", titulo: "Previdenciários", icone: "account-clock-outline" }, { id: "cont", titulo: "Contábeis", icone: "calculator-variant-outline" }, { id: "adm", titulo: "Administrativos", icone: "briefcase-outline" }] as const;
const TIPO_FAMILIA: Record<string, string> = { vinculos_e_tempo: "prev", regras_e_revisao: "prev", beneficios_e_planejamento: "prev", defesa_e_parecer: "prev", pecas_judiciais: "prev", rotina_e_escritorio: "cont", folha_e_fiscalizacao: "cont" };
const ADM_SLUGS = new Set(["crm-clientes-e-casos", "rotina-administrativa-e-gestao", "acompanhamento-protocolos-e-retornos", "atualizacao-periodica-dados-bases"]);  // rotina do escritório
// serviço tocado antes de escolher o cliente: sobrevive à ida ao cadastro de cliente novo
const pendenteServico: { item: any } = { item: null };
const guardarPendente = (x: any) => { pendenteServico.item = x; };
const tirarPendente = () => { const x = pendenteServico.item; pendenteServico.item = null; return x; };
type Item = { slug: string; nome: string; resumo: string; at: Atalho | null; rota?: string; tipo: string };
// serviços que abrem telas próprias (antes ficavam em "Ferramentas")
const PROPRIOS: Item[] = [
  { slug: "ler-cnis-ppp", nome: "Ler CNIS e PPP", resumo: "Leitura do CNIS e do PPP com vínculos, salários e agentes nocivos.", at: null, rota: "/office-tools", tipo: "prev" },
  { slug: "peca-administrativa-previdenciaria", nome: "Peça administrativa previdenciária", resumo: "Requerimento ou defesa no INSS montados a partir da análise do caso.", at: null, rota: "/espaco-servico/peca-administrativa-previdenciaria", tipo: "prev" },
  { slug: "recurso-administrativo-previdenciario", nome: "Recurso administrativo", resumo: "Recurso ao CRPS a partir da análise do caso. Envie a decisão do INSS para análise.", at: null, rota: "/espaco-servico/recurso-administrativo-previdenciario", tipo: "prev" },
  { slug: "parecer-exigencia-mob", nome: "Parecer sobre exigência e MOB", resumo: "Analisa a carta de exigência ou o MOB e indica o que responder e com quais documentos.", at: null, rota: "/espaco-servico/parecer-exigencia-mob", tipo: "prev" },
  { slug: "peca-judicial-previdenciaria", nome: "Peça judicial previdenciária", resumo: "Petição inicial a partir da análise do caso (minuta completa exige OAB).", at: null, rota: "/espaco-servico/peca-judicial-previdenciaria", tipo: "prev" },
  { slug: "recurso-judicial-previdenciario", nome: "Recurso judicial", resumo: "Recurso contra sentença ou decisão. Envie a decisão para análise.", at: null, rota: "/espaco-servico/recurso-judicial-previdenciario", tipo: "prev" },
  { slug: "preparacao-pericia", nome: "Orientação para perícia", resumo: "O que levar, como se preparar e o que o perito avalia.", at: null, rota: "/espaco-servico/preparacao-pericia", tipo: "prev" },
  { slug: "analise-documental", nome: "Análise documental", resumo: "Análise isolada de documentos: você declara o objetivo e o sistema guia a leitura.", at: null, rota: "/espaco-servico/analise-documental", tipo: "prev" },
  { slug: "peca-administrativa-fiscal", nome: "Peça administrativa fiscal", resumo: "Impugnação ou defesa no órgão fiscal a partir da análise do caso.", at: null, rota: "/espaco-servico/peca-administrativa-fiscal", tipo: "cont" },
  { slug: "peca-judicial-fiscal", nome: "Peça judicial fiscal", resumo: "Peça judicial em matéria fiscal (minuta completa exige OAB).", at: null, rota: "/espaco-servico/peca-judicial-fiscal", tipo: "cont" },
  { slug: "assinatura-digital", nome: "Envio para assinatura digital", resumo: "Manda contratos, procurações e declarações para assinar pelo Autentique (1 crédito por documento).", at: null, rota: "/office-assinaturas", tipo: "adm" },
  { slug: "guia-empresa", nome: "Guia de orientação da empresa", resumo: "Passo a passo de obrigações e documentos da empresa.", at: null, rota: "/office-empresa", tipo: "adm" },
  { slug: "caso-por-codigo", nome: "Abrir caso de cliente por código", resumo: "Recebe o caso que o cliente compartilhou pelo app.", at: null, rota: "/office-transferencia", tipo: "adm" },
];

export function CasosTrilha({ kind, casos: todos, clientes, officeId, tipoInicial, clienteNovo, clienteNovoNome, onNovoCliente, onCasoCriado }: { kind: string; casos: any[]; clientes: any[]; officeId?: string | null; tipoInicial?: string; clienteNovo?: string | null; clienteNovoNome?: string; onNovoCliente: () => void; onCasoCriado?: () => void }) {
  const router = useRouter();
  const perfil = PERFIL[kind] || "escritorio_advogado";
  const casos = todos.filter((c) => !["encerrado", "arquivado"].includes(c.status));
  const [cli, setCli] = useState<string>(clienteNovo || "");
  const [buscaCli, setBuscaCli] = useState("");
  const [abrindo, setAbrindo] = useState(false);
  const [erro, setErro] = useState("");
  const [busca, setBusca] = useState("");
  const cliente = clientes.find((c) => c.client_id === cli);
  const achados = clientes.filter((c) => { const t = buscaCli.trim().toLowerCase(); return !t || `${c.name} ${c.cpf || ""} ${c.contact || ""}`.toLowerCase().includes(t); }).slice(0, 30);
  const casoDoCliente = async (titulo: string, id = cli): Promise<string> => {  // usa o caso aberto mais recente do cliente; sem caso, abre um
    const ab = casos.find((c) => c.client_id === id);
    if (ab) return ab.case_id;
    const r = await api<{ case_id: string }>("/office/cases", { method: "POST", ...(officeId ? { headers: { "X-Office-Id": officeId } } : {}), body: JSON.stringify({ client_id: id, title: `${titulo} — ${clientes.find((c) => c.client_id === id)?.name || (id === clienteNovo ? clienteNovoNome : "") || "cliente"}`.slice(0, 120) }) });
    onCasoCriado?.();
    return r.case_id;
  };
  const comCaso = async (titulo: string, ir: (caso: string) => void, id = cli) => {
    if (!id || abrindo) return;
    setAbrindo(true); setErro("");
    try { ir(await casoDoCliente(titulo, id)); } catch { setErro("Não foi possível abrir o caso deste cliente agora."); } finally { setAbrindo(false); }
  };
  const servicos = useMemo(() => listarServicosParaPerfil(perfil, busca), [perfil, busca]);
  const atalhos = useMemo(() => atalhosDoPerfil((["escritorio", "contabil", "empresa"].includes(kind) ? kind : "escritorio") as PerfilEspaco, busca), [kind, busca]);
  const [tipo, setTipo] = useState<string>(tipoInicial && TIPOS.some((t) => t.id === tipoInicial) ? tipoInicial : "prev");
  const [pendente, setPendenteSt] = useState<Item | null>(clienteNovo ? null : pendenteServico.item);  // serviço tocado antes de escolher o cliente
  const setPendente = (x: Item | null) => { guardarPendente(x); setPendenteSt(x); };
  const t = busca.trim().toLowerCase();
  const familias = [
    ...GRUPOS_FINALIDADE.map((g) => ({ id: g.id as string, titulo: g.titulo, tipo: TIPO_FAMILIA[g.id] || "prev", itens: servicos.filter((x) => x.grupo === g.id && !ADM_SLUGS.has(x.slug)).map((x) => ({ slug: x.slug, nome: x.nome, resumo: x.resumoDemanda, at: null, tipo: TIPO_FAMILIA[g.id] || "prev" } as Item)) })),
    { id: "rotina-adm", titulo: "Rotina do escritório", tipo: "adm", itens: servicos.filter((x) => ADM_SLUGS.has(x.slug)).map((x) => ({ slug: x.slug, nome: x.nome, resumo: x.resumoDemanda, at: null, tipo: "adm" } as Item)) },
    ...FAMILIAS_EXTRAS.map((f) => ({ id: f.id as string, titulo: f.titulo, tipo: TIPO_FAMILIA[f.id] || "prev", itens: atalhos.filter((a) => a.familia === f.id).map((a) => ({ slug: a.slug, nome: a.nome, resumo: a.resumo, at: a, tipo: TIPO_FAMILIA[f.id] || "prev" } as Item)) })),
    { id: "proprios-prev", titulo: "Peças, recursos, pareceres e análises", tipo: "prev", itens: PROPRIOS.filter((x) => x.tipo === "prev" && (!t || x.nome.toLowerCase().includes(t))) },
    { id: "proprios-cont", titulo: "Peças fiscais", tipo: "cont", itens: PROPRIOS.filter((x) => x.tipo === "cont" && (!t || x.nome.toLowerCase().includes(t))) },
    { id: "proprios-adm", titulo: "Documentos e rotina do escritório", tipo: "adm", itens: PROPRIOS.filter((x) => x.tipo === "adm" && (!t || x.nome.toLowerCase().includes(t))) },
  ].filter((f) => f.itens.length);
  const abrirAtalho = (a: Atalho, id = cli) => comCaso(a.nome, (caso) => {
    if (a.rota) router.push({ pathname: a.rota, params: { caso } } as any);
    else router.push({ pathname: "/espaco-servico/[slug]", params: { slug: a.slug, caso } } as any);
  }, id);
  const abrir = (servico: string, nome: string, id = cli) => comCaso(nome, (caso) => router.push({ pathname: "/trilha", params: { caso, perfil, servico } } as any), id);
  const executar = (sv: Item, id = cli) => {
    if (sv.rota && !sv.at) return comCaso(sv.nome, (caso) => router.push({ pathname: sv.rota, params: { office: officeId || "", caso } } as any), id);
    return sv.at ? abrirAtalho(sv.at, id) : abrir(sv.slug, sv.nome, id);
  };
  const tocar = (sv: Item) => { if (!cli) { setPendente(sv); return; } executar(sv); };  // sem cliente: guarda o serviço e pede o cliente
  // eslint-disable-next-line react-hooks/set-state-in-effect, react-hooks/exhaustive-deps
  useEffect(() => { const sv = clienteNovo ? tirarPendente() : null; if (sv) executar(sv, clienteNovo!); }, [clienteNovo]);
  const escolherCli = (id: string) => { setCli(id); if (pendente) { const sv = pendente; setPendente(null); executar(sv, id); } };  // serviço já tocado: abre direto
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
                <Pressable key={c.client_id} onPress={() => escolherCli(c.client_id)} testID={`office-cliente-${c.client_id}`} accessibilityRole="button"
                  style={{ minHeight: 44, justifyContent: "center", paddingHorizontal: spacing.md, borderRadius: 10, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface, maxWidth: "100%" }}>
                  <Text style={[cs.p, { color: colors.onSurface, fontWeight: "700" }]} numberOfLines={1}>{c.name}</Text>
                </Pressable>
              ))}
              {!achados.length ? <Text style={cs.p}>Nenhum cliente encontrado. Cadastre um novo.</Text> : null}
            </View>
          )}
        </View>
      )}
      {pendente && !cli ? <Text style={[cs.p, { color: colors.brandPrimary, fontWeight: "800" }]} testID="office-servico-pendente">Escolha ou cadastre o cliente acima para abrir “{pendente.nome}”.</Text> : null}
      <Text style={[cs.nome, { marginTop: spacing.sm }]}>2. Serviço que o cliente precisa</Text>
      <Text style={cs.p}>{cliente ? "Toque no serviço: abre a próxima etapa no caso do cliente (sem caso aberto, um novo é criado)." : "Toque no serviço e depois escolha o cliente."}</Text>
      {abrindo ? <Text style={cs.p}>Abrindo o caso…</Text> : null}
      {erro ? <Text style={[cs.p, { color: colors.error, fontWeight: "700" }]}>{erro}</Text> : null}
      <View style={{ flexDirection: "row", gap: spacing.xs, flexWrap: "wrap" }} accessibilityRole="tablist" testID="office-tipos">
        {TIPOS.map((x) => { const on = tipo === x.id; return (
          <Pressable key={x.id} onPress={() => setTipo(x.id)} testID={`office-tipo-${x.id}`} accessibilityRole="tab" accessibilityState={{ selected: on }} aria-selected={on}
            style={{ flexDirection: "row", alignItems: "center", gap: 6, minHeight: 48, paddingHorizontal: spacing.md, borderRadius: 24, borderWidth: 1.5, borderColor: colors.brandPrimary, backgroundColor: on ? colors.brandPrimary : colors.surface }}>
            <MaterialCommunityIcons name={x.icone as any} size={20} color={on ? colors.onBrandPrimary : colors.brandPrimary} />
            <Text style={{ fontWeight: "800", color: on ? colors.onBrandPrimary : colors.brandPrimary }}>{x.titulo}</Text>
          </Pressable>); })}
      </View>
      <TextInput value={busca} onChangeText={setBusca} placeholder="Buscar serviço" placeholderTextColor={colors.muted} testID="office-servicos-busca"
        style={{ minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: 10, paddingHorizontal: spacing.md, color: colors.onSurface, backgroundColor: colors.surface }} />
      {familias.filter((f) => t || f.tipo === tipo).length === 0 ? <Text style={cs.p} testID="office-servicos-vazio">Nenhum serviço encontrado{t ? ` para “${busca}”` : ""}.</Text> : null}
      <View style={{ gap: spacing.md }} testID="office-servicos-lista">
        {familias.filter((f) => t || f.tipo === tipo).map((f) => (
          <View key={f.id} style={{ gap: spacing.xs }} testID={`office-familia-${f.id}`}>
            <Text style={{ fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface }}>{f.titulo} · {f.itens.length}</Text>
            <ScrollView horizontal showsHorizontalScrollIndicator contentContainerStyle={{ gap: spacing.sm, paddingBottom: spacing.xs }} testID={`office-carrossel-${f.id}`}>
              {f.itens.map((sv) => (
                <Pressable key={sv.slug} onPress={() => tocar(sv)} disabled={abrindo} testID={`office-servico-${sv.slug}`} accessibilityRole="button" accessibilityLabel={sv.nome}
                  style={({ pressed }) => [{ width: 260, minHeight: 150, padding: spacing.md, borderRadius: 12, borderWidth: 1.5, borderColor: pendente?.slug === sv.slug ? colors.brandPrimary : colors.border, backgroundColor: colors.surfaceSecondary, gap: 4 }, pressed && { opacity: 0.8 }]}>
                  <Text style={{ color: colors.onSurface, fontWeight: "800" }} numberOfLines={2}>{sv.nome}</Text>
                  <Text style={cs.p} numberOfLines={5}>{sv.resumo}</Text>
                  <Text style={{ marginTop: "auto", color: colors.brandPrimary, fontWeight: "800" }}>Abrir ›</Text>
                </Pressable>
              ))}
            </ScrollView>
          </View>
        ))}
      </View>
    </View>
  );
}
