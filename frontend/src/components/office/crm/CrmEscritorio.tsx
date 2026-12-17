import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Platform, Text, View } from "react-native";
import { colors, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { SeletorVista } from "@/src/components/ui/SeletorVista";
import { CrmFunil } from "./CrmFunil";
import { CrmTarefas } from "./CrmTarefas";
import { CrmAtivacao } from "./CrmAtivacao";
import { CrmWhatsApp } from "./CrmWhatsApp";
import { CrmPainel } from "./CrmPainel";
import { CrmDisparo } from "./CrmDisparo";
import { CrmObrigacoes } from "./CrmObrigacoes";
import { CrmAgenda } from "./CrmAgenda";
import { CrmRotinas } from "./CrmRotinas";
import { CrmRelatorios } from "./CrmRelatorios";
import { CrmPersonalizar } from "./CrmPersonalizar";
import { cs, TERMOS_PADRAO } from "./estilo";
import { BotaoAcao } from "@/src/components/BotaoAcao";

type FabA = { label: string; onPress: () => void } | null;

/** CRM do espaço: Funil, Acompanhamento e Canais num único seletor "Ver" (guia de telas: sem segunda fileira de abas). Painel e relatórios ficam no Início. */
export function CrmEscritorio({ wide }: { wide: boolean }) {
  const [aba, setAba] = useState("funil");
  const [sub, setSub] = useState("tarefas");
  const [canal, setCanal] = useState("whatsapp");
  const [fab, setFab] = useState<FabA>(null);  // ação principal da aba (Novo cliente / Nova tarefa), no topo, sem botão flutuante
  const [t, setT] = useState(TERMOS_PADRAO);  // nomes do modelo do perfil (escritório, contábil ou empresa)
  const [estado, setEstado] = useState<any>(null);
  const [err, setErr] = useState<string | null>(null);
  const [rk, setRk] = useState(0);
  const load = useCallback(() => api<any>("/office/crm/estado").then((r) => { setEstado(r); setErr(null); }).catch((e) => setErr(msgErro(e))), []);
  useEffect(() => { load(); }, [load]);
  const onFab = useCallback((a: FabA) => setFab(a), []);
  const contabil = estado?.tipo === "contabil";
  const web = Platform.OS === "web";
  const abas: [string, string][] = [["funil", "Funil"], ["acompanhamento", "Acompanhamento"], ["canais", "Canais"]];
  const subs: [string, string][] = [["tarefas", contabil ? "Tarefas" : "Tarefas e prazos"], ...(contabil ? [["obrigacoes", "Obrigações"], ["agenda", "Vencimentos"], ["rotinas", "Rotinas"]] as [string, string][] : [])];
  const canais: [string, string][] = [["whatsapp", "WhatsApp"], ...(estado?.pode ? [["disparo", "Disparo"] as [string, string]] : [])];
  const HEAD: Record<string, [string, string]> = {
    funil: [t.titulo_funil, t.sub_funil],
    acompanhamento: ["Acompanhamento", contabil ? "Tarefas, obrigações do mês, vencimentos e rotinas" : t.sub_tarefas],
    canais: ["Canais", "Conversas do WhatsApp e disparo para as etapas escolhidas"],
  };
  const mostraFab = fab && (aba === "funil" || (aba === "acompanhamento" && sub === "tarefas"));
  return (
    <View style={{ gap: spacing.md }} testID="crm-escritorio">
      <View style={cs.head}>
        <Text style={cs.headT}>{HEAD[aba][0]}</Text>
        <Text style={cs.headS}>{HEAD[aba][1]}</Text>
      </View>
      {!estado ? (err ? <Text style={cs.err}>{err}</Text> : <ActivityIndicator color={colors.brandPrimary} />) : !estado.ativo ? (
        <CrmAtivacao estado={estado} onMudou={load} />
      ) : <>
        {aba !== "canais" ? <CrmAtivacao estado={estado} onMudou={load} /> : null}
        <SeletorVista testID="crm-ver" valor={aba === "funil" ? "funil" : aba === "acompanhamento" ? `a-${sub}` : `c-${canal}`}
          onEscolher={(v) => { setFab(null); if (v === "funil") setAba("funil"); else if (v.startsWith("a-")) { setAba("acompanhamento"); setSub(v.slice(2)); } else { setAba("canais"); setCanal(v.slice(2)); } }}
          opcoes={[{ valor: "funil", titulo: abas[0][1], grupo: "Funil", sub: t.sub_funil, testID: "crm-aba-funil" },
            ...subs.map(([k, l]) => ({ valor: `a-${k}`, titulo: l, grupo: "Acompanhamento", testID: k === "tarefas" ? "crm-aba-acompanhamento" : `crm-sub-${k}` })),
            ...canais.map(([k, l]) => ({ valor: `c-${k}`, titulo: l, grupo: "Canais", testID: k === "whatsapp" ? "crm-aba-canais" : `crm-canal-${k}` }))]} />
        {mostraFab ? <BotaoAcao testID={fab!.label === "Nova tarefa" ? "crm-nova-tarefa" : "crm-novo-lead"} icon="plus-circle-outline" title={fab!.label} onPress={fab!.onPress} /> : null}
        {aba === "funil" && estado?.pode ? <CrmPersonalizar onMudou={() => setRk((k) => k + 1)} /> : null}
        {aba === "funil" ? <CrmFunil key={rk} wide={wide} onFab={onFab} onTermos={setT} />
          : aba === "acompanhamento" ? (sub === "tarefas" ? <CrmTarefas wide={wide} onFab={onFab} onTermos={setT} /> : sub === "obrigacoes" ? <CrmObrigacoes /> : sub === "agenda" ? <CrmAgenda /> : <CrmRotinas />)
          : !web ? <Text style={cs.p} testID="crm-canais-web">O WhatsApp e o disparo em massa funcionam na versão do navegador (computador). Abra o Aposentei! no navegador para usar.</Text>
          : canal === "disparo" ? <CrmDisparo /> : <CrmWhatsApp wide={wide} />}
      </>}
    </View>
  );
}

/** Início: painel do funil e relatórios do CRM (saíram do CRM para a área Início). */
export function CrmInicio({ wide }: { wide: boolean }) {
  const [estado, setEstado] = useState<any>(null);
  useEffect(() => { api<any>("/office/crm/estado").then(setEstado).catch(() => setEstado(null)); }, []);
  if (!estado?.ativo || !estado?.pode) return null;
  return (
    <View style={{ gap: spacing.md }} testID="crm-inicio">
      <Text style={{ marginTop: spacing.sm, paddingBottom: 4, borderBottomWidth: 2, borderBottomColor: colors.brandPrimary, fontSize: 14, fontWeight: "800", color: colors.brandPrimary, textTransform: "uppercase", letterSpacing: 0.5 }} accessibilityRole="header">Funil do CRM</Text>
      <View style={cs.head}><Text style={cs.headT}>Painel do funil</Text><Text style={cs.headS}>Entradas, contratações e valores por mês</Text></View>
      <CrmPainel wide={wide} />
      {estado.tipo === "contabil" ? <>
        <View style={cs.head}><Text style={cs.headT}>Relatórios</Text><Text style={cs.headS}>Atos realizados e pendências de cada cliente</Text></View>
        <CrmRelatorios />
      </> : null}
    </View>
  );
}
