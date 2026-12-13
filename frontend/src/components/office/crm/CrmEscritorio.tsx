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
import { cs, TERMOS_PADRAO } from "./estilo";

type Fab = (a: { label: string; onPress: () => void } | null) => void;

/** CRM do espaço: funil, tarefas e (na versão web) a caixa do WhatsApp. Incluído nos planos Intermediário e Pró. */
export function CrmEscritorio({ wide, onFab }: { wide: boolean; onFab?: Fab }) {
  const [aba, setAba] = useState("funil");
  const [t, setT] = useState(TERMOS_PADRAO);  // nomes do modelo do perfil (escritório, contábil ou empresa)
  const [estado, setEstado] = useState<any>(null);
  const [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => api<any>("/office/crm/estado").then((r) => { setEstado(r); setErr(null); }).catch((e) => setErr(msgErro(e))), []);
  useEffect(() => { load(); }, [load]);
  useEffect(() => { if (!estado?.ativo || aba === "whatsapp" || aba === "painel" || aba === "disparo") onFab?.(null); }, [estado, aba, onFab]);

  const abas: [string, string][] = [["funil", t.pessoas], ["tarefas", "Tarefas e prazos"], ...(Platform.OS === "web" ? [["whatsapp", "WhatsApp"] as [string, string]] : []), ...(Platform.OS === "web" && estado?.pode ? [["disparo", "Disparo em massa"] as [string, string]] : []), ...(estado?.pode ? [["painel", "Painel"] as [string, string]] : [])];
  const titulo = aba === "funil" ? t.titulo_funil : aba === "tarefas" ? t.titulo_tarefas : aba === "painel" ? "Painel do funil" : aba === "disparo" ? "Disparo em massa" : "Conversas do WhatsApp";
  const sub = aba === "funil" ? t.sub_funil : aba === "tarefas" ? t.sub_tarefas : aba === "painel" ? "Entradas, contratações e valores por mês" : aba === "disparo" ? "Uma mensagem pelo WhatsApp para as etapas escolhidas" : "Responda e cadastre a partir da conversa";
  return (
    <View style={{ gap: spacing.sm }} testID="crm-escritorio">
      <View style={cs.head}>
        <Text style={cs.headT}>{titulo}</Text>
        <Text style={cs.headS}>{sub}</Text>
      </View>
      {!estado ? (err ? <Text style={cs.err}>{err}</Text> : <ActivityIndicator color={colors.brandPrimary} />) : !estado.ativo ? (
        <CrmAtivacao estado={estado} onMudou={load} />
      ) : <>
        {aba !== "whatsapp" ? <CrmAtivacao estado={estado} onMudou={load} /> : null}
        <Opcoes itens={abas} valor={aba} onMudar={setAba} prefixo="crm-aba" />
        {aba === "funil" ? <CrmFunil wide={wide} onFab={onFab} onTermos={setT} />
          : aba === "tarefas" ? <CrmTarefas wide={wide} onFab={onFab} onTermos={setT} />
          : aba === "painel" ? <CrmPainel wide={wide} /> : aba === "disparo" ? <CrmDisparo /> : <CrmWhatsApp wide={wide} />}
      </>}
    </View>
  );
}
