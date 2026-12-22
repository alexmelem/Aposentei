import { useCallback, useEffect, useState } from "react";
import { Linking, Pressable, Text, View } from "react-native";
import * as DocumentPicker from "expo-document-picker";
import { colors, spacing } from "@/src/theme";
import { api, API_URL, getToken } from "@/src/utils/api";
import { uploadForm } from "@/src/utils/upload";
import { s } from "@/app/folha/index";
import { SaldoMotor } from "@/src/components/servico/SaldoMotor";

const brl = (v: number) => `R$ ${Number(v || 0).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

/** Recálculo do INSS: envia o retorno do eSocial (S-5001 em XML ou ZIP, ou CSV cpf;inss) e compara com o desconto da folha. */
export function EsocialInss({ eid, comp }: { eid: string; comp: string }) {
  const [r, setR] = useState<any>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const url = `/folha/empresas/${eid}/competencias/${comp}/esocial`;
  const load = useCallback(() => { api<any>(url).then(setR).catch(() => setR(null)); }, [url]);
  useEffect(load, [load]);
  const enviar = async () => {
    const p = await DocumentPicker.getDocumentAsync({ type: ["text/xml", "application/xml", "application/zip", "text/csv", "*/*"], copyToCacheDirectory: true });
    if (p.canceled || !p.assets?.[0]) return;
    const a = p.assets[0];
    setBusy(true); setMsg(null);
    try {
      const res: any = await uploadForm(`${API_URL}/api${url}`, { files: { file: { uri: a.uri, name: a.name, mimeType: a.mimeType || undefined } }, headers: { Authorization: `Bearer ${(await getToken()) || ""}` } });
      const j = typeof res?.json === "function" ? await res.json() : res;
      if (j?.detail) setMsg(j.detail === "sem_dados_esocial" ? "Não encontrei CPF e INSS no arquivo. Envie o XML do S-5001 (ou ZIP) ou um CSV cpf;inss." : "Não consegui ler o arquivo.");
      else setR(j);
    } catch { setMsg("Não foi possível enviar o arquivo."); } finally { setBusy(false); }
  };
  return (
    <View style={s.card} testID="folha-esocial">
      <SaldoMotor funcao="folha-esocial" />
      <Text style={s.t}>Conferir INSS com o eSocial</Text>
      <Text style={s.small}>Envie o retorno do eSocial do mês (evento S-5001 em XML, vários juntos ou ZIP) ou uma planilha CSV com cpf;inss. Mostramos quem tem diferença no desconto.</Text>
      <Pressable testID="folha-esocial-enviar" disabled={busy} onPress={enviar} style={[s.chip, { alignSelf: "flex-start" }]}><Text style={s.chipT}>{busy ? "Lendo..." : "Enviar arquivo do eSocial"}</Text></Pressable>
      {msg ? <Text style={[s.small, { color: colors.error }]} testID="folha-esocial-msg">{msg}</Text> : null}
      {r?.linhas?.length ? (<>
        <Text style={[s.small, { fontWeight: "800", color: r.diferencas ? colors.warning : colors.success }]} testID="folha-esocial-resumo">
          {r.diferencas ? `${r.diferencas} diferença(s) encontrada(s)` : "Tudo confere com o eSocial"}
        </Text>
        {r.linhas.map((l: any) => (
          <View key={l.func_id} style={{ gap: 2, paddingVertical: spacing.xs }} testID={`folha-esocial-${l.func_id}`}>
            <Text style={[s.small, { color: colors.onSurface, fontWeight: "700" }]}>{l.ok ? "✓" : "!"} {l.nome}</Text>
            <Text style={s.small}>Folha {brl(l.app)} · eSocial {l.esocial == null ? "—" : brl(l.esocial)}{l.diferenca ? ` · diferença ${brl(l.diferenca)}` : ""}</Text>
            {l.motivo ? <Text style={[s.small, { color: colors.warning }]}>{l.motivo}</Text> : null}
          </View>
        ))}
        {r.fora_da_folha?.map((x: any) => <Text key={x.cpf} style={[s.small, { color: colors.warning }]}>! CPF {x.cpf} está no eSocial ({brl(x.esocial)}) mas não na folha do app</Text>)}
      </>) : null}
    </View>
  );
}

/** Informes de rendimentos do ano: PDF de todos, envio por e-mail a cada funcionário e quem já abriu. */
export function InformesCard({ eid, ano }: { eid: string; ano: number }) {
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const [rec, setRec] = useState<any[] | null>(null);
  const [busy, setBusy] = useState(false);
  const abrir = async () => Linking.openURL(`${API_URL}/api/folha/empresas/${eid}/informes/${ano}?token=${encodeURIComponent((await getToken()) || "")}`);
  const enviar = async () => {
    setBusy(true); setMsg(null);
    try {
      const r = await api<any>(`/folha/empresas/${eid}/informes/${ano}/enviar`, { method: "POST", body: JSON.stringify({}) });
      setMsg({ ok: r.enviados > 0, t: `${r.enviados} informe(s) enviado(s)${r.falhas ? ` · ${r.falhas} não saíram, envie de novo` : ""}${r.sem_email?.length ? ` · sem e-mail: ${r.sem_email.slice(0, 5).join(", ")}` : ""}.` });
    } catch { setMsg({ ok: false, t: "Não foi possível enviar agora." }); } finally { setBusy(false); }
  };
  const ver = () => api<any>(`/folha/empresas/${eid}/competencias/informe-${ano}/envio`).then((r) => setRec(r.destinos)).catch(() => setRec([]));
  return (
    <View style={s.card} testID="folha-informes-card">
      <Text style={s.t}>Informes de rendimentos {ano}</Text>
      <View style={s.row}>
        <Pressable testID="folha-informes" onPress={abrir} style={s.chip}><Text style={s.chipT}>PDF de todos</Text></Pressable>
        <Pressable testID="folha-informes-enviar" disabled={busy} onPress={enviar} style={s.chip}><Text style={s.chipT}>{busy ? "Enviando..." : "Enviar a cada funcionário"}</Text></Pressable>
        <Pressable testID="folha-informes-recibo" onPress={ver} style={s.chip}><Text style={s.chipT}>Quem abriu</Text></Pressable>
      </View>
      {msg ? <Text style={[s.small, { color: msg.ok ? colors.success : colors.error }]} testID="folha-informes-msg">{msg.t}</Text> : null}
      {rec ? (rec.length ? rec.map((g: any) => (
        <Text key={g.destino} style={[s.small, { color: g.docs[0]?.aberto_em ? colors.success : colors.muted }]} testID={`folha-informes-rec-${g.destino}`}>
          • {g.nome || g.destino}: {g.docs[0]?.aberto_em ? `aberto em ${new Date(g.docs[0].aberto_em).toLocaleString("pt-BR")}` : "ainda não aberto"}
        </Text>
      )) : <Text style={s.small}>Nenhum informe enviado ainda.</Text>) : null}
    </View>
  );
}
