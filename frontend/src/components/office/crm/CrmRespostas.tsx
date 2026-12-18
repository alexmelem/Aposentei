import { useCallback, useEffect, useState } from "react";
import { Pressable, ScrollView, Text, TextInput, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { Folha } from "./Folha";
import { cs } from "./estilo";

export type Modelo = { categoria: string; titulo: string; texto: string };
export type Conta = { valor: string; data: string; descricao: string; atrasada: boolean };
type D = { respostas: Modelo[]; padrao: Modelo[]; espaco: string; pode_editar: boolean; conta?: Conta | null };

export const CATS: { key: string; label: string; icone: string }[] = [
  { key: "documentos", label: "Documentos", icone: "file-document-outline" },
  { key: "prazos", label: "Prazos", icone: "calendar-clock" },
  { key: "cobrancas", label: "Cobranças", icone: "cash" },
  { key: "geral", label: "Geral", icone: "chat-outline" },
];
const MARCAS: Record<string, string> = { data: "[data]", valor: "[valor]", link: "[link]", documento: "[documento]" };

/** Preenche {espaco} e, se `nome` vier, {nome}. Em cobranças, {valor} e {data} vêm da próxima conta em aberto (`conta`); no disparo
 * (`porPessoa`) ficam para o envio de cada pessoa. O que sobrar fica marcado entre colchetes para completar. */
export function preencherModelo(t: string, espaco: string, nome?: string | null, conta?: Conta | null, porPessoa = false) {
  let x = t.replace(/\{espaco\}/g, espaco);
  if (conta) x = (conta.atrasada ? x.replace(/\bvence em \{data\}/g, "venceu em {data}") : x).replace(/\{valor\}/g, conta.valor).replace(/\{data\}/g, conta.data);
  x = x.replace(/\{(data|valor|link|documento)\}/g, (m, k) => (porPessoa && (k === "data" || k === "valor") ? m : MARCAS[k]));
  if (nome === undefined || nome === null) return x;  // disparo: {nome} continua para ser trocado em cada envio
  const primeiro = nome.trim().split(/\s+/)[0] || "";
  x = primeiro ? x.replace(/\{nome\}/g, primeiro) : x.replace(/,?\s*\{nome\}\s*,?/g, " ").replace(/\s+([,.!?])/g, "$1").replace(/\s{2,}/g, " ").trim();
  return x.charAt(0).toUpperCase() + x.slice(1);
}

export function useModelos(clientId?: string | null) {
  const [d, setD] = useState<D | null>(null);
  const load = useCallback(() => api<D>(`/office/crm/respostas${clientId ? `?client_id=${encodeURIComponent(clientId)}` : ""}`).then(setD).catch(() => setD(null)), [clientId]);
  useEffect(() => { load(); }, [load]);
  return { d, load };
}

/** Linha de categorias + modelos; um toque usa o modelo. */
export function ModelosChips({ modelos, onUsar, testID, extra }: { modelos: Modelo[]; onUsar: (m: Modelo) => void; testID: string; extra?: React.ReactNode }) {
  const [cat, setCat] = useState<string>("todas");
  const lista = cat === "todas" ? modelos : modelos.filter((m) => m.categoria === cat);
  const cats = CATS.filter((c) => modelos.some((m) => m.categoria === c.key));
  return (
    <View style={{ gap: 4 }} testID={testID}>
      <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: spacing.xs, alignItems: "center" }} keyboardShouldPersistTaps="handled">
        <MaterialCommunityIcons name="lightning-bolt-outline" size={20} color={colors.warning} />
        {extra}
        {[{ key: "todas", label: "Todas", icone: "view-grid-outline" }, ...cats].map((c) => {
          const on = cat === c.key;
          return (
            <Pressable key={c.key} testID={`${testID}-cat-${c.key}`} onPress={() => setCat(c.key)} accessibilityRole="tab" accessibilityState={{ selected: on }} aria-selected={on}
              style={[cs.chip, { minHeight: 44, flexDirection: "row", alignItems: "center", gap: 4 }, on && { borderColor: colors.brandPrimary, backgroundColor: colors.brandTertiary }]}>
              <MaterialCommunityIcons name={c.icone as any} size={16} color={on ? colors.brandPrimary : colors.muted} />
              <Text style={[cs.chipT, on && { color: colors.brandPrimary, fontWeight: "700" }]}>{c.label}</Text>
            </Pressable>
          );
        })}
      </ScrollView>
      <ScrollView key={cat} horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: spacing.xs }} keyboardShouldPersistTaps="handled">
        {lista.map((m, i) => (
          <Pressable key={`${m.titulo}-${i}`} testID={`${testID}-${i}`} onPress={() => onUsar(m)} style={[cs.chip, { minHeight: 44 }]} accessibilityRole="button" accessibilityHint="Coloca o texto na mensagem">
            <Text style={cs.chipT}>{m.titulo}</Text>
          </Pressable>
        ))}
      </ScrollView>
    </View>
  );
}

/** Modelos de mensagem do WhatsApp (documentos, prazos, cobranças), editáveis pelo dono do espaço. */
export function CrmRespostas({ nome, clientId, onUsar }: { nome: string; clientId?: string | null; onUsar: (t: string) => void }) {
  const { d, load } = useModelos(clientId);
  const [editar, setEditar] = useState(false);
  const [rs, setRs] = useState<Modelo[]>([]);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  if (!d) return null;
  const faltam = d.padrao.filter((p) => !rs.some((r) => r.titulo.trim().toLowerCase() === p.titulo.toLowerCase()));
  const salvar = async () => {
    setBusy(true); setErr(null);
    try { await api("/office/crm/respostas", { method: "PUT", body: JSON.stringify({ respostas: rs.filter((r) => r.titulo.trim() && r.texto.trim()) }) }); setEditar(false); load(); }
    catch {
      const i = rs.findIndex((r) => (r.titulo.trim() || r.texto.trim()) && (r.titulo.trim().length < 2 || r.texto.trim().length < 2));
      setErr(i >= 0 ? `Confira o modelo ${i + 1}: título com 2 a 40 letras e texto com 2 a 1.000 letras.` : "Não foi possível salvar agora. Tente de novo.");
    } finally { setBusy(false); }
  };
  const mudar = (i: number, p: Partial<Modelo>) => setRs(rs.map((x, j) => (j === i ? { ...x, ...p } : x)));
  return (
    <>
      <ModelosChips testID="wa-resposta" modelos={d.respostas} onUsar={(m) => onUsar(preencherModelo(m.texto, d.espaco, nome, m.categoria === "cobrancas" ? d.conta : null))}
        extra={d.pode_editar ? (
          <Pressable testID="wa-respostas-editar" onPress={() => { setRs(d.respostas.map((r) => ({ ...r }))); setErr(null); setEditar(true); }} style={[cs.chip, { minHeight: 44 }]} accessibilityLabel="Editar modelos de mensagem">
            <MaterialCommunityIcons name="pencil-outline" size={18} color={colors.onSurface} />
          </Pressable>
        ) : null} />
      {d.conta ? <Text testID="wa-conta-aberta" style={[cs.p, { fontSize: 13 }]}>Cobranças usam a conta em aberto: {d.conta.valor}, {d.conta.atrasada ? "vencida em" : "vence em"} {d.conta.data}.</Text> : null}
      <Folha visivel={editar} titulo="Modelos de mensagem" sub="{nome} e {espaco} saem preenchidos. Nas cobranças, {valor} e {data} vêm da próxima conta em aberto do cliente no Financeiro. O que faltar fica marcado para você completar." onFechar={() => setEditar(false)} testID="wa-respostas-form">
        {rs.map((r, i) => (
          <View key={i} style={cs.card}>
            <View style={cs.row}>
              <TextInput testID={`wa-resp-titulo-${i}`} style={[cs.input, { flex: 1, minWidth: 0 }]} value={r.titulo} maxLength={40} placeholder="Título do botão" placeholderTextColor={colors.muted}
                onChangeText={(v) => mudar(i, { titulo: v })} />
              <Pressable testID={`wa-resp-remover-${i}`} onPress={() => setRs(rs.filter((_, j) => j !== i))} style={cs.icone} accessibilityLabel="Remover modelo">
                <MaterialCommunityIcons name="trash-can-outline" size={22} color={colors.error} />
              </Pressable>
            </View>
            <View style={[cs.row, { flexWrap: "wrap" }]}>
              {CATS.map((c) => {
                const on = (r.categoria || "geral") === c.key;
                return (
                  <Pressable key={c.key} testID={`wa-resp-cat-${i}-${c.key}`} onPress={() => mudar(i, { categoria: c.key })} accessibilityRole="radio" accessibilityState={{ checked: on }} aria-checked={on}
                    style={[cs.chip, { minHeight: 44 }, on && { borderColor: colors.brandPrimary, backgroundColor: colors.brandTertiary }]}>
                    <Text style={[cs.chipT, on && { color: colors.brandPrimary, fontWeight: "700" }]}>{c.label}</Text>
                  </Pressable>
                );
              })}
            </View>
            <TextInput testID={`wa-resp-texto-${i}`} style={[cs.input, { minHeight: 90, textAlignVertical: "top", paddingTop: 12 }]} multiline maxLength={1000} value={r.texto}
              onChangeText={(v) => mudar(i, { texto: v })} />
          </View>
        ))}
        {rs.length < 40 ? <PrimaryButton testID="wa-resp-nova" title="Novo modelo" variant="outline" onPress={() => setRs([...rs, { categoria: "geral", titulo: "", texto: "" }])} /> : null}
        {faltam.length ? <PrimaryButton testID="wa-resp-prontos" title={`Adicionar ${faltam.length} modelo(s) pronto(s) que faltam`} variant="outline"
          onPress={() => setRs([...rs, ...faltam.map((p) => ({ ...p }))].slice(0, 40))} /> : null}
        {err ? <Text style={cs.err}>{err}</Text> : null}
        <PrimaryButton testID="wa-resp-salvar" title="Salvar modelos" loading={busy} onPress={salvar} />
      </Folha>
    </>
  );
}
