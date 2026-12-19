import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Text, TextInput, View } from "react-native";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { Folha, Opcoes } from "./Folha";
import { AbasTopo } from "@/src/components/ui/Abas";
import { cs, money, seloPrazo, TERMOS_PADRAO } from "./estilo";
import { CrmObrigacoes } from "./CrmObrigacoes";
import { CrmRelatorios } from "./CrmRelatorios";
import { PrazosCliente } from "./PrazosCliente";
import { PortalLink } from "./PortalLink";
import { PedidoDocs } from "./PedidoDocs";
import { CobrarCliente } from "./CobrarCliente";

const TIPOS: [string, string][] = [["ligacao", "Ligação"], ["whatsapp", "WhatsApp"], ["email", "E-mail"], ["reuniao", "Reunião"], ["nota", "Anotação"]];
const ABAS: [string, string][] = [["historico", "Histórico"], ["servicos", "Serviços"], ["tarefas", "Tarefas"]];

/** Ficha do cliente no CRM: histórico de contatos, serviços do app feitos para ele, tarefas e responsável. */
export function CrmClienteDetalhe({ cid, onFechar, onMudou }: { cid: string | null; onFechar: () => void; onMudou: () => void }) {
  const [d, setD] = useState<any>(null);
  const [aba, setAba] = useState("historico");
  const [tipo, setTipo] = useState("nota");
  const [texto, setTexto] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => { if (cid) api<any>(`/office/crm/clientes/${cid}`).then(setD).catch((e) => setErr(msgErro(e))); }, [cid]);
  useEffect(() => { setD(null); setAba("historico"); setErr(null); load(); }, [load]);

  const registrar = async () => {
    setBusy(true); setErr(null);
    try { await api(`/office/crm/clientes/${cid}/contatos`, { method: "POST", body: JSON.stringify({ tipo, texto }) }); setTexto(""); load(); onMudou(); }
    catch (e) { setErr(msgErro(e)); } finally { setBusy(false); }
  };
  const trocarResp = async (uid: string) => {
    try { await api(`/office/crm/clientes/${cid}`, { method: "PATCH", body: JSON.stringify({ responsavel: uid }) }); load(); onMudou(); } catch (e) { setErr(msgErro(e)); }
  };
  const salvar = async (campo: string, v: any) => {
    try { await api(`/office/crm/clientes/${cid}`, { method: "PATCH", body: JSON.stringify({ [campo]: v }) }); load(); onMudou(); } catch (e) { setErr(msgErro(e)); }
  };
  const c = d?.cliente;
  const T = d?.termos || TERMOS_PADRAO;
  const contabil = d?.tipo === "contabil";
  const abas: [string, string][] = [...ABAS, ...(contabil ? [["obrigacoes", "Obrigações"], ["relatorio", "Relatório"]] as [string, string][] : [])];

  return (
    <Folha visivel={!!cid} titulo={c?.name || T.pessoa} sub={c ? [c.area, c.processo].filter(Boolean).join(" · ") || "Ficha" : undefined} onFechar={onFechar} testID="crm-detalhe">
      {!d ? <ActivityIndicator color={colors.brandPrimary} /> : <>
        <View style={cs.card}>
          {c.honorarios ? <Text style={cs.t}>{T.valor}: <Text style={cs.b}>{money(c.honorarios)}</Text></Text> : null}
          {c.cpf ? <Text style={cs.p}>CPF {c.cpf}</Text> : null}
          {c.whatsapp || c.email || c.contact ? <Text style={cs.p}>{[c.whatsapp, c.email || (!c.whatsapp ? c.contact : "")].filter(Boolean).join(" · ")}</Text> : null}
          <Text style={cs.p}>{c.funil_nome} · etapa {c.etapa_nome || c.etapa}{c.contratado_em ? ` · ${T.contratado.toLowerCase()} em ${new Date(c.contratado_em).toLocaleDateString("pt-BR")}` : ""}</Text>
          <Text style={cs.p}>Responsável: {c.responsavel_nome || "—"}</Text>
          {d.ve_tudo && d.equipe.length > 1 ? <Opcoes itens={d.equipe.map((e: any) => [e.user_id, e.nome])} valor={c.responsavel} onMudar={trocarResp} prefixo="crm-detalhe-resp" /> : null}
        </View>
        {contabil ? (
          <View style={cs.card} testID="crm-detalhe-perfil">
            <Text style={cs.label}>Regime tributário</Text>
            <Opcoes itens={d.regimes.map((r: string) => [r, r])} valor={c.area} onMudar={(v) => salvar("area", v)} prefixo="crm-detalhe-regime" />
            <Text style={cs.label}>Porte</Text>
            <Opcoes itens={d.portes.map((p: string) => [p, p])} valor={c.porte} onMudar={(v) => salvar("porte", v)} prefixo="crm-detalhe-porte" />
            <Text style={cs.label}>Tem funcionários (folha, eSocial e FGTS)?</Text>
            <Opcoes itens={[["sim", "Sim"], ["nao", "Não"]]} valor={c.tem_funcionarios ? "sim" : "nao"} onMudar={(v) => salvar("tem_funcionarios", v === "sim")} prefixo="crm-detalhe-func" />
            <Text style={cs.p}>Define as obrigações do mês e os vencimentos deste cliente.</Text>
            {["Lucro Presumido", "Lucro Real"].includes(c.area) ? <PrazosCliente key={c.client_id} c={c} salvar={salvar} /> : null}
          </View>
        ) : null}
        <PortalLink clientId={c.client_id} />
        <PedidoDocs clientId={c.client_id} />
        <CobrarCliente key={c.client_id} clientId={c.client_id} />
        <AbasTopo abas={abas.map(([k, l]) => ({ valor: k, titulo: `${l}${k === "servicos" ? ` (${d.servicos.length})` : k === "tarefas" ? ` (${d.tarefas.length})` : ""}`, testID: `crm-detalhe-aba-${k}` }))} valor={aba} onEscolher={setAba} />
        {aba === "obrigacoes" ? <CrmObrigacoes key={`${c.area}-${c.tem_funcionarios}`} clientId={c.client_id} /> : null}
        {aba === "relatorio" ? <CrmRelatorios clientId={c.client_id} /> : null}
        {aba === "historico" ? <>
          <View style={cs.card}>
            <Text style={cs.label}>Registrar contato</Text>
            <Opcoes itens={TIPOS} valor={tipo} onMudar={setTipo} prefixo="crm-contato-tipo" />
            <TextInput testID="crm-contato-texto" style={[cs.input, { minHeight: 80, textAlignVertical: "top", paddingTop: 12 }]} multiline maxLength={3000} value={texto} onChangeText={setTexto}
              placeholder="O que foi conversado ou combinado" placeholderTextColor={colors.muted} />
            <PrimaryButton testID="crm-contato-salvar" title="Salvar no histórico" loading={busy} disabled={!texto.trim()} onPress={registrar} />
          </View>
          {d.contatos.map((x: any) => (
            <View key={x.contato_id} style={cs.card}>
              <Text style={cs.label}>{x.tipo_nome}{x.por_nome ? ` · ${x.por_nome}` : ""}</Text>
              <Text style={cs.t}>{x.texto}</Text>
              <Text style={cs.p}>{new Date(x.em).toLocaleString("pt-BR")}</Text>
            </View>
          ))}
        </> : null}
        {aba === "servicos" ? (d.servicos.length ? d.servicos.map((s: any, i: number) => (
          <View key={i} style={cs.card}>
            <Text style={cs.label}>{s.tipo}</Text>
            <Text style={cs.t}>{s.titulo}</Text>
            {s.em ? <Text style={cs.p}>{new Date(s.em).toLocaleDateString("pt-BR")}</Text> : null}
          </View>
        )) : <Text style={cs.p}>Nenhum serviço do app feito ainda. Casos, peças, documentos e leitura do CNIS aparecem aqui.</Text>) : null}
        {aba === "tarefas" ? (d.tarefas.length ? d.tarefas.map((t: any) => {
          const s = seloPrazo(t.prazo, t.feito);
          return (
            <View key={t.tarefa_id} style={cs.card}>
              <Text style={[cs.t, t.feito && { textDecorationLine: "line-through", color: colors.muted }]}>{t.titulo}</Text>
              <View style={[cs.badge, { backgroundColor: s.bg }]}><Text style={[cs.badgeT, { color: s.fg }]}>{s.t}</Text></View>
              {t.responsavel_nome ? <Text style={cs.p}>{t.responsavel_nome}</Text> : null}
            </View>
          );
        }) : <Text style={cs.p}>Nenhuma tarefa ainda. Crie em CRM &gt; Tarefas e prazos.</Text>) : null}
        {err ? <Text style={cs.err}>{err}</Text> : null}
      </>}
    </Folha>
  );
}
