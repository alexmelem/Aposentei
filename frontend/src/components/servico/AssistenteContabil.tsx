import { useEffect, useRef, useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

type Sug = { id: string; nivel: "erro" | "alerta" | "dica"; texto: string; campo?: string; linha?: number | null; sugestao?: string | null; fonte?: string; rotulo?: string };
type Props = {
  slug: string; caseId?: string; clienteId?: string; dados: Record<string, string>; linhas: Record<string, string>[]; temTabela: boolean;
  onPreencher: (r: { dados: Record<string, string>; linhas: Record<string, string>[] }) => void;
  onAplicar: (campo: string, valor: string, linha?: number | null) => void; testID?: string;
};
const NIV = { erro: { icon: "close-circle", cor: colors.error, t: "Provável erro" }, alerta: { icon: "alert", cor: colors.warning, t: "Confira" }, dica: { icon: "lightbulb-on-outline", cor: colors.brandPrimary, t: "Dica" } } as const;
const chave = (x: Sug) => `${x.campo}|${x.linha ?? ""}|${x.texto}`;

/** Assistente do contador: preenche com a ficha, os documentos e o último serviço do cliente, e antecipa erros enquanto ele digita. Tudo é sugestão. */
export function AssistenteContabil({ slug, caseId, clienteId, dados, linhas, temTabela, onPreencher, onAplicar, testID = "assist" }: Props) {
  const [sug, setSug] = useState<Sug[]>([]);
  const [ign, setIgn] = useState<string[]>([]);
  const [info, setInfo] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [rev, setRev] = useState(false);
  const feito = useRef("");
  const alvo = caseId || clienteId ? { case_id: caseId || null, client_id: clienteId || null } : null;

  const preencher = async () => {
    if (!alvo) return;
    setBusy(true);
    try {
      const r = await api<any>(`/office/motores/${slug}/assistente/preencher`, { method: "POST", body: JSON.stringify(alvo) });
      const n = Object.keys(r.dados || {}).length + (r.linhas?.length || 0);
      onPreencher({ dados: r.dados || {}, linhas: r.linhas || [] });
      const fontes = Array.from(new Set(Object.values(r.origem || {}).concat(r.linhas_origem ? [r.linhas_origem] : []))).join(", ");
      setInfo(n ? `Completado o que estava vazio com ${fontes}${r.historico_em ? ` (último serviço em ${r.historico_em})` : ""}. Tudo continua editável.` : "Nada novo para completar com a ficha deste cliente. Envie documentos acima ou preencha à mão.");
    } catch { setInfo("Não foi possível buscar a ficha do cliente agora. Preencha à mão."); } finally { setBusy(false); }
  };
  useEffect(() => {  // automático: uma vez por cliente/caso
    const k = `${slug}:${caseId || ""}:${clienteId || ""}`;
    if (alvo && feito.current !== k) { feito.current = k; preencher(); }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [slug, caseId, clienteId]);

  useEffect(() => {  // revisão enquanto preenche (espera parar de digitar)
    const vazio = !Object.values(dados).some((v) => String(v ?? "").trim()) && !linhas.some((l) => Object.values(l).some((v) => String(v ?? "").trim()));
    if (vazio) { setSug([]); return; }
    const t = setTimeout(async () => {
      setRev(true);
      try {
        const r = await api<any>(`/office/motores/${slug}/assistente/revisar`, { method: "POST", body: JSON.stringify({ ...(alvo || {}), dados: { ...dados, ...(temTabela ? { linhas } : {}) } }) });
        setSug(r.sugestoes || []);
      } catch (e: any) {  // a revisão é só ajuda: sem ela, o formulário segue normal
        if (String(e?.message || "").includes("cliente_nao_encontrado")) setInfo("Cliente não encontrado neste escritório: a conferência automática está desligada. Escolha o caso acima.");
      } finally { setRev(false); }
    }, 700);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [JSON.stringify(dados), JSON.stringify(linhas), slug, caseId, clienteId]);

  const vis = sug.filter((x) => !ign.includes(chave(x)));
  const nErro = vis.filter((x) => x.nivel === "erro").length;
  return (
    <View style={s.box} testID={testID}>
      <View style={s.head}>
        <MaterialCommunityIcons name="robot-happy-outline" size={24} color={colors.brandPrimary} />
        <View style={{ flex: 1 }}>
          <Text style={s.h}>Assistente de preenchimento</Text>
          <Text style={s.small}>{vis.length ? `${vis.length} sugestão(ões)${nErro ? ` · ${nErro} provável(is) erro(s)` : ""}` : rev ? "Conferindo…" : "Nenhum ponto a conferir até agora."}</Text>
        </View>
        {rev ? <ActivityIndicator color={colors.brandPrimary} /> : null}
      </View>
      {alvo ? (
        <Pressable testID={`${testID}-preencher`} onPress={preencher} disabled={busy} style={[s.btn, busy && { opacity: 0.6 }]} accessibilityRole="button">
          {busy ? <ActivityIndicator color={colors.brandPrimary} /> : <MaterialCommunityIcons name="account-arrow-right-outline" size={22} color={colors.brandPrimary} />}
          <Text style={s.btnT}>Completar com a ficha do cliente</Text>
        </Pressable>
      ) : <Text style={s.small} testID={`${testID}-sem-cliente`}>Escolha o cliente ou caso acima para o app completar com a ficha, os documentos e o último serviço dele.</Text>}
      {info ? <Text style={s.small} testID={`${testID}-info`}>{info}</Text> : null}
      {vis.slice(0, 30).map((x) => {
        const n = NIV[x.nivel] || NIV.dica;
        return (
          <View key={x.id} style={[s.item, { borderLeftColor: n.cor }]} testID={`${testID}-sug-${x.nivel}`}>
            <View style={s.itemTop}>
              <MaterialCommunityIcons name={n.icon as any} size={20} color={n.cor} />
              <Text style={[s.tag, { color: n.cor }]}>{n.t}{x.rotulo ? ` · ${x.rotulo}` : ""}{x.linha != null ? ` · linha ${x.linha + 1}` : ""}</Text>
            </View>
            <Text style={s.txt}>{x.texto}</Text>
            <View style={s.acoes}>
              {x.sugestao && x.campo ? (
                <Pressable testID={`${testID}-aplicar`} onPress={() => onAplicar(x.campo!, String(x.sugestao), x.linha)} style={s.ap} accessibilityRole="button">
                  <Text style={s.apT} numberOfLines={2}>Usar {x.sugestao}{x.fonte ? ` (${x.fonte})` : ""}</Text>
                </Pressable>
              ) : null}
              <Pressable testID={`${testID}-ignorar`} onPress={() => setIgn((l) => [...l, chave(x)])} style={s.ig} accessibilityRole="button"><Text style={s.igT}>Manter o meu</Text></Pressable>
            </View>
          </View>
        );
      })}
      {vis.length ? <Text style={s.small}>São sugestões: você decide. O cálculo sai com os valores que estiverem nos campos.</Text> : null}
    </View>
  );
}

const s = StyleSheet.create({
  box: { gap: spacing.md, padding: spacing.md + 4, borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandPrimary, backgroundColor: colors.surface },
  head: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  h: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  small: { fontSize: fontSize.sm, lineHeight: 24, color: colors.muted },
  btn: { minHeight: 48, flexDirection: "row", gap: spacing.xs, alignItems: "center", justifyContent: "center", borderRadius: radius.sm, borderWidth: 1, borderColor: colors.brandPrimary, paddingHorizontal: spacing.md, paddingVertical: spacing.xs },
  btnT: { flexShrink: 1, textAlign: "center", fontSize: fontSize.base, lineHeight: 24, fontWeight: "700", color: colors.brandPrimary },
  item: { gap: spacing.xs, padding: spacing.md, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border, borderLeftWidth: 4, backgroundColor: colors.surfaceSecondary },
  itemTop: { flexDirection: "row", alignItems: "center", gap: spacing.xs },
  tag: { fontSize: fontSize.sm, fontWeight: "800", flex: 1 },
  txt: { fontSize: fontSize.sm, lineHeight: 24, color: colors.onSurface },
  acoes: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm, marginTop: 4 },
  ap: { minHeight: 44, maxWidth: "100%", paddingHorizontal: spacing.sm, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, justifyContent: "center" },
  apT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onBrandPrimary },
  ig: { minHeight: 44, paddingHorizontal: spacing.sm, justifyContent: "center" },
  igT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.muted, textDecorationLine: "underline" },
});
