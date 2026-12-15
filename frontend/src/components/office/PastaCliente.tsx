import { useState } from "react";
import { ActivityIndicator, Linking, Platform, Pressable, StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api, API_URL, WEB_BASE } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { PastaCompartilhar } from "@/src/components/office/PastaCompartilhar";

type Doc = { doc_id: string; tipo: string; arquivo: string; origem: string; enviado_em: string | null; lido_em: string | null; lido: boolean; ilegivel: boolean;
  fiscal?: boolean; mes?: string | null; tamanho?: number | null; baixavel?: boolean };
type Filtro = "todos" | "notas" | "guias" | "recibos" | "outros";
const dt = (iso: string | null) => (iso ? new Date(iso).toLocaleDateString("pt-BR", { timeZone: "America/Sao_Paulo" }) : "");
const MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"];
const nomeMes = (m: string) => `${MESES[Number(m.slice(5, 7)) - 1]} de ${m.slice(0, 4)}`;
const kb = (n?: number | null) => (!n ? "" : n < 1024 * 1024 ? `${Math.max(1, Math.round(n / 1024))} KB` : `${(n / 1024 / 1024).toFixed(1).replace(".", ",")} MB`);
const iniciais = (n: string) => n.trim().split(/\s+/).filter(Boolean).slice(0, 2).map((p) => p[0]).join("").toUpperCase() || "?";
const ext = (arq: string) => (arq.toLowerCase().match(/\.(\w+)$/)?.[1] || "").toUpperCase();

/** Categoria do arquivo fiscal pelo nome (notas, guias ou recibos de declaração). */
const categoria = (d: Doc): Filtro => {
  if (!d.fiscal) return "outros";
  const a = d.arquivo.toLowerCase();
  if (/^(nfs-?e|nfce|nfe|cte|mdfe|nfcom|dce|nota)/.test(a)) return "notas";
  if (/(^|[^a-z])(guia|darf|gerar|emitir)|(^|[^a-z])das([^a-z]|$)/.test(a)) return "guias";  // "DAS_novembro" é guia; "PGDAS-D" e "DASN" (declarações) não
  return "recibos";
};
const titulo = (d: Doc) => {
  const base = d.arquivo.replace(/\.\w+$/, "") || d.tipo;
  const rot = d.tipo && d.tipo !== d.tipo.toUpperCase() ? d.tipo : base;  // tipo sem nome próprio (ex.: "DOCUMENTO"): usa o nome do arquivo
  return d.fiscal || rot === base ? `${base}${ext(d.arquivo) ? ` · ${ext(d.arquivo)}` : ""}` : rot;
};
/** Ícone colorido por formato: XML azul, PDF vermelho, imagem cinza (como no modelo). */
const icone = (d: Doc): [string, string] => {
  const e = ext(d.arquivo);
  if (e === "XML" || e === "JSON") return ["file-code-outline", colors.brandPrimary];
  if (e === "PDF") return ["file-pdf-box", colors.error];
  if (["JPG", "JPEG", "PNG", "WEBP", "HEIC"].includes(e)) return ["file-image-outline", colors.muted];
  return ["file-document-outline", colors.muted];
};
const FILTROS: [Filtro, string][] = [["todos", "Todos"], ["notas", "Notas"], ["guias", "Guias"], ["recibos", "Recibos"], ["outros", "Outros"]];

/** Pasta do cliente: um mês por vez (setas), filtros por tipo, abrir e baixar com um toque e compartilhar por link. */
export function PastaCliente({ cid, docs, cliente }: { cid: string; docs: Doc[]; cliente?: string }) {
  const [abrindo, setAbrindo] = useState<string | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [comp, setComp] = useState(false);
  const [filtro, setFiltro] = useState<Filtro>("todos");
  const mesDe = (d: Doc) => d.mes || (d.enviado_em ? new Date(d.enviado_em).toLocaleDateString("en-CA", { timeZone: "America/Sao_Paulo" }).slice(0, 7) : "sem data");
  const meses = Array.from(new Set(docs.map(mesDe))).sort().reverse();
  const [escolhido, setEscolhido] = useState<string | null>(null);
  const setMes = (m: string) => { setEscolhido(m); setFiltro("todos"); };  // ao trocar o mês, volta para Todos
  const mes = escolhido && meses.includes(escolhido) ? escolhido : meses[0] || null;  // acompanha a lista quando os documentos mudam
  const i = mes ? meses.indexOf(mes) : -1;
  const doMes = docs.filter((d) => mesDe(d) === mes);
  const lista = filtro === "todos" ? doMes : doMes.filter((d) => categoria(d) === filtro);
  const naoLidos = doMes.filter((d) => !d.fiscal && !d.lido).length;

  const abrir = async (d: Doc, baixar: boolean) => {
    setAbrindo(`${d.doc_id}-${baixar ? "b" : "a"}`); setErro(null);
    // No navegador a aba abre antes da espera (senão o bloqueador de janelas barra); no celular abre no navegador do sistema.
    const w = Platform.OS === "web" && typeof window !== "undefined" ? window.open("", "_blank") : null;
    try {
      const r = await api<{ url: string }>(`/office/clients/${cid}/docs/${d.doc_id}/abrir`, { method: "POST" });
      const url = `${WEB_BASE ? window.location.origin : API_URL}${r.url}${baixar ? "&baixar=1" : ""}`;
      if (w) w.location.href = url; else await Linking.openURL(url);
    } catch (e) { w?.close(); setErro(msgErro(e, "Não foi possível abrir o arquivo agora. Tente de novo.")); }
    finally { setAbrindo(null); }
  };

  return (
    <View style={s.card} testID="pasta-cliente">
      <Text style={s.t} accessibilityRole="header">Pasta do cliente</Text>
      <View style={s.cab}>
        <View style={s.avatar}><Text style={s.avatarT}>{iniciais(cliente || "")}</Text></View>
        <View style={{ flex: 1, minWidth: 0 }}>
          <Text style={s.nome} numberOfLines={2}>{cliente || "Cliente"}</Text>
          <Text style={s.small}>{docs.length} arquivo(s) na pasta</Text>
        </View>
      </View>
      <Pressable onPress={() => setComp(true)} style={s.comp} testID="pasta-compartilhar-abrir" accessibilityRole="button">
        <MaterialCommunityIcons name="share-variant" size={22} color={colors.brandPrimary} />
        <Text style={s.compT}>Compartilhar a pasta</Text>
      </Pressable>
      <PastaCompartilhar cid={cid} nomeMes={nomeMes} visivel={comp} onFechar={() => setComp(false)} />
      {erro ? <Text style={[s.small, { color: colors.error, fontWeight: "700" }]} testID="pasta-erro">{erro}</Text> : null}

      {!docs.length ? (
        <View style={s.vazio} testID="pasta-vazia">
          <MaterialCommunityIcons name="folder-open-outline" size={36} color={colors.muted} />
          <Text style={s.nome}>Nenhum documento ainda</Text>
          <Text style={s.small}>Envie pelo checklist abaixo ou peça ao cliente em “Pedir documentos”.</Text>
        </View>
      ) : (<>
        <View style={s.mesNav}>
          <Pressable onPress={() => setMes(meses[i + 1])} disabled={i >= meses.length - 1} style={[s.seta, i >= meses.length - 1 && { opacity: 0.3 }]} testID="pasta-mes-anterior" accessibilityRole="button" accessibilityLabel="Mês anterior">
            <MaterialCommunityIcons name="chevron-left" size={34} color={colors.brandPrimary} />
          </Pressable>
          <Text style={s.mesT} testID="pasta-mes-atual">{mes === "sem data" || !mes ? "Sem data" : nomeMes(mes).replace(/^./, (c) => c.toUpperCase())}</Text>
          <Pressable onPress={() => setMes(meses[i - 1])} disabled={i <= 0} style={[s.seta, i <= 0 && { opacity: 0.3 }]} testID="pasta-mes-proximo" accessibilityRole="button" accessibilityLabel="Próximo mês">
            <MaterialCommunityIcons name="chevron-right" size={34} color={colors.brandPrimary} />
          </Pressable>
        </View>
        <View style={s.filtros}>
          {FILTROS.filter(([f]) => f === "todos" || doMes.some((d) => categoria(d) === f)).map(([f, r]) => (
            <Pressable key={f} onPress={() => setFiltro(f)} style={[s.filtro, filtro === f && s.filtroOn]} testID={`pasta-filtro-${f}`}
              accessibilityRole="radio" accessibilityState={{ checked: filtro === f, selected: filtro === f }} aria-checked={filtro === f}>
              <Text style={[s.filtroT, filtro === f && { color: colors.onBrandPrimary }]}>{r}</Text>
            </Pressable>
          ))}
        </View>
        {lista.length ? lista.map((d) => {
          const [ic, cor] = icone(d);
          const pendente = !d.fiscal && !d.lido;
          return (
            <View key={d.doc_id} style={s.item} testID={`pasta-${d.fiscal ? "fiscal" : "doc"}-${d.doc_id}`}>
              <View style={[s.tipo, { backgroundColor: cor }]}><MaterialCommunityIcons name={ic as any} size={26} color={colors.onBrandPrimary} /></View>
              <View style={{ flex: 1, minWidth: 0, gap: 2 }}>
                <View style={{ flexDirection: "row", alignItems: "center", gap: 6 }}>
                  <Text style={[s.nome, { flexShrink: 1, wordBreak: "break-word" } as any]} numberOfLines={3}>{titulo(d)}</Text>
                  {pendente ? <View style={[s.ponto, { backgroundColor: d.ilegivel ? colors.error : colors.warning }]} /> : null}
                </View>
                <Text style={s.small}>
                  {d.fiscal ? [dt(d.enviado_em), kb(d.tamanho)].filter(Boolean).join(" · ")
                    : `Enviado em ${dt(d.enviado_em) || "—"} · ${d.ilegivel ? "ilegível: peça de novo" : d.lido ? "já lido" : "ainda não lido"}`}
                </Text>
                {!d.fiscal && d.origem !== "Ficha do cliente" ? <Text style={s.small} numberOfLines={1}>{d.origem}</Text> : null}
              </View>
              {d.baixavel ? <View style={{ gap: spacing.xs }}>{(["a", "b"] as const).map((k) => (
                <Pressable key={k} onPress={() => abrir(d, k === "b")} disabled={!!abrindo} style={s.redondo} testID={`pasta-${k === "b" ? "baixar" : "abrir"}-${d.doc_id}`}
                  accessibilityRole="button" accessibilityLabel={`${k === "b" ? "Baixar" : "Abrir"} ${d.arquivo}`}>
                  {abrindo === `${d.doc_id}-${k}` ? <ActivityIndicator color={colors.brandPrimary} /> : <MaterialCommunityIcons name={k === "b" ? "download" : "eye"} size={24} color={colors.brandPrimary} />}
                </Pressable>
              ))}</View> : null}
            </View>
          );
        }) : (
          <View style={s.vazio} testID="pasta-vazio-mes">
            <MaterialCommunityIcons name="folder-open-outline" size={36} color={colors.muted} />
            <Text style={s.nome}>Nenhum documento deste tipo neste mês</Text>
            <Text style={s.small}>Toque em Todos ou troque o mês nas setas.</Text>
          </View>
        )}
        <Text style={s.resumo} testID="pasta-resumo-mes">{doMes.length} documento(s){naoLidos ? ` · ${naoLidos} ainda não lido(s)` : ""}</Text>
      </>)}
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.md },  // sem moldura extra: os cartões de arquivo ganham a largura toda
  t: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  cab: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  avatar: { width: 48, height: 48, borderRadius: 24, alignItems: "center", justifyContent: "center", backgroundColor: colors.brandTertiary },
  avatarT: { fontSize: fontSize.lg, fontWeight: "800", color: colors.brandPrimary },
  nome: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  small: { fontSize: 16, color: colors.muted, lineHeight: 21 },
  comp: { flexDirection: "row", alignItems: "center", justifyContent: "center", gap: 6, minHeight: 52, paddingHorizontal: spacing.sm, borderRadius: radius.md, borderWidth: 1.5, borderColor: colors.brandPrimary },
  compT: { fontSize: fontSize.base, fontWeight: "800", color: colors.brandPrimary },
  mesNav: { flexDirection: "row", alignItems: "center", justifyContent: "space-between" },
  seta: { width: 48, height: 48, alignItems: "center", justifyContent: "center" },
  mesT: { flex: 1, textAlign: "center", fontSize: fontSize.lg, fontWeight: "800", color: colors.brandPrimary },
  filtros: { flexDirection: "row", flexWrap: "wrap", gap: spacing.xs },
  filtro: { flexGrow: 1, minHeight: 48, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.md, borderRadius: radius.pill, backgroundColor: colors.surfaceTertiary },
  filtroOn: { backgroundColor: colors.brandPrimary },
  filtroT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary },
  item: { flexDirection: "row", alignItems: "center", gap: spacing.sm, padding: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  tipo: { width: 44, height: 44, borderRadius: radius.sm, alignItems: "center", justifyContent: "center" },
  ponto: { width: 12, height: 12, borderRadius: 6 },
  redondo: { width: 48, height: 48, borderRadius: 24, alignItems: "center", justifyContent: "center", backgroundColor: colors.brandTertiary },
  vazio: { alignItems: "center", gap: spacing.xs, padding: spacing.lg, borderRadius: radius.md, backgroundColor: colors.surfaceTertiary },
  resumo: { textAlign: "center", padding: spacing.sm, borderRadius: radius.md, backgroundColor: colors.surfaceTertiary, fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
});
