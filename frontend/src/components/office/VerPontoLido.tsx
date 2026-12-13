import { useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { Arquivo, ehPdf, paginaPdf, uriDe } from "@/src/utils/paginaPdf";
import { PaginaMarcada } from "@/src/components/PaginaMarcada";

const FONTE: Record<string, string> = {
  documento: "Lugar exato onde o trecho foi achado neste documento.",
  ia: "Lugar aproximado onde a leitura viu o trecho nesta foto.",
  calibracao: "Lugar de costume deste ponto (atenção especial). Nesta versão do documento ele pode estar em outro lugar: confira.",
};

/** Mostra ao escritório o lugar da página de onde veio cada dado lido: achado no próprio documento; o lugar da calibração é só atenção especial. */
export function VerPontoLido({ arq, sug, office }: { arq: Arquivo; sug: Record<string, any>; office: string }) {
  const lidos = Object.entries(sug).filter(([, v]) => v.estado !== "nao_verificavel");
  const nLidos = lidos.length;
  const itens = lidos.filter(([, v]) => v.local);
  const [cod, setCod] = useState<string | null>(null);
  const [img, setImg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [cache, setCache] = useState<Record<number, string>>({});
  if (!itens.length) return null;

  const ver = async (c: string) => {
    if (cod === c) { setCod(null); return; }
    setCod(c); setErr(null);
    const pg = sug[c].local.pagina || 1;
    if (!ehPdf(arq)) { setImg(await uriDe(arq)); return; }
    if (cache[pg]) { setImg(cache[pg]); return; }
    setBusy(true); setImg(null);
    try { const r = await paginaPdf("/office/leitura/pagina", arq, pg, { "X-Office-Id": office }); setImg(r.imagem); setCache({ ...cache, [pg]: r.imagem }); }
    catch { setErr("Não foi possível abrir a página."); } finally { setBusy(false); }
  };
  const p = cod ? sug[cod] : null;
  return (
    <View style={s.box} testID="tools-ver-ponto">
      <Text style={s.t}>Onde cada dado foi lido</Text>
      <Text style={s.small}>Toque num ponto para ver o lugar na página.{itens.length < nLidos ? ` ${nLidos - itens.length} ponto(s) lido(s) sem lugar na página.` : ""}</Text>
      <View style={s.wrap}>{itens.map(([c, v]) => (
        <Pressable key={c} testID={`tools-ver-${c}`} accessibilityRole="button" onPress={() => ver(c)} style={[s.chip, cod === c && s.chipOn]}>
          <Text style={[s.chipT, cod === c && { color: colors.onBrandPrimary }]}>{c} · pág. {v.local.pagina || 1}</Text>
        </Pressable>
      ))}</View>
      {p ? <View style={s.det}>
        {p.ancora ? <Text style={s.trecho} testID="tools-ver-trecho">“{p.ancora}”</Text> : null}
        <Text testID="tools-ver-fonte" style={[s.small, p.local.fonte === "calibracao" && { color: colors.warning, fontWeight: "700" }]}>{FONTE[p.local.fonte] || FONTE.ia}</Text>
        {!ehPdf(arq) && (p.local.pagina || 1) > 1 ? <Text style={s.small}>A marca vale para a página {p.local.pagina}; a foto enviada pode ser outra página.</Text> : null}
        {busy ? <View style={s.carregando}><ActivityIndicator color={colors.brandPrimary} /></View>
          : img ? <PaginaMarcada testID="tools-ver-pagina" uri={img} marcas={[{ id: cod!, x: p.local.x, y: p.local.y, forte: true }]} /> : null}
        {err ? <Text style={[s.small, { color: colors.error }]}>{err}</Text> : null}
      </View> : null}
    </View>
  );
}

const s = StyleSheet.create({
  box: { gap: spacing.xs, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  t: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  small: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  wrap: { flexDirection: "row", flexWrap: "wrap", gap: spacing.xs },
  chip: { minHeight: 44, paddingHorizontal: spacing.md, borderRadius: radius.lg, borderWidth: 1, borderColor: colors.border, justifyContent: "center" },
  chipOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  chipT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  det: { gap: spacing.xs, padding: spacing.sm, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary },
  trecho: { fontSize: fontSize.sm, fontStyle: "italic", color: colors.onSurface },
  carregando: { minHeight: 160, alignItems: "center", justifyContent: "center" },
});
