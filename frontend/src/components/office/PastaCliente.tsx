import { useState } from "react";
import { ActivityIndicator, Linking, Platform, Pressable, StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api, API_URL, WEB_BASE } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { PastaCompartilhar } from "@/src/components/office/PastaCompartilhar";

type Doc = { doc_id: string; tipo: string; arquivo: string; origem: string; enviado_em: string | null; lido_em: string | null; lido: boolean; ilegivel: boolean; fiscal?: boolean; mes?: string | null };
const dt = (iso: string | null) => (iso ? new Date(iso).toLocaleDateString("pt-BR", { timeZone: "America/Sao_Paulo" }) : "");
const MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"];
const nomeMes = (m: string) => `${MESES[Number(m.slice(5, 7)) - 1]} de ${m.slice(0, 4)}`;
const tipoFiscal = (arq: string) => {
  const a = arq.toLowerCase();
  const ext = a.endsWith(".xml") ? "XML" : a.endsWith(".json") ? "Recibo" : "PDF";
  if (/^nfs-?e/.test(a)) return [`NFS-e · ${ext}`, "receipt"];
  if (/^nfce/.test(a)) return [`NFC-e · ${ext}`, "receipt"];
  if (/^nfe/.test(a)) return [`NF-e · ${ext}`, "receipt"];
  if (/^(cte|mdfe|nfcom|dce)/.test(a)) return [`${a.split(" ")[0].toUpperCase()} · ${ext}`, "truck-outline"];
  if (/guia|das|darf|gerar|emitir/.test(a)) return [`Guia · ${ext}`, "cash-check"];
  return [`Declaração e recibo · ${ext}`, "file-certificate-outline"];
};

/** Pasta do cliente: documentos da ficha e dos casos; notas, guias e recibos fiscais separados por mês. */
export function PastaCliente({ cid, docs }: { cid: string; docs: Doc[] }) {
  const [abrindo, setAbrindo] = useState<string | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [comp, setComp] = useState(false);
  const abrir = async (d: Doc, baixar: boolean) => {
    const chave = `${d.doc_id}-${baixar ? "b" : "a"}`;
    setAbrindo(chave); setErro(null);
    // No navegador a aba abre antes da espera (senão o bloqueador de janelas barra); no celular abre no navegador do sistema.
    const w = Platform.OS === "web" && typeof window !== "undefined" ? window.open("", "_blank") : null;
    try {
      const r = await api<{ url: string }>(`/office/clients/${cid}/docs/${d.doc_id}/abrir`, { method: "POST" });
      const url = `${WEB_BASE ? window.location.origin : API_URL}${r.url}${baixar ? "&baixar=1" : ""}`;
      if (w) w.location.href = url; else await Linking.openURL(url);
    } catch (e) { w?.close(); setErro(msgErro(e, "Não foi possível abrir o arquivo agora. Tente de novo.")); }
    finally { setAbrindo(null); }
  };
  const botoes = (d: Doc) => (
    <View style={s.acoes}>
      {([[false, "eye-outline", "Abrir"], [true, "download-outline", "Baixar"]] as const).map(([b, ic, r]) => (
        <Pressable key={r} onPress={() => abrir(d, b)} disabled={!!abrindo} style={s.mini} testID={`pasta-${b ? "baixar" : "abrir"}-${d.doc_id}`}
          accessibilityRole="button" accessibilityLabel={`${r} ${d.arquivo}`}>
          {abrindo === `${d.doc_id}-${b ? "b" : "a"}` ? <ActivityIndicator color={colors.brandPrimary} /> : <MaterialCommunityIcons name={ic} size={22} color={colors.brandPrimary} />}
        </Pressable>
      ))}
    </View>
  );
  const fiscais = docs.filter((d) => d.fiscal);
  const outros = docs.filter((d) => !d.fiscal);
  const mesDe = (d: Doc) => d.mes || (d.enviado_em ? new Date(d.enviado_em).toLocaleDateString("en-CA", { timeZone: "America/Sao_Paulo" }).slice(0, 7) : "sem data");
  const meses = Array.from(new Set(fiscais.map(mesDe))).sort().reverse();
  const [escolhido, setAberto] = useState<string | null | undefined>(undefined);
  const aberto = escolhido === undefined || (escolhido && !meses.includes(escolhido)) ? meses[0] || null : escolhido;  // acompanha a lista quando os documentos mudam
  const lidos = outros.filter((d) => d.lido).length;
  return (
    <View style={s.card} testID="pasta-cliente">
      <View style={s.cab}>
        <MaterialCommunityIcons name="folder-account-outline" size={24} color={colors.brandPrimary} />
        <Text style={[s.t, { flex: 1 }]} accessibilityRole="header">Pasta do cliente</Text>
        <Pressable onPress={() => setComp(!comp)} style={[s.comp, comp && { backgroundColor: colors.brandTertiary }]} testID="pasta-compartilhar-abrir"
          accessibilityRole="button" accessibilityState={{ expanded: comp }}>
          <MaterialCommunityIcons name="share-variant-outline" size={20} color={colors.brandPrimary} />
          <Text style={[s.small, { color: colors.brandPrimary, fontWeight: "800" }]}>Compartilhar</Text>
        </Pressable>
      </View>
      {comp ? <PastaCompartilhar cid={cid} nomeMes={nomeMes} /> : null}
      {erro ? <Text style={[s.small, { color: colors.error, fontWeight: "700" }]} testID="pasta-erro">{erro}</Text> : null}
      {fiscais.length ? (
        <View style={{ gap: spacing.xs }} testID="pasta-fiscal">
          <Text style={s.nome}>Notas, guias e recibos fiscais</Text>
          {meses.map((m) => {
            const lista = fiscais.filter((d) => mesDe(d) === m);
            const on = aberto === m;
            return (
              <View key={m} style={{ gap: spacing.xs }}>
                <Pressable testID={`pasta-mes-${m}`} onPress={() => setAberto(on ? null : m)} style={s.mes} accessibilityRole="button" accessibilityState={{ expanded: on }}>
                  <MaterialCommunityIcons name="calendar-month-outline" size={22} color={colors.brandPrimary} />
                  <Text style={[s.nome, { flex: 1, color: colors.brandPrimary }]}>{m === "sem data" ? "Sem data" : nomeMes(m)}</Text>
                  <Text style={s.n}>{lista.length}</Text>
                  <MaterialCommunityIcons name={on ? "chevron-up" : "chevron-down"} size={24} color={colors.onSurface} />
                </Pressable>
                {on ? lista.map((d) => {
                  const [t, ic] = tipoFiscal(d.arquivo);
                  return (
                    <View key={d.doc_id} style={s.item} testID={`pasta-fiscal-${d.doc_id}`}>
                      <MaterialCommunityIcons name={ic as any} size={22} color={colors.brandPrimary} />
                      <View style={{ flex: 1, gap: 2 }}>
                        <Text style={s.nome}>{t}</Text>
                        <Text style={s.small}>{d.arquivo.replace(/\.(pdf|xml|json)$/i, "")} · {dt(d.enviado_em)}</Text>
                      </View>
                      {botoes(d)}
                    </View>
                  );
                }) : null}
              </View>
            );
          })}
        </View>
      ) : null}
      {outros.length || !fiscais.length ? <Text style={s.small}>{outros.length ? `${outros.length} documento(s), ${lidos} já lido(s). Os relatórios não pedem de novo o que já está aqui.` : "Nenhum documento ainda. Envie pelo checklist abaixo ou peça ao cliente."}</Text> : null}
      {outros.map((d) => (
        <View key={d.doc_id} style={s.item} testID={`pasta-doc-${d.doc_id}`}>
          <MaterialCommunityIcons name={d.ilegivel ? "file-alert-outline" : d.lido ? "file-check-outline" : "file-clock-outline"} size={22}
            color={d.ilegivel ? colors.error : d.lido ? colors.success : colors.warning} />
          <View style={{ flex: 1, gap: 2 }}>
            <Text style={s.nome}>{d.tipo}</Text>
            {d.arquivo ? <Text style={s.small} numberOfLines={1}>{d.arquivo}</Text> : null}
            <Text style={s.small}>{d.origem} · enviado em {dt(d.enviado_em) || "—"}</Text>
            <Text style={[s.small, { color: d.ilegivel ? colors.error : d.lido ? colors.success : colors.warning, fontWeight: "700" }]}>
              {d.ilegivel ? "Ilegível: envie de novo" : d.lido ? `Lido em ${dt(d.lido_em) || "data não registrada"}` : "Ainda não lido"}
            </Text>
          </View>
          {d.origem === "Ficha do cliente" ? botoes(d) : null}
        </View>
      ))}
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  cab: { flexDirection: "row", alignItems: "center", gap: spacing.xs },
  t: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  acoes: { flexDirection: "row", gap: spacing.xs, alignSelf: "center" },
  mini: { width: 48, height: 48, alignItems: "center", justifyContent: "center", borderRadius: radius.md, borderWidth: 1, borderColor: colors.border },
  comp: { flexDirection: "row", alignItems: "center", gap: 4, minHeight: 44, paddingHorizontal: spacing.sm, borderRadius: radius.pill, borderWidth: 1, borderColor: colors.brandPrimary },
  item: { flexDirection: "row", gap: spacing.sm, paddingTop: spacing.sm, borderTopWidth: 1, borderTopColor: colors.divider },
  mes: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 52, paddingHorizontal: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.brandTertiary },
  n: { minWidth: 32, textAlign: "center", paddingHorizontal: spacing.xs, borderRadius: radius.pill, backgroundColor: colors.border, fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  nome: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  small: { fontSize: 15, color: colors.muted, lineHeight: 21 },
});
