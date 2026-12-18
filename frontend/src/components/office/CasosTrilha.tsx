import { useEffect, useState } from "react";
import { Pressable, Text, TextInput, View } from "react-native";
import { useRouter } from "expo-router";
import { colors, fontSize, spacing } from "@/src/theme";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { type Atalho } from "@/src/catalogoUnificado";
import { CatalogoServicos, perfilDoKind, type ItemServico } from "./CatalogoServicos";
import { concluirEtapa } from "@/src/utils/guia";
import { cs } from "./crm/estilo";
import { api } from "@/src/utils/api";

/** Aba Serviços do espaço, sempre pelo cliente: 1) consultar ou cadastrar o cliente, 2) escolher o serviço, 3) trilha (no caso aberto do cliente ou num caso novo). */
// serviço tocado antes de escolher o cliente (aqui ou na página inicial): sobrevive à ida ao cadastro de cliente novo
const pendenteServico: { item: any } = { item: null };
export const guardarPendente = (x: any) => { pendenteServico.item = x; };
const tirarPendente = () => { const x = pendenteServico.item; pendenteServico.item = null; return x; };
type Item = ItemServico;

export function CasosTrilha({ kind, casos: todos, clientes, officeId, tipoInicial, clienteNovo, clienteNovoNome, onNovoCliente, onCasoCriado, onFaltaCliente, onAbrirAba, apoio, soFamilias, onCliente, casoAtivo }: { soFamilias?: string[]; onCliente?: (id: string) => void; casoAtivo?: string | null; apoio?: boolean; onAbrirAba?: (aba: string, fiscal?: string) => void; onFaltaCliente?: () => void; kind: string; casos: any[]; clientes: any[]; officeId?: string | null; tipoInicial?: string; clienteNovo?: string | null; clienteNovoNome?: string; onNovoCliente: () => void; onCasoCriado?: () => void }) {
  const router = useRouter();
  const perfil = perfilDoKind(kind);
  const casos = todos.filter((c) => !["encerrado", "arquivado"].includes(c.status));
  const [cli, setCli] = useState<string>(clienteNovo || "");
  const [buscaCli, setBuscaCli] = useState("");
  const [abrindo, setAbrindo] = useState(false);
  const [erro, setErro] = useState("");
  const [busca, setBusca] = useState("");
  const cliente = clientes.find((c) => c.client_id === cli);
  const achados = clientes.filter((c) => { const t = buscaCli.trim().toLowerCase(); return !t || `${c.name} ${c.cpf || ""} ${c.contact || ""}`.toLowerCase().includes(t); }).slice(0, 30);
  const casoDoCliente = async (titulo: string, id = cli): Promise<string> => {  // usa o caso aberto mais recente do cliente; sem caso, abre um
    const ab = (casoAtivo && casos.find((c) => c.case_id === casoAtivo && c.client_id === id)) || casos.find((c) => c.client_id === id);  // o caso escolhido na faixa vale para todos os serviços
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
  const [pendente, setPendenteSt] = useState<Item | null>(clienteNovo ? null : pendenteServico.item);  // serviço tocado antes de escolher o cliente
  const setPendente = (x: Item | null) => { guardarPendente(x); setPendenteSt(x); };
  const abrirAtalho = (a: Atalho, id = cli) => comCaso(a.nome, (caso) => {
    if (a.rota) router.push({ pathname: a.rota, params: { caso } } as any);
    else router.push({ pathname: "/espaco-servico/[slug]", params: { slug: a.slug, caso } } as any);
  }, id);
  const abrir = (servico: string, nome: string, id = cli) => comCaso(nome, (caso) => router.push({ pathname: "/trilha", params: { caso, perfil, servico } } as any), id);
  const executar = (sv: Item, id = cli) => {
    concluirEtapa(2);  // guia: escolheu o serviço, a próxima é a trilha
    if (sv.rota && !sv.at) return comCaso(sv.nome, (caso) => router.push({ pathname: sv.rota, params: { office: officeId || "", caso } } as any), id);
    return sv.at ? abrirAtalho(sv.at, id) : abrir(sv.slug, sv.nome, id);
  };
  const [alerta, setAlerta] = useState(false);
  const tocar = (sv: Item) => { if (sv.aba) { onAbrirAba?.(sv.aba, sv.fiscal); return; } if (!cli) { setPendente(sv); setAlerta(true); onFaltaCliente?.(); return; } executar(sv); };  // sem cliente: guarda o serviço e pede o cliente
  // eslint-disable-next-line react-hooks/set-state-in-effect, react-hooks/exhaustive-deps
  useEffect(() => { const sv = clienteNovo ? tirarPendente() : null; if (sv) executar(sv, clienteNovo!); }, [clienteNovo]);
  const escolherCli = (id: string) => { setCli(id); onCliente?.(id); if (pendente) { const sv = pendente; setPendente(null); executar(sv, id); } };  // serviço já tocado: abre direto
  return (
    <View style={[cs.card, { gap: spacing.sm }]} testID="office-casos-trilha">
      <View style={[{ gap: spacing.sm, borderRadius: 10 }, alerta && !cli && { borderWidth: 2, borderColor: colors.error, padding: spacing.sm, backgroundColor: colors.warningContainer }]} testID="office-passo-cliente">
      <Text style={cs.nome}>1. Cliente</Text>
      {alerta && !cli ? <Text style={{ color: colors.error, fontWeight: "800" }} testID="office-falta-cliente" accessibilityRole="alert">⚠ Falta escolher o cliente aqui. Toque num cliente da lista ou cadastre um novo para abrir o serviço.</Text> : null}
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
      </View>
      {pendente && !cli ? (
        <View style={{ flexDirection: "row", flexWrap: "wrap", alignItems: "center", gap: spacing.sm }}>
          <Text style={[cs.p, { flex: 1, minWidth: 200, color: colors.brandPrimary, fontWeight: "800" }]} testID="office-servico-pendente">Escolha ou cadastre o cliente acima para abrir “{pendente.nome}”.</Text>
          <Pressable onPress={() => { setPendente(null); setAlerta(false); }} testID="office-servico-pendente-cancelar" accessibilityRole="button" accessibilityLabel="Cancelar serviço escolhido"
            style={{ minHeight: 44, paddingHorizontal: spacing.md, justifyContent: "center", borderRadius: 10, borderWidth: 1, borderColor: colors.border }}>
            <Text style={{ color: colors.onSurface, fontWeight: "800" }}>Cancelar</Text>
          </Pressable>
        </View>
      ) : null}
      <Text style={[cs.nome, { marginTop: spacing.sm }]}>2. Serviço que o cliente precisa</Text>
      <Text style={cs.p}>{cliente ? "Toque no serviço: abre a próxima etapa no caso do cliente (sem caso aberto, um novo é criado)." : "Toque no serviço e depois escolha o cliente."}</Text>
      {abrindo ? <Text style={cs.p}>Abrindo o caso…</Text> : null}
      {erro ? <Text style={[cs.p, { color: colors.error, fontWeight: "700" }]}>{erro}</Text> : null}
      <CatalogoServicos soFamilias={soFamilias} semIntegracoes={apoio} kind={kind} tipoInicial={tipoInicial} onTocar={tocar} destaque={pendente?.slug} desativado={abrindo} />
    </View>
  );
}
