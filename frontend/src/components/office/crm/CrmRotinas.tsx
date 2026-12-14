import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Pressable, Text, TextInput, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { Opcoes } from "./Folha";
import { cs } from "./estilo";

/** Rotinas que se repetem: viram tarefa todo mês no dia escolhido, para um cliente ou para toda a carteira (ou só um regime). */
export function CrmRotinas() {
  const [d, setD] = useState<any>(null);
  const [clis, setClis] = useState<any[]>([]);
  const [titulo, setTitulo] = useState("");
  const [dia, setDia] = useState("10");
  const [cat, setCat] = useState("peticao");
  const [alvo, setAlvo] = useState("todos");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => {
    api<any>("/office/crm/rotinas").then((r) => { setD(r); setErr(null); }).catch((e) => setErr(msgErro(e)));
    api<any>("/office/crm/relatorios/mensais").then((r) => setClis(r.clientes)).catch(() => {});
  }, []);
  useEffect(() => { load(); }, [load]);
  const criar = async () => {
    setBusy(true); setErr(null); setMsg(null);
    try {
      const regime = alvo.startsWith("reg:") ? alvo.slice(4) : null;
      const r = await api<any>("/office/crm/rotinas", { method: "POST", body: JSON.stringify({ titulo, dia: Number(dia), categoria: cat, client_id: alvo.startsWith("cli:") ? alvo.slice(4) : null, regime }) });
      setTitulo(""); setMsg(`Rotina criada: ${r.criadas} tarefa(s) deste mês já estão em Tarefas e prazos.`); load();
    } catch (e) { setErr(msgErro(e)); } finally { setBusy(false); }
  };
  const apagar = async (id: string) => { try { await api(`/office/crm/rotinas/${id}`, { method: "DELETE" }); load(); } catch (e) { setErr(msgErro(e)); } };
  if (!d) return err ? <Text style={cs.err}>{err}</Text> : <ActivityIndicator color={colors.brandPrimary} />;
  const diaN = Number(dia);
  return (
    <View style={{ gap: spacing.sm }} testID="crm-rotinas">
      <View style={cs.card}>
        <Text style={cs.label}>Nova rotina mensal</Text>
        <TextInput testID="crm-rotina-titulo" value={titulo} onChangeText={setTitulo} maxLength={160} style={cs.input} placeholder="Ex.: Pedir extratos bancários" placeholderTextColor={colors.muted} />
        <Text style={cs.label}>Dia do mês (1 a 28)</Text>
        <TextInput testID="crm-rotina-dia" value={dia} onChangeText={(t) => setDia(t.replace(/\D/g, "").slice(0, 2))} keyboardType="number-pad" style={[cs.input, { width: 100 }]} />
        <Text style={cs.label}>Tipo</Text>
        <Opcoes itens={Object.entries(d.categorias) as [string, string][]} valor={cat} onMudar={setCat} prefixo="crm-rotina-cat" />
        <Text style={cs.label}>Para quem</Text>
        <Opcoes itens={[["todos", "Toda a carteira"], ...d.regimes.map((r: string) => [`reg:${r}`, `Só ${r}`]), ...clis.slice(0, 30).map((c) => [`cli:${c.client_id}`, c.name])] as [string, string][]} valor={alvo} onMudar={setAlvo} prefixo="crm-rotina-alvo" />
        <PrimaryButton testID="crm-rotina-criar" title="Criar rotina" loading={busy} disabled={titulo.trim().length < 2 || !(diaN >= 1 && diaN <= 28)} onPress={criar} />
        {msg ? <Text style={[cs.p, { color: colors.success }]} testID="crm-rotina-msg">{msg}</Text> : null}
        {err ? <Text style={cs.err}>{err}</Text> : null}
      </View>
      {d.rotinas.map((r: any) => (
        <View key={r.rotina_id} style={[cs.card, cs.row]} testID={`crm-rotina-${r.rotina_id}`}>
          <MaterialCommunityIcons name="calendar-sync-outline" size={24} color={colors.brandPrimary} />
          <View style={{ flex: 1 }}>
            <Text style={cs.t}>{r.titulo}</Text>
            <Text style={cs.p}>Todo dia {r.dia} · {r.cliente_nome || (r.regime ? `clientes ${r.regime}` : "toda a carteira")}{r.responsavel_nome ? ` · ${r.responsavel_nome}` : ""}</Text>
          </View>
          <Pressable testID={`crm-rotina-apagar-${r.rotina_id}`} onPress={() => apagar(r.rotina_id)} style={cs.icone} accessibilityLabel="Apagar rotina"><MaterialCommunityIcons name="trash-can-outline" size={22} color={colors.error} /></Pressable>
        </View>
      ))}
      {!d.rotinas.length ? <Text style={cs.p}>Nenhuma rotina ainda. As obrigações fiscais já aparecem sozinhas em Obrigações do mês; use rotinas para o resto (extratos, notas, conciliação).</Text> : null}
    </View>
  );
}
