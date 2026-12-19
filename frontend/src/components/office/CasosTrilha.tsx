import { useEffect, useState } from "react";
import { Pressable, Text, View } from "react-native";
import { useRouter } from "expo-router";
import { colors, spacing } from "@/src/theme";
import { type Atalho } from "@/src/catalogoUnificado";
import { CatalogoServicos, perfilDoKind, type ItemServico } from "./CatalogoServicos";
import { concluirEtapa } from "@/src/utils/guia";
import { cs } from "./crm/estilo";
import { api } from "@/src/utils/api";

/** Aba Serviços do espaço: o cliente e o caso vêm da faixa superior (escolha só lá; cadastro na aba Clientes); aqui só o serviço e a trilha. */
// serviço tocado antes de escolher o cliente (aqui ou na página inicial): sobrevive à ida ao cadastro de cliente novo
const pendenteServico: { item: any } = { item: null };
export const guardarPendente = (x: any) => { pendenteServico.item = x; };
const tirarPendente = () => { const x = pendenteServico.item; pendenteServico.item = null; return x; };
type Item = ItemServico;

export function CasosTrilha({ kind, casos: todos, clientes, officeId, tipoInicial, clienteNovo, clienteNovoNome, onNovoCliente, onCasoCriado, onFaltaCliente, onAbrirAba, apoio, soFamilias, onCliente, casoAtivo }: { soFamilias?: string[]; onCliente?: (id: string) => void; casoAtivo?: string | null; apoio?: boolean; onAbrirAba?: (aba: string, fiscal?: string) => void; onFaltaCliente?: () => void; kind: string; casos: any[]; clientes: any[]; officeId?: string | null; tipoInicial?: string; clienteNovo?: string | null; clienteNovoNome?: string; onNovoCliente: () => void; onCasoCriado?: () => void }) {
  const router = useRouter();
  const perfil = perfilDoKind(kind);
  const casos = todos.filter((c) => !["encerrado", "arquivado"].includes(c.status));
  const cli = clienteNovo || "";
  const [abrindo, setAbrindo] = useState(false);
  const [erro, setErro] = useState("");
  const cliente = clientes.find((c) => c.client_id === cli);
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
    if (sv.especie) return comCaso(sv.nome, (caso) => router.push({ pathname: sv.rota, params: { office: officeId || "", caso, especie: sv.especie, servico: sv.nome } } as any), id);
    if (sv.rota && !sv.at) return comCaso(sv.nome, (caso) => router.push({ pathname: sv.rota, params: { office: officeId || "", caso } } as any), id);
    return sv.at ? abrirAtalho(sv.at, id) : abrir(sv.slug, sv.nome, id);
  };
  const tocar = (sv: Item) => { if (sv.aba) { onAbrirAba?.(sv.aba, sv.fiscal); return; } if (!cli) { setPendente(sv); onFaltaCliente?.(); return; } executar(sv); };  // sem cliente: guarda o serviço e pede o cliente
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => { const sv = clienteNovo ? tirarPendente() : null; if (sv) executar(sv, clienteNovo!); }, [clienteNovo]);
  return (
    <View style={[cs.card, { gap: spacing.sm }]} testID="office-casos-trilha">
      {pendente && !cli ? (
        <View style={{ flexDirection: "row", flexWrap: "wrap", alignItems: "center", gap: spacing.sm, padding: spacing.sm, borderRadius: 10, borderWidth: 2, borderColor: colors.error, backgroundColor: colors.warningContainer }}>
          <Text style={[cs.p, { flex: 1, minWidth: 200, color: colors.error, fontWeight: "800" }]} testID="office-servico-pendente" accessibilityRole="alert">Escolha o cliente na faixa acima (ou cadastre um na aba Clientes) para abrir “{pendente.nome}”.</Text>
          <Pressable onPress={() => { setPendente(null); }} testID="office-servico-pendente-cancelar" accessibilityRole="button" accessibilityLabel="Cancelar serviço escolhido"
            style={{ minHeight: 44, paddingHorizontal: spacing.md, justifyContent: "center", borderRadius: 10, borderWidth: 1, borderColor: colors.border }}>
            <Text style={{ color: colors.onSurface, fontWeight: "800" }}>Cancelar</Text>
          </Pressable>
        </View>
      ) : null}
      <Text style={cs.nome}>Serviço que o cliente precisa</Text>
      <Text style={cs.p}>{cliente ? `Para ${cliente.name}: toque no serviço e ele abre no caso escolhido na faixa (sem caso aberto, um novo é criado).` : "Escolha o cliente na faixa acima e toque no serviço."}</Text>
      {abrindo ? <Text style={cs.p}>Abrindo o caso…</Text> : null}
      {erro ? <Text style={[cs.p, { color: colors.error, fontWeight: "700" }]}>{erro}</Text> : null}
      <CatalogoServicos soFamilias={soFamilias} semIntegracoes={apoio} kind={kind} tipoInicial={tipoInicial} onTocar={tocar} destaque={pendente?.slug} desativado={abrindo} />
    </View>
  );
}
