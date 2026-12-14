import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Platform, Text, View } from "react-native";
import { colors, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { Opcoes } from "./Folha";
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

type Fab = (a: { label: string; onPress: () => void } | null) => void;

/** CRM do espaço: funil, tarefas e (na versão web) a caixa do WhatsApp. Incluído nos planos Intermediário e Pró. */
export function CrmEscritorio({ wide, onFab }: { wide: boolean; onFab?: Fab }) {
  const [aba, setAba] = useState("funil");
  const [t, setT] = useState(TERMOS_PADRAO);  // nomes do modelo do perfil (escritório, contábil ou empresa)
  const [estado, setEstado] = useState<any>(null);
  const [err, setErr] = useState<string | null>(null);
  const [rk, setRk] = useState(0);
  const load = useCallback(() => api<any>("/office/crm/estado").then((r) => { setEstado(r); setErr(null); }).catch((e) => setErr(msgErro(e))), []);
  useEffect(() => { load(); }, [load]);
  useEffect(() => { if (!estado?.ativo || !["funil", "tarefas"].includes(aba)) onFab?.(null); }, [estado, aba, onFab]);
  const contabil = estado?.tipo === "contabil";
  const CONT: Record<string, [string, string]> = { obrigacoes: ["Obrigações do mês", "Por cliente, pelo regime e porte"], agenda: ["Vencimentos", "O que vence e o que já venceu"],
    rotinas: ["Rotinas mensais", "Tarefas que se repetem todo mês"], relatorios: ["Relatórios", "Atos realizados e pendências de cada cliente"] };

  const abas: [string, string][] = [["funil", t.pessoas], ...(contabil ? [["obrigacoes", "Obrigações do mês"], ["agenda", "Vencimentos"]] as [string, string][] : []), ["tarefas", "Tarefas e prazos"],
    ...(contabil ? [["rotinas", "Rotinas"], ["relatorios", "Relatórios"]] as [string, string][] : []), ...(Platform.OS === "web" ? [["whatsapp", "WhatsApp"] as [string, string]] : []), ...(Platform.OS === "web" && estado?.pode ? [["disparo", "Disparo em massa"] as [string, string]] : []), ...(estado?.pode ? [["painel", "Painel"] as [string, string]] : [])];
  const titulo = CONT[aba]?.[0] || (aba === "funil" ? t.titulo_funil : aba === "tarefas" ? t.titulo_tarefas : aba === "painel" ? "Painel do funil" : aba === "disparo" ? "Disparo em massa" : "Conversas do WhatsApp");
  const sub = CONT[aba]?.[1] || (aba === "funil" ? t.sub_funil : aba === "tarefas" ? t.sub_tarefas : aba === "painel" ? "Entradas, contratações e valores por mês" : aba === "disparo" ? "Uma mensagem pelo WhatsApp para as etapas escolhidas" : "Responda e cadastre a partir da conversa");
  return (
    <View style={{ gap: spacing.md }} testID="crm-escritorio">
      <View style={cs.head}>
        <Text style={cs.headT}>{titulo}</Text>
        <Text style={cs.headS}>{sub}</Text>
      </View>
      {!estado ? (err ? <Text style={cs.err}>{err}</Text> : <ActivityIndicator color={colors.brandPrimary} />) : !estado.ativo ? (
        <CrmAtivacao estado={estado} onMudou={load} />
      ) : <>
        {aba !== "whatsapp" ? <CrmAtivacao estado={estado} onMudou={load} /> : null}
        {aba === "funil" && estado?.pode ? <CrmPersonalizar onMudou={() => setRk((k) => k + 1)} /> : null}
        <Opcoes itens={abas} valor={aba} onMudar={setAba} prefixo="crm-aba" />
        {aba === "funil" ? <CrmFunil key={rk} wide={wide} onFab={onFab} onTermos={setT} />
          : aba === "tarefas" ? <CrmTarefas wide={wide} onFab={onFab} onTermos={setT} />
          : aba === "obrigacoes" ? <CrmObrigacoes /> : aba === "agenda" ? <CrmAgenda /> : aba === "rotinas" ? <CrmRotinas /> : aba === "relatorios" ? <CrmRelatorios />
          : aba === "painel" ? <CrmPainel wide={wide} /> : aba === "disparo" ? <CrmDisparo /> : <CrmWhatsApp wide={wide} />}
      </>}
    </View>
  );
}
