import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Pressable, Switch, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, spacing } from "@/src/theme";
import { api, API_URL, WEB_BASE } from "@/src/utils/api";
import { compartilhar } from "@/src/utils/compartilhar";
import { msgErro } from "@/src/utils/erro";
import { FolhaModal, IconeAcao, OpcaoCartoes, OpcoesPilula, PassoTitulo, etapasEstilo as es } from "@/src/components/ui/Etapas";

type Link = { token: string; url: string; so_fiscal: boolean; mes: string | null; acessos: number; expira_em: string; origem: string };
type Dados = { links: Link[]; tem_email: boolean; resumo_mensal: boolean; erro?: boolean };
const dt = (iso: string) => new Date(iso).toLocaleDateString("pt-BR", { timeZone: "America/Sao_Paulo" });
const mesAtual = () => new Date().toLocaleDateString("en-CA", { timeZone: "America/Sao_Paulo" }).slice(0, 7);
const base = () => (WEB_BASE ? window.location.origin : API_URL);

/** Compartilhar a pasta por link (vence sozinho, pode ser desativado) e resumo mensal por e-mail ao cliente. */
export function PastaCompartilhar({ cid, nomeMes, visivel, onFechar }: { cid: string; nomeMes: (m: string) => string; visivel: boolean; onFechar: () => void }) {
  const [d, setD] = useState<Dados | null>(null);
  const [soFiscal, setSoFiscal] = useState(true);
  const [dias, setDias] = useState(30);
  const [passado, setPassado] = useState(true);
  const [busy, setBusy] = useState<string | null>(null);
  const [msg, setMsg] = useState<{ t: string; erro?: boolean; onde: string } | null>(null);
  const load = useCallback(() => { api<Dados>(`/office/clients/${cid}/pasta/links`).then(setD).catch(() => setD({ links: [], tem_email: false, resumo_mensal: false, erro: true })); }, [cid]);
  useEffect(() => { if (visivel) load(); }, [load, visivel]);

  const rodar = async (chave: string, f: () => Promise<string | void>) => {
    setBusy(chave); setMsg(null);
    const onde = ["resumo", "agora"].includes(chave) ? "resumo" : "link";
    try { const t = await f(); if (t) setMsg({ t, onde }); load(); }
    catch (e) { setMsg({ t: msgErro(e), erro: true, onde }); }
    finally { setBusy(null); }
  };
  const enviarLink = (l: Link) => compartilhar(`Arquivos da sua pasta${l.mes ? ` (${nomeMes(l.mes)})` : ""}, válidos até ${dt(l.expira_em)}: ${base()}${l.url}`, "Pasta do cliente");
  const criar = () => rodar("criar", async () => {
    const l = await api<Link>(`/office/clients/${cid}/pasta/links`, { method: "POST", body: JSON.stringify({ dias, so_fiscal: soFiscal }) });
    await enviarLink(l);
    return "Link criado. Envie ao cliente pelo WhatsApp ou e-mail.";
  });

  const aviso = (onde: string) => (msg && msg.onde === onde ? <Text style={[es.small, { color: msg.erro ? colors.error : colors.success, fontWeight: "700" }]} testID="pasta-compartilhar-msg" accessibilityLiveRegion="polite">{msg.t}</Text> : null);
  return (
    <FolhaModal visivel={visivel} titulo="Compartilhar" onFechar={() => { setMsg(null); onFechar(); }} testID="pasta-compartilhar">
      {!d ? <ActivityIndicator color={colors.brandPrimary} /> : (<>
        {d.erro ? <Text style={[es.small, { color: colors.error, fontWeight: "700" }]} testID="pasta-compartilhar-erro">Não foi possível carregar os links agora. Feche e abra de novo.</Text> : null}
        <Text style={es.intro}>Crie um link seguro para o seu cliente baixar os documentos. Você pode desativar quando quiser.</Text>
        <PassoTitulo n={1}>O que compartilhar</PassoTitulo>
        <OpcaoCartoes testID="pasta-link-escopo" marcado={(v) => v === soFiscal} onEscolher={setSoFiscal}
          opcoes={[{ valor: true, titulo: "Só notas, guias e recibos", sub: "Recomendado" }, { valor: false, titulo: "Pasta inteira", sub: "Todos os documentos do cliente" }]} />
        <PassoTitulo n={2}>Por quanto tempo</PassoTitulo>
        <OpcoesPilula testID="pasta-link-dias" valor={dias} onEscolher={setDias} opcoes={[7, 30, 90].map((n) => ({ valor: n, titulo: `${n} dias` }))} />
        <Pressable onPress={criar} disabled={!!busy} style={es.principal} testID="pasta-link-criar" accessibilityRole="button">
          {busy === "criar" ? <ActivityIndicator color={colors.onBrandPrimary} /> : null}
          <Text style={es.principalT}>Criar e enviar link</Text>
        </Pressable>
        {aviso("link")}

        <PassoTitulo>Links ativos</PassoTitulo>
        {!d.links.length && !d.erro ? <Text style={es.small} testID="pasta-links-vazio">Nenhum link ativo. Escolha acima e toque em “Criar e enviar link”.</Text> : null}
        {d.links.map((l) => (
          <View key={l.token} style={[es.bloco, { flexDirection: "row", alignItems: "center" }]} testID={`pasta-link-${l.token}`}>
            <View style={{ flex: 1, gap: 2 }}>
              <Text style={es.blocoT}>{l.mes ? nomeMes(l.mes) : l.so_fiscal ? "Notas, guias e recibos" : "Pasta inteira"}{l.origem.startsWith("resumo") ? " · resumo por e-mail" : ""}</Text>
              <Text style={es.small}>Vale até {dt(l.expira_em)} · aberto {l.acessos} vez(es)</Text>
            </View>
            <IconeAcao icone="share-variant" cor={colors.brandPrimary} fundo={colors.brandTertiary} rotulo="Enviar link de novo" onPress={() => enviarLink(l)} testID={`pasta-link-enviar-${l.token}`} />
            <IconeAcao icone="trash-can-outline" cor={colors.error} fundo={colors.surface} rotulo="Desativar link" testID={`pasta-link-desativar-${l.token}`}
              onPress={() => rodar(l.token, async () => { await api(`/office/clients/${cid}/pasta/links/${l.token}`, { method: "DELETE" }); return "Link desativado. Quem tiver o endereço não abre mais."; })}>
              {busy === l.token ? <ActivityIndicator color={colors.error} /> : undefined}
            </IconeAcao>
          </View>
        ))}

        <View style={es.bloco}>
          <View style={{ flexDirection: "row", alignItems: "center", gap: spacing.sm }}>
            <Text style={[es.blocoT, { flex: 1 }]}>Resumo mensal por e-mail</Text>
            <View style={{ minWidth: 52, minHeight: 44, justifyContent: "center" }}><Switch value={d.resumo_mensal} disabled={!d.tem_email || !!busy} testID="pasta-resumo-switch" accessibilityLabel="Resumo mensal por e-mail"
              onValueChange={(v) => rodar("resumo", async () => { await api(`/office/clients/${cid}/pasta/resumo`, { method: "PUT", body: JSON.stringify({ ativo: v }) }); return v ? "Resumo mensal ligado." : "Resumo mensal desligado."; })}
              trackColor={{ true: colors.brandPrimary, false: colors.border }} /></View>
          </View>
          {d.tem_email || !d.erro ? <Text style={es.small}>{d.tem_email ? "Todo começo de mês o cliente recebe um e-mail com as notas, guias e recibos do mês anterior, com um link seguro para baixar cada um." : d.erro ? "" : "Cadastre o e-mail do cliente para ligar o resumo mensal."}</Text> : null}
          {d.tem_email ? (<>
            <OpcoesPilula testID="pasta-resumo-periodo" valor={passado} onEscolher={setPassado} opcoes={[{ valor: true, titulo: "Mês passado" }, { valor: false, titulo: "Este mês" }]} />
            <Pressable disabled={!!busy} style={es.secundario} testID="pasta-resumo-agora" accessibilityRole="button"
              onPress={() => rodar("agora", async () => { const r = await api<any>(`/office/clients/${cid}/pasta/resumo/enviar`, { method: "POST", body: JSON.stringify(passado ? {} : { mes: mesAtual() }) }); return `E-mail enviado com ${r.arquivos} arquivo(s) de ${nomeMes(r.mes)}.`; })}>
              {busy === "agora" ? <ActivityIndicator color={colors.brandPrimary} /> : <MaterialCommunityIcons name="email-fast-outline" size={22} color={colors.brandPrimary} />}
              <Text style={es.secundarioT}>Enviar agora o do mês</Text>
            </Pressable>
          </>) : null}
          {aviso("resumo")}
        </View>
      </>)}
    </FolhaModal>
  );
}
