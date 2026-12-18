import { useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { EnviarDoc } from "@/src/components/servico/EnviarDoc";
import { Dica } from "@/src/components/ui/Dica";

type Per = { pid: string; inicio: string; fim: string; empresa: string };
type PreviaPer = { lidos: number; novos: Per[]; ja_incluidos: number; nascimento: string };
type PreviaSal = { total: number; de: string; ate: string; vinculos: string[]; amostra: { competencia: string; valor: number; empresa: string }[] };
const erroTxt = (e: any) => { try { return String(JSON.parse(String(e?.message)).texto); } catch { return String(e?.message || "Não foi possível ler o CNIS."); } };
const br = (x: string) => x.split("-").reverse().join("/");

/** Anexar o CNIS na própria tela e conferir o que foi lido antes de gravar (períodos ou salários). */
export function CnisAnexo({ casoId, alvo, onAplicado, aplicarSalarios }: {
  casoId: string; alvo: "periodos" | "salarios"; onAplicado: (dados: any) => void; aplicarSalarios?: () => void;
}) {
  const base = `/casos/${encodeURIComponent(casoId)}/${alvo}`;
  const [per, setPer] = useState<PreviaPer | null>(null);
  const [sal, setSal] = useState<PreviaSal | null>(null);
  const [marc, setMarc] = useState<Set<string>>(new Set());
  const [busy, setBusy] = useState(false);
  const [usarNasc, setUsarNasc] = useState(true);
  const [erro, setErro] = useState("");
  const tid = `cnis-${alvo}`;

  const previa = async () => {
    setBusy(true); setErro("");
    try {
      if (alvo === "periodos") {
        const x = await api<PreviaPer>(`${base}/previa-cnis`);
        setPer(x); setMarc(new Set(x.novos.map((p) => p.pid)));
        if (!x.lidos) setErro("Nenhum CNIS lido neste caso ainda. Anexe o PDF do Meu INSS acima.");
      } else {
        const x = await api<PreviaSal>(`${base}/previa-cnis`);
        setSal(x);
        if (!x.total) setErro("Nenhum salário lido do CNIS ainda. Anexe o PDF do Meu INSS acima.");
      }
    } catch (e) { setErro(erroTxt(e)); } finally { setBusy(false); }
  };
  const incluir = async () => {
    setBusy(true); setErro("");
    try { onAplicado(await api(`${base}/incluir-cnis`, { method: "POST", body: JSON.stringify({ pids: [...marc], usar_nascimento: usarNasc && !!per?.nascimento }) })); setPer(null); }
    catch (e) { setErro(erroTxt(e)); } finally { setBusy(false); }
  };
  const alternar = (pid: string) => setMarc((m) => { const n = new Set(m); if (n.has(pid)) n.delete(pid); else n.add(pid); return n; });

  return (
    <View style={s.card} testID={tid}>
      <Text style={s.h}>Anexar o CNIS e preencher</Text>
      <Dica termos={["CNIS", "NIT", "Leitura de documento"]} testID={`${tid}-gl`} />
      <Text style={s.p}>Envie o extrato do CNIS (PDF do Meu INSS ou foto). O app lê e mostra o que encontrou para você conferir antes de gravar.</Text>
      <EnviarDoc kind="cnis" caso={casoId} onSent={(r) => { if (!r || r.lido) previa(); }} testID={`${tid}-anexar`} />
      <Pressable onPress={previa} style={s.bt2} testID={`${tid}-previa`} accessibilityRole="button">
        <Text style={s.bt2T}>Conferir o CNIS já enviado</Text>
      </Pressable>
      {busy ? <ActivityIndicator color={colors.brandPrimary} /> : null}
      {erro ? <Text style={s.erro}>{erro}</Text> : null}
      {per && per.lidos ? (
        <View style={s.lista} testID={`${tid}-lista`}>
          <Text style={s.lab}>{per.lidos} vínculos lidos · {per.ja_incluidos} já estão nos períodos · {per.novos.length} novos</Text>
          {per.novos.map((p, i) => (
            <Pressable key={p.pid} onPress={() => alternar(p.pid)} style={s.item} testID={`${tid}-item-${i + 1}`} accessibilityRole="checkbox" accessibilityState={{ checked: marc.has(p.pid) }} aria-checked={marc.has(p.pid)}>
              <Text style={[s.box, marc.has(p.pid) && s.boxOn]}>{marc.has(p.pid) ? "✓" : ""}</Text>
              <Text style={[s.p, { flex: 1, color: colors.onSurface }]}>{p.empresa || "Vínculo"} · {br(p.inicio)} a {br(p.fim)}</Text>
            </Pressable>
          ))}
          {per.nascimento ? (
            <Pressable onPress={() => setUsarNasc(!usarNasc)} style={s.item} testID={`${tid}-nascimento`} accessibilityRole="checkbox" accessibilityState={{ checked: usarNasc }} aria-checked={usarNasc}>
              <Text style={[s.box, usarNasc && s.boxOn]}>{usarNasc ? "✓" : ""}</Text>
              <Text style={[s.p, { flex: 1, color: colors.onSurface }]}>Data de nascimento lida no CNIS: {br(per.nascimento)}</Text>
            </Pressable>
          ) : null}
          {per.novos.length || per.nascimento ? (
            <Pressable onPress={incluir} disabled={(!marc.size && !(usarNasc && per.nascimento)) || busy} style={[s.bt, !marc.size && !(usarNasc && per.nascimento) && { opacity: 0.5 }]} testID={`${tid}-incluir`} accessibilityRole="button">
              <Text style={s.btT}>{marc.size ? `Incluir ${marc.size} vínculo(s) conferido(s)` : "Gravar a data de nascimento"}</Text>
            </Pressable>
          ) : <Text style={s.p}>Todos os vínculos do CNIS já estão nos períodos.</Text>}
        </View>
      ) : null}
      {sal && sal.total ? (
        <View style={s.lista} testID={`${tid}-lista`}>
          <Text style={s.lab}>{sal.total} salários lidos, de {sal.de} a {sal.ate}</Text>
          <Text style={s.p}>Vínculos: {sal.vinculos.join("; ")}</Text>
          <Text style={s.p}>Valores anteriores a 07/1994 aparecem na moeda da época, como no CNIS (a média usa só a partir de 07/1994).</Text>
          {sal.amostra.map((x, i) => <Text key={`${x.competencia}-${i}`} style={s.p}>{x.competencia} · {x.valor.toLocaleString("pt-BR", { style: "currency", currency: "BRL" })} · {x.empresa}</Text>)}
          <Pressable onPress={() => { aplicarSalarios?.(); setSal(null); }} style={s.bt} testID={`${tid}-incluir`} accessibilityRole="button">
            <Text style={s.btT}>Trazer estes salários (os lançados à mão ficam)</Text>
          </Pressable>
        </View>
      ) : null}
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  h: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted },
  lab: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  lista: { gap: spacing.xs, padding: spacing.sm, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary },
  item: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 44 },
  box: { width: 24, height: 24, borderRadius: 4, borderWidth: 2, borderColor: colors.brandPrimary, textAlign: "center", fontWeight: "800", color: colors.onBrandPrimary, overflow: "hidden" },
  boxOn: { backgroundColor: colors.brandPrimary },
  bt: { minHeight: 48, justifyContent: "center", alignItems: "center", borderRadius: radius.md, backgroundColor: colors.brandPrimary, paddingHorizontal: spacing.md },
  btT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onBrandPrimary, textAlign: "center" },
  bt2: { minHeight: 44, justifyContent: "center", alignItems: "center", borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandPrimary },
  bt2T: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary },
  erro: { fontSize: fontSize.sm, fontWeight: "700", color: colors.error },
});
