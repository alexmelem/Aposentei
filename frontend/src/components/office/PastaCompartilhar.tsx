import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Switch, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api, API_URL, WEB_BASE } from "@/src/utils/api";
import { compartilhar } from "@/src/utils/compartilhar";
import { msgErro } from "@/src/utils/erro";

type Link = { token: string; url: string; so_fiscal: boolean; mes: string | null; acessos: number; expira_em: string; origem: string };
type Dados = { links: Link[]; tem_email: boolean; resumo_mensal: boolean };
const dt = (iso: string) => new Date(iso).toLocaleDateString("pt-BR", { timeZone: "America/Sao_Paulo" });
const mesAtual = () => new Date().toLocaleDateString("en-CA", { timeZone: "America/Sao_Paulo" }).slice(0, 7);
const base = () => (WEB_BASE ? window.location.origin : API_URL);

/** Compartilhar a pasta por link (vence sozinho, pode ser desativado) e resumo mensal por e-mail ao cliente. */
export function PastaCompartilhar({ cid, nomeMes }: { cid: string; nomeMes: (m: string) => string }) {
  const [d, setD] = useState<Dados | null>(null);
  const [soFiscal, setSoFiscal] = useState(true);
  const [dias, setDias] = useState(30);
  const [busy, setBusy] = useState<string | null>(null);
  const [passado, setPassado] = useState(true);
  const [msg, setMsg] = useState<{ t: string; erro?: boolean } | null>(null);
  const load = useCallback(() => { api<Dados>(`/office/clients/${cid}/pasta/links`).then(setD).catch(() => setD({ links: [], tem_email: false, resumo_mensal: false })); }, [cid]);
  useEffect(() => { load(); }, [load]);

  const rodar = async (chave: string, f: () => Promise<string | void>) => {
    setBusy(chave); setMsg(null);
    try { const t = await f(); if (t) setMsg({ t }); load(); }
    catch (e) { setMsg({ t: msgErro(e), erro: true }); }
    finally { setBusy(null); }
  };
  const enviarLink = (l: Link) => compartilhar(`Arquivos da sua pasta${l.mes ? ` (${nomeMes(l.mes)})` : ""}, válidos até ${dt(l.expira_em)}: ${base()}${l.url}`, "Pasta do cliente");
  const criar = () => rodar("criar", async () => {
    const l = await api<Link>(`/office/clients/${cid}/pasta/links`, { method: "POST", body: JSON.stringify({ dias, so_fiscal: soFiscal }) });
    await enviarLink(l);
    return "Link criado. Envie ao cliente pelo WhatsApp ou e-mail.";
  });

  if (!d) return <ActivityIndicator color={colors.brandPrimary} />;
  return (
    <View style={s.box} testID="pasta-compartilhar">
      <Text style={s.t}>Compartilhar a pasta por link</Text>
      <Text style={s.small}>Quem recebe o link vê e baixa os arquivos sem entrar no app. O link vence sozinho e você pode desativar quando quiser.</Text>
      <View style={s.linha}>
        {[[true, "Só notas, guias e recibos"], [false, "Pasta inteira"]].map(([v, r]) => (
          <Pressable key={String(v)} onPress={() => setSoFiscal(v as boolean)} style={[s.chip, soFiscal === v && s.chipOn]} testID={`pasta-link-escopo-${v ? "fiscal" : "tudo"}`}
            accessibilityRole="radio" accessibilityState={{ checked: soFiscal === v, selected: soFiscal === v }}>
            <Text style={[s.chipT, soFiscal === v && { color: colors.onBrandPrimary }]}>{r as string}</Text>
          </Pressable>
        ))}
      </View>
      <View style={s.linha}>
        {[7, 30, 90].map((n) => (
          <Pressable key={n} onPress={() => setDias(n)} style={[s.chip, dias === n && s.chipOn]} testID={`pasta-link-dias-${n}`} accessibilityRole="radio" accessibilityState={{ checked: dias === n, selected: dias === n }}>
            <Text style={[s.chipT, dias === n && { color: colors.onBrandPrimary }]}>Vale {n} dias</Text>
          </Pressable>
        ))}
      </View>
      <Pressable onPress={criar} disabled={!!busy} style={s.btn} testID="pasta-link-criar" accessibilityRole="button">
        {busy === "criar" ? <ActivityIndicator color={colors.onBrandPrimary} /> : <MaterialCommunityIcons name="link-variant" size={22} color={colors.onBrandPrimary} />}
        <Text style={s.btnT}>Criar e enviar link</Text>
      </Pressable>
      {d.links.map((l) => (
        <View key={l.token} style={s.item} testID={`pasta-link-${l.token}`}>
          <View style={{ flex: 1, gap: 2 }}>
            <Text style={s.nome}>{l.mes ? nomeMes(l.mes) : l.so_fiscal ? "Notas, guias e recibos" : "Pasta inteira"}{l.origem.startsWith("resumo") ? " · resumo por e-mail" : ""}</Text>
            <Text style={s.small}>Vale até {dt(l.expira_em)} · aberto {l.acessos} vez(es)</Text>
          </View>
          <Pressable onPress={() => enviarLink(l)} style={s.mini} testID={`pasta-link-enviar-${l.token}`} accessibilityLabel="Enviar link de novo">
            <MaterialCommunityIcons name="share-variant" size={22} color={colors.brandPrimary} />
          </Pressable>
          <Pressable onPress={() => rodar(l.token, async () => { await api(`/office/clients/${cid}/pasta/links/${l.token}`, { method: "DELETE" }); return "Link desativado. Quem tiver o endereço não abre mais."; })}
            style={s.mini} testID={`pasta-link-desativar-${l.token}`} accessibilityLabel="Desativar link">
            {busy === l.token ? <ActivityIndicator color={colors.error} /> : <MaterialCommunityIcons name="link-variant-off" size={22} color={colors.error} />}
          </Pressable>
        </View>
      ))}

      <View style={[s.linha, s.sep]}>
        <View style={{ flex: 1, gap: 2 }}>
          <Text style={s.t}>Resumo mensal por e-mail</Text>
          <Text style={s.small}>{d.tem_email ? "Todo começo de mês o cliente recebe um e-mail com as notas, guias e recibos do mês anterior, com um link seguro para baixar cada um." : "Cadastre o e-mail do cliente para ligar o resumo mensal."}</Text>
        </View>
        <Switch value={d.resumo_mensal} disabled={!d.tem_email || !!busy} testID="pasta-resumo-switch" accessibilityLabel="Resumo mensal por e-mail"
          onValueChange={(v) => rodar("resumo", async () => { await api(`/office/clients/${cid}/pasta/resumo`, { method: "PUT", body: JSON.stringify({ ativo: v }) }); return v ? "Resumo mensal ligado." : "Resumo mensal desligado."; })}
          trackColor={{ true: colors.brandPrimary, false: colors.border }} />
      </View>
      {d.tem_email ? (
        <View style={s.linha}>
          {([[true, "Mês passado"], [false, "Este mês"]] as const).map(([v, r]) => (
            <Pressable key={r} onPress={() => setPassado(v)} style={[s.chip, passado === v && s.chipOn]} testID={`pasta-resumo-mes-${v ? "passado" : "atual"}`}
              accessibilityRole="radio" accessibilityState={{ checked: passado === v, selected: passado === v }}>
              <Text style={[s.chipT, passado === v && { color: colors.onBrandPrimary }]}>{r}</Text>
            </Pressable>
          ))}
        </View>
      ) : null}
      {d.tem_email ? (
        <Pressable onPress={() => rodar("agora", async () => { const r = await api<any>(`/office/clients/${cid}/pasta/resumo/enviar`, { method: "POST", body: JSON.stringify(passado ? {} : { mes: mesAtual() }) }); return `E-mail enviado com ${r.arquivos} arquivo(s) de ${nomeMes(r.mes)}.`; })}
          disabled={!!busy} style={s.btn2} testID="pasta-resumo-agora" accessibilityRole="button">
          {busy === "agora" ? <ActivityIndicator color={colors.brandPrimary} /> : <MaterialCommunityIcons name="email-fast-outline" size={22} color={colors.brandPrimary} />}
          <Text style={[s.btnT, { color: colors.brandPrimary }]}>Enviar resumo agora</Text>
        </Pressable>
      ) : null}
      {msg ? <Text style={[s.small, { color: msg.erro ? colors.error : colors.success, fontWeight: "700" }]} testID="pasta-compartilhar-msg">{msg.t}</Text> : null}
    </View>
  );
}

const s = StyleSheet.create({
  box: { gap: spacing.sm, paddingTop: spacing.sm, borderTopWidth: 1, borderTopColor: colors.divider },
  t: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  nome: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  small: { fontSize: 15, color: colors.muted, lineHeight: 21 },
  linha: { flexDirection: "row", flexWrap: "wrap", alignItems: "center", gap: spacing.xs },
  sep: { paddingTop: spacing.sm, borderTopWidth: 1, borderTopColor: colors.divider },
  chip: { minHeight: 44, justifyContent: "center", paddingHorizontal: spacing.md, borderRadius: radius.pill, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  chipOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  chipT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  btn: { flexDirection: "row", alignItems: "center", justifyContent: "center", gap: spacing.xs, minHeight: 52, borderRadius: radius.md, backgroundColor: colors.brandPrimary },
  btn2: { flexDirection: "row", alignItems: "center", justifyContent: "center", gap: spacing.xs, minHeight: 52, borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandPrimary },
  btnT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onBrandPrimary },
  item: { flexDirection: "row", alignItems: "center", gap: spacing.xs, paddingTop: spacing.sm, borderTopWidth: 1, borderTopColor: colors.divider },
  mini: { width: 48, height: 48, alignItems: "center", justifyContent: "center", borderRadius: radius.md, borderWidth: 1, borderColor: colors.border },
});
