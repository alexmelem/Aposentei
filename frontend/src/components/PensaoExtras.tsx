import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Linking, Platform, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { EnviarDoc } from "@/src/components/servico/EnviarDoc";
import { DocLampada } from "@/src/components/DocLampada";

type Arq = { doc_id: string; arquivo: string; lido: boolean; resumo: string };
type Item = { id: string; kind: string; nome: string; como: string; ok: boolean; alvo: string };
type Pedido = { prazo: string; lembrete?: boolean; passos: { t: string; d: string }[]; grupos: { titulo: string; aviso?: string; pessoa?: string; itens: Item[] }[]; faltam: number };
const erroTxt = (e: any) => { try { return String(JSON.parse(String(e?.message)).texto); } catch { return String(e?.message || "Não foi possível concluir."); } };

/** Pensão por morte: ler a certidão de óbito, passo a passo do pedido no Meu INSS com os documentos de cada dependente, e carta ao dependente. */
export function PensaoExtras({ casoId, versao, onAplicado }: { casoId: string; versao: string; onAplicado: (periodos: any) => void }) {
  const base = `/casos/${encodeURIComponent(casoId)}/pensao`;
  const [arqs, setArqs] = useState<Arq[] | null>(null);
  const [ped, setPed] = useState<Pedido | null>(null);
  const [verPed, setVerPed] = useState(false);
  const [lendo, setLendo] = useState("");
  const [aviso, setAviso] = useState("");
  const [erro, setErro] = useState("");
  const [onde, setOnde] = useState<"obito" | "pedido" | "carta">("obito");
  const [email, setEmail] = useState("");
  const [env, setEnv] = useState("");
  const carregar = useCallback(() => {
    api<{ arquivos: Arq[] }>(`${base}/obito`).then((r) => setArqs(r.arquivos)).catch(() => setArqs([]));
    api<Pedido>(`${base}/pedido`).then(setPed).catch(() => setPed(null));
  }, [base]);
  useEffect(() => { carregar(); }, [carregar, versao]);
  const ler = async (id: string) => {
    setLendo(id); setErro(""); setAviso("");
    try { const r = await api<{ resumo: string; periodos: any }>(`${base}/obito/${encodeURIComponent(id)}/ler`, { method: "POST" }); setAviso(r.resumo); onAplicado(r.periodos); }
    catch (e) { setOnde("obito"); setErro(erroTxt(e)); } finally { setLendo(""); carregar(); }
  };
  const [lendoNasc, setLendoNasc] = useState("");
  const [avisoPed, setAvisoPed] = useState({ t: "", quem: "" });
  const docPessoa = async (docId: string | undefined, it: Item, pessoa?: string) => {  // marca para a pessoa certa; certidão de nascimento já é lida
    setAvisoPed({ t: "", quem: "" }); setErro("");
    if (!docId) { carregar(); return; }
    try {
      await api(`${base}/pedido/marcar`, { method: "POST", body: JSON.stringify({ doc_id: docId, alvo: it.alvo }) });
      if (it.id === "nascimento" && pessoa) {
        setLendoNasc(it.alvo);
        const r = await api<{ resumo: string; periodos: any }>(`${base}/nascimento/${encodeURIComponent(docId)}/ler`, { method: "POST", body: JSON.stringify({ pessoa }) });
        setAvisoPed({ t: r.resumo, quem: pessoa }); onAplicado(r.periodos);
      }
    } catch (e) { setOnde("pedido"); setErro(erroTxt(e)); } finally { setLendoNasc(""); carregar(); }
  };
  const enviar = async () => {
    const antes = env; setEnv("..."); setErro("");
    try { const r = await api<{ enviado_para: string }>(`${base}/enviar`, { method: "POST", body: JSON.stringify({ email: email.trim() }) }); setEnv(`Carta enviada para ${r.enviado_para}.`); }
    catch (e) { setEnv(antes === "..." ? "" : antes); setOnde("carta"); setErro(erroTxt(e)); }
  };
  const whats = async () => {
    setErro("");
    const w = Platform.OS === "web" ? (globalThis as any).open("", "_blank") : null;  // abre a aba antes da espera, para o bloqueador de pop-up não barrar
    try {
      const r = await api<{ texto: string; fone: string }>(`${base}/whatsapp`, { method: "POST" });
      const u = `https://wa.me/${r.fone}?text=${encodeURIComponent(r.texto)}`;
      if (w) w.location.href = u; else if (Platform.OS === "web") (globalThis as any).open(u, "_blank"); else await Linking.openURL(u);
    } catch (e) { w?.close(); setOnde("carta"); setErro(erroTxt(e)); }
  };

  return (
    <View style={{ gap: spacing.sm }} testID="pen-extras">
      <View style={s.slot} testID="pen-obito">
        <Text style={s.lab}>Certidão de óbito: preencher sozinho</Text>
        <DocLampada kind="certidao_obito" nome="Certidão de óbito" testID="pen-obito-lamp" />
        <Text style={s.p} testID="pen-obito-credito">A leitura usa o saldo de leituras (1 crédito cobre várias leituras) (o mesmo arquivo não cobra de novo). Preenche só o que está vazio: data do óbito, nome, nascimento e sexo do instituidor, cônjuge e filhos citados.</Text>
        {(arqs || []).map((a) => (
          <View key={a.doc_id} style={s.arq} testID={`pen-obito-arq-${a.doc_id}`}>
            <MaterialCommunityIcons name={a.lido ? "check-circle" : "file-outline"} size={20} color={a.lido ? colors.success : colors.muted} />
            <View style={{ flex: 1 }}><Text style={[s.p, { color: colors.onSurface }]} numberOfLines={1}>{a.arquivo}</Text>{a.resumo && a.resumo !== aviso ? <Text style={s.p}>{a.resumo}</Text> : null}</View>
            <Pressable onPress={() => ler(a.doc_id)} disabled={!!lendo} style={s.bt2} testID={`pen-obito-ler-${a.doc_id}`} accessibilityRole="button">
              {lendo === a.doc_id ? <ActivityIndicator color={colors.brandPrimary} /> : <Text style={s.bt2T}>{a.lido ? "Aplicar de novo" : "Ler · 1 crédito"}</Text>}
            </Pressable>
          </View>
        ))}
        <EnviarDoc kind="certidao_obito" caso={casoId} onSent={(r) => { if (r?.doc_id) ler(r.doc_id); else carregar(); }} testID="pen-obito-enviar" />
        {aviso ? <Text style={s.ok} testID="pen-obito-aviso">{aviso}</Text> : null}
        {erro && onde === "obito" ? <Text style={s.erro} testID="pen-erro">{erro}</Text> : null}
      </View>

      <Pressable onPress={() => setVerPed(!verPed)} style={s.cab} testID="pen-pedido-abrir" accessibilityRole="button" accessibilityState={{ expanded: verPed }}>
        <MaterialCommunityIcons name="format-list-numbered" size={20} color={colors.brandPrimary} />
        <Text style={[s.lab, { flex: 1 }]}>Pedido no Meu INSS: passo a passo e documentos</Text>
        {ped ? <Text style={[s.tag, ped.faltam ? { color: colors.warning } : null]}>{ped.faltam ? `faltam ${ped.faltam}` : "✓ completo"}</Text> : null}
        <MaterialCommunityIcons name={verPed ? "chevron-up" : "chevron-down"} size={22} color={colors.onSurface} />
      </Pressable>
      {verPed && ped ? (
        <View style={s.slot} testID="pen-pedido">
          {ped.prazo ? <Text style={[s.p, s.prazo]} testID="pen-pedido-prazo">⏱ {ped.prazo}{ped.lembrete ? " O fim do prazo está no Calendário e o escritório recebe e-mail 7 e 2 dias antes." : ""}</Text> : <Text style={s.p}>Informe a data do óbito para ver o prazo do pedido.</Text>}
          {ped.passos.map((p, i) => (
            <View key={p.t} style={s.passo} testID={`pen-passo-${i}`}>
              <Text style={s.num}>{i + 1}</Text>
              <View style={{ flex: 1 }}><Text style={[s.p, { color: colors.onSurface, fontWeight: "800" }]}>{p.t}</Text><Text style={s.p}>{p.d}</Text></View>
            </View>
          ))}
          {erro && onde === "pedido" ? <Text style={s.erro} testID="pen-erro">{erro}</Text> : null}
          {ped.grupos.map((g, gi) => (
            <View key={g.titulo + gi} style={s.grupo} testID={`pen-grupo-${gi}`}>
              <Text style={s.lab}>{g.titulo}</Text>
              {g.aviso ? <Text style={[s.p, { color: colors.error }]}>{g.aviso}</Text> : null}
              {avisoPed.t && avisoPed.quem === g.pessoa ? <Text style={s.ok} testID="pen-pedido-aviso">{avisoPed.t}</Text> : null}
              {g.itens.map((it) => (
                <View key={it.id} style={{ gap: 4 }} testID={`pen-doc-${gi}-${it.id}`}>
                  <View style={s.docLin}>
                    <MaterialCommunityIcons name={it.ok ? "check-circle" : "circle-outline"} size={18} color={it.ok ? colors.success : colors.warning} />
                    <View style={{ flex: 1 }}><Text style={[s.p, { color: colors.onSurface, fontWeight: "700" }]}>{it.nome}</Text><Text style={s.p}>{it.como}</Text></View>
                  </View>
                  {!it.ok && it.id === "nascimento" ? <Text style={s.p}>Ao enviar, a certidão é lida e o nascimento entra sozinho (1 leitura do saldo).</Text> : null}
                  {lendoNasc === it.alvo ? <ActivityIndicator color={colors.brandPrimary} /> : !it.ok ? <EnviarDoc kind={it.kind} caso={casoId} onSent={(r) => docPessoa(r?.doc_id, it, g.pessoa)} testID={`pen-doc-enviar-${gi}-${it.id}`} /> : null}
                </View>
              ))}
            </View>
          ))}
        </View>
      ) : null}

      <View style={s.slot} testID="pen-carta">
        <Text style={s.lab}>Carta ao dependente</Text>
        <Text style={s.p}>Resumo da pensão (valor, cota e duração de cada um) com o link do PDF, que vale 30 dias.</Text>
        <TextInput value={email} onChangeText={setEmail} placeholder="E-mail (vazio = e-mail do cliente)" placeholderTextColor={colors.muted} keyboardType="email-address" autoCapitalize="none" style={s.in} testID="pen-carta-email" />
        <View style={s.btns}>
          <Pressable onPress={enviar} disabled={env === "..."} style={[s.bt, { backgroundColor: colors.brandPrimary }]} testID="pen-carta-email-enviar" accessibilityRole="button">
            {env === "..." ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={[s.btT, { color: colors.onBrandPrimary }]}>Enviar por e-mail</Text>}
          </Pressable>
          <Pressable onPress={whats} style={[s.bt, { backgroundColor: "#25D366" }]} testID="pen-carta-whatsapp" accessibilityRole="button">
            <Text style={[s.btT, { color: "#0B2E13" }]}>WhatsApp</Text>
          </Pressable>
        </View>
        {env && env !== "..." ? <Text style={s.ok} testID="pen-carta-ok">{env}</Text> : null}
        {erro && onde === "carta" ? <Text style={s.erro} testID="pen-erro">{erro}</Text> : null}
      </View>
    </View>
  );
}

const s = StyleSheet.create({
  slot: { gap: spacing.xs, padding: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  cab: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 48, paddingHorizontal: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  lab: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: 13, color: colors.muted, lineHeight: 18 },
  tag: { fontSize: 12, fontWeight: "800", color: colors.success },
  arq: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 44, padding: spacing.xs, borderRadius: radius.sm, backgroundColor: colors.surfaceSecondary },
  bt2: { minHeight: 44, minWidth: 88, justifyContent: "center", alignItems: "center", paddingHorizontal: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandPrimary },
  bt2T: { fontSize: 13, fontWeight: "800", color: colors.brandPrimary },
  ok: { fontSize: 13, fontWeight: "700", color: colors.onSurface, padding: spacing.sm, borderRadius: radius.sm, backgroundColor: colors.brandTertiary },
  erro: { fontSize: 13, fontWeight: "700", color: colors.error },
  prazo: { padding: spacing.sm, borderRadius: radius.sm, backgroundColor: colors.warningContainer, color: colors.onSurface },
  passo: { flexDirection: "row", gap: spacing.sm, alignItems: "flex-start" },
  num: { width: 24, height: 24, borderRadius: 12, textAlign: "center", lineHeight: 24, fontSize: 13, fontWeight: "900", color: colors.onBrandPrimary, backgroundColor: colors.brandPrimary, overflow: "hidden" },
  grupo: { gap: spacing.xs, padding: spacing.sm, borderRadius: radius.sm, backgroundColor: colors.surfaceSecondary },
  docLin: { flexDirection: "row", gap: spacing.sm, alignItems: "flex-start" },
  in: { minHeight: 44, borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.md, color: colors.onSurface, backgroundColor: colors.surface },
  btns: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  bt: { flexGrow: 1, minHeight: 44, minWidth: 140, justifyContent: "center", alignItems: "center", paddingHorizontal: spacing.md, borderRadius: radius.md },
  btT: { fontSize: fontSize.sm, fontWeight: "800" },
});
