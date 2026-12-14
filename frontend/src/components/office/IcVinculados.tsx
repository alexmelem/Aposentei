import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";

const COR: Record<string, string> = { ativa: colors.success, sem_procuracao: colors.error, erro: colors.warning, nao_verificada: colors.muted };
const TXT: Record<string, string> = { ativa: "Procuração ativa", sem_procuracao: "Sem procuração", erro: "Não verificada", nao_verificada: "Procuração não verificada" };

/** Clientes vinculados ao escritório no Integra Contador: cadastro (CPF/CNPJ), conferência da procuração e consultas no Serpro. */
const POR: Record<string, number> = { Consultar: 20, Emitir: 15, Declarar: 12 };
const brl = (_c: number, tipo?: string) => (tipo && POR[tipo] ? `1 crédito/${POR[tipo]}` : "crédito");

export function IcVinculados({ ativo, servicos, onConsumo, compacto }: { ativo: boolean; servicos: any[]; onConsumo?: () => void; compacto?: boolean }) {
  const [vs, setVs] = useState<any[] | null>(null);
  const [nome, setNome] = useState("");
  const [doc, setDoc] = useState("");
  const [busy, setBusy] = useState<string | null>(null);
  const [msg, setMsg] = useState("");
  const [aberto, setAberto] = useState<string | null>(null);
  const [res, setRes] = useState<Record<string, any>>({});
  const [imp, setImp] = useState(false);
  const [texto, setTexto] = useState("");
  const [srv, setSrv] = useState<string | null>(null);
  const [campos, setCampos] = useState<Record<string, string>>({});
  const [confirma, setConfirma] = useState<string | null>(null);  // consulta paga: segundo toque confirma
  const pedir = (id: string, x: any) => {
    if (x.preco_centavos && confirma !== `${id}-${x.id}`) { setConfirma(`${id}-${x.id}`); return; }
    setConfirma(null); consultar(id, x.id);
  };
  const grupos = Array.from(new Set(servicos.map((x) => x.grupo)));

  const carregar = useCallback(() => { api<any>("/office/integra-contador/vinculados").then((r) => setVs(r.vinculados || [])).catch(() => setVs([])); }, []);
  useEffect(carregar, [carregar]);

  const run = async (k: string, fn: () => Promise<void>) => {
    setBusy(k); setMsg("");
    try { await fn(); } catch (e: any) { setMsg(msgErro(e, "Não foi possível agora.")); } finally { setBusy(null); }
  };
  const incluir = () => run("novo", async () => {
    const r = await api<any>("/office/integra-contador/vinculados", { method: "POST", body: JSON.stringify({ nome, documento: doc }) });
    setVs(r.vinculados); setNome(""); setDoc("");
  });
  const remover = (id: string) => run(`rm-${id}`, async () => { setVs((await api<any>(`/office/integra-contador/vinculados/${id}`, { method: "DELETE" })).vinculados); });
  const procuracao = (id: string) => run(`pr-${id}`, async () => {
    const r = await api<any>(`/office/integra-contador/vinculados/${id}/procuracao`, { method: "POST" });
    setVs((x) => (x || []).map((v) => (v.vinc_id === id ? { ...v, procuracao: r.procuracao } : v)));
  });
  const consultar = (id: string, servico: string) => run(`c-${id}-${servico}`, async () => {
    const sv = servicos.find((x) => x.id === servico);
    const dados = Object.fromEntries((sv?.campos || []).map((c: any) => [c.id, (campos[c.id] || "").trim()]).filter((x: any) => x[1]));
    const r = await api<any>(`/office/integra-contador/vinculados/${id}/chamar`, { method: "POST", body: JSON.stringify({ servico, dados }) });
    setRes((x) => ({ ...x, [id]: { servico, creditos: r.creditos_usados, ...r.resumo } }));
    onConsumo?.();
  });
  const importar = () => run("imp", async () => {
    const r = await api<any>("/office/integra-contador/vinculados/importar", { method: "POST", body: JSON.stringify({ texto }) });
    setVs(r.vinculados); setTexto(""); setImp(false);
    setMsg(`${r.importados} cliente(s) importado(s).${r.linhas_com_erro?.length ? ` Linhas sem nome ou CPF/CNPJ válido: ${r.linhas_com_erro.join(", ")}.` : ""}`);
  });

  if (vs === null) return <ActivityIndicator color={colors.brandPrimary} />;
  if (compacto) {  // página do serviço: só clientes com procuração ativa e os serviços daquela página
    const ativos = vs.filter((v) => v.procuracao?.status === "ativa");
    if (!ativos.length) return <Text style={s.small} testID="ic-v-sem-ativos">Nenhum cliente com procuração ativa. Cadastre e verifique no cartão Integra Contador do escritório.</Text>;
  }
  const lista = compacto ? vs.filter((v) => v.procuracao?.status === "ativa") : vs;
  return (
    <View style={[s.box, compacto && { borderTopWidth: 0, paddingTop: 0 }]} testID="ic-vinculados">
      {!compacto ? <>
      <Text style={s.h}>Clientes vinculados ({vs.length})</Text>
      <Text style={s.small}>Clientes que deram procuração eletrônica ao escritório no e-CAC.</Text>
      <View style={s.form}>
        <TextInput testID="ic-v-nome" value={nome} onChangeText={setNome} placeholder="Nome do cliente" placeholderTextColor={colors.muted} style={[s.input, { flexBasis: 180 }]} />
        <TextInput testID="ic-v-doc" value={doc} onChangeText={setDoc} keyboardType="number-pad" placeholder="CPF ou CNPJ" placeholderTextColor={colors.muted} style={[s.input, { flexBasis: 150 }]} />
        <Pressable testID="ic-v-incluir" onPress={incluir} disabled={!!busy || nome.trim().length < 2 || doc.replace(/\D/g, "").length < 11} style={[s.btn, (nome.trim().length < 2 || doc.replace(/\D/g, "").length < 11) && { opacity: 0.5 }]} accessibilityRole="button">
          {busy === "novo" ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnT}>Incluir</Text>}
        </Pressable>
      </View>
      <Pressable onPress={() => setImp(!imp)} style={s.rm} testID="ic-v-importar-abrir"><Text style={s.link}>{imp ? "Fechar importação" : "Importar vários (planilha)"}</Text></Pressable>
      {imp ? (
        <View style={{ gap: spacing.xs }}>
          <Text style={s.small}>Uma linha por cliente: nome;CPF ou CNPJ. Pode colar direto da planilha.</Text>
          <TextInput testID="ic-v-importar-texto" value={texto} onChangeText={setTexto} multiline placeholder={"Padaria Sol;12.345.678/0001-95\nMaria Souza;123.456.789-09"} placeholderTextColor={colors.muted} style={[s.input, { minHeight: 110, textAlignVertical: "top", paddingTop: spacing.xs }]} />
          <Pressable testID="ic-v-importar" onPress={importar} disabled={!!busy || texto.trim().length < 5} style={[s.btn, texto.trim().length < 5 && { opacity: 0.5 }]}>
            {busy === "imp" ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnT}>Importar</Text>}
          </Pressable>
        </View>
      ) : null}
      </> : null}
      {msg ? <Text style={s.small} testID="ic-v-msg">{msg}</Text> : null}
      {lista.map((v) => {
        const st = v.procuracao?.status || "nao_verificada";
        const r = res[v.vinc_id];
        return (
          <View key={v.vinc_id} style={s.item} testID={`ic-v-${v.vinc_id}`}>
            <Pressable onPress={() => setAberto(aberto === v.vinc_id ? null : v.vinc_id)} style={s.top} accessibilityRole="button" testID={`ic-v-abrir-${v.vinc_id}`}>
              <View style={{ flex: 1 }}>
                <Text style={s.b} numberOfLines={1}>{v.nome}</Text>
                <Text style={s.small}>{v.tipo} {v.documento}</Text>
              </View>
              <Text style={[s.badge, { color: COR[st] || colors.muted, borderColor: COR[st] || colors.border }]} numberOfLines={1}>{st === "ativa" && v.procuracao?.ate ? `Ativa até ${v.procuracao.ate}` : TXT[st] || st}</Text>
            </Pressable>
            {aberto === v.vinc_id ? (
              <View style={s.acoes}>
                {v.procuracao?.mensagem && st !== "ativa" ? <Text style={s.small}>{v.procuracao.mensagem}</Text> : null}
                {!ativo ? <Text style={[s.small, { color: colors.warning }]}>As consultas ficam disponíveis quando a integração for ligada.</Text> : null}
                <View style={s.linha}>
                  <Pressable testID={`ic-v-proc-${v.vinc_id}`} onPress={() => procuracao(v.vinc_id)} disabled={!ativo || !!busy} style={[s.chip, !ativo && { opacity: 0.5 }]}>
                    {busy === `pr-${v.vinc_id}` ? <ActivityIndicator color={colors.brandPrimary} /> : <Text style={s.chipT}>Verificar procuração</Text>}
                  </Pressable>
                </View>
                {grupos.filter((g) => g !== "Procurações").map((g) => (
                  <View key={g} style={{ gap: 4 }}>
                    <Text style={s.grupo}>{g}</Text>
                    <View style={s.linha}>
                      {servicos.filter((x) => x.grupo === g).map((x) => (
                        <Pressable key={x.id} testID={`ic-v-srv-${v.vinc_id}-${x.id}`} onPress={() => (x.campos?.length ? setSrv(srv === x.id ? null : x.id) : pedir(v.vinc_id, x))}
                          disabled={!ativo || st !== "ativa" || !!busy} style={[s.chip, srv === x.id && s.chipOn, (!ativo || st !== "ativa") && { opacity: 0.5 }]}>
                          {busy === `c-${v.vinc_id}-${x.id}` ? <ActivityIndicator color={colors.brandPrimary} /> : (
                            <Text style={[s.chipT, srv === x.id && { color: colors.onBrandPrimary }]}>{confirma === `${v.vinc_id}-${x.id}` ? `Confirmar (${brl(0, x.tipo)})` : x.nome.split(": ").slice(-1)[0]}</Text>)}
                        </Pressable>
                      ))}
                    </View>
                    {servicos.filter((x) => x.grupo === g && x.id === srv).map((x) => (
                      <View key={x.id} style={s.linha}>
                        {x.campos.map((c: any) => (
                          <TextInput key={c.id} testID={`ic-v-campo-${c.id}`} value={campos[c.id] || ""} onChangeText={(t) => setCampos((o) => ({ ...o, [c.id]: t }))} placeholder={c.rotulo}
                            placeholderTextColor={colors.muted} style={[s.input, { flexBasis: 140 }]} />
                        ))}
                        <Pressable testID={`ic-v-enviar-${x.id}`} onPress={() => pedir(v.vinc_id, x)} disabled={!!busy || x.campos.some((c: any) => !(campos[c.id] || "").trim())}
                          style={[s.btn, x.campos.some((c: any) => !(campos[c.id] || "").trim()) && { opacity: 0.5 }]}>
                          <Text style={s.btnT}>{confirma === `${v.vinc_id}-${x.id}` ? `Confirmar (${brl(0, x.tipo)})` : "Enviar"}</Text>
                        </Pressable>
                      </View>
                    ))}
                  </View>
                ))}
                {r ? <Text style={[s.small, { color: r.situacao === "ok" ? colors.success : colors.warning }]} testID={`ic-v-res-${v.vinc_id}`}>
                  {r.situacao === "ok" ? (r.tem_dados ? "Consulta feita: dados recebidos." : "Consulta feita, sem dados.") : r.situacao === "sem_permissao" ? "Sem permissão: confira a procuração e o certificado." : r.situacao === "limite" ? "Muitas consultas: aguarde um pouco." : "O Serpro recusou a consulta."}
                  {r.mensagens?.length ? ` ${r.mensagens[0]}` : ""}{r.creditos ? " 1 crédito usado (vale as próximas requisições deste tipo)." : ""}</Text> : null}
                {compacto ? null : <Pressable testID={`ic-v-rm-${v.vinc_id}`} onPress={() => remover(v.vinc_id)} disabled={!!busy} style={s.rm}><Text style={[s.small, { color: colors.error, fontWeight: "700" }]}>Remover da lista</Text></Pressable>}
              </View>
            ) : null}
          </View>
        );
      })}
    </View>
  );
}

const s = StyleSheet.create({
  box: { gap: spacing.xs, paddingTop: spacing.sm, borderTopWidth: 1, borderTopColor: colors.border },
  h: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  b: { fontSize: 15, fontWeight: "700", color: colors.onSurface },
  small: { fontSize: 14, lineHeight: 20, color: colors.muted },
  form: { flexDirection: "row", flexWrap: "wrap", gap: spacing.xs },
  input: { flexGrow: 1, minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, paddingHorizontal: spacing.sm, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.background },
  btn: { minHeight: 48, paddingHorizontal: spacing.lg, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onBrandPrimary },
  item: { borderBottomWidth: 1, borderBottomColor: colors.border, paddingVertical: spacing.xs },
  top: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 48, flexWrap: "wrap" },
  badge: { fontSize: 13, fontWeight: "700", borderWidth: 1, borderRadius: radius.pill, paddingHorizontal: 10, paddingVertical: 4, maxWidth: 170 },
  acoes: { gap: spacing.xs, paddingVertical: spacing.xs },
  linha: { flexDirection: "row", flexWrap: "wrap", gap: spacing.xs },
  chip: { minHeight: 44, borderWidth: 1, borderColor: colors.brandPrimary, borderRadius: radius.pill, paddingHorizontal: 14, justifyContent: "center" },
  chipT: { fontSize: 14, fontWeight: "700", color: colors.brandPrimary },
  grupo: { fontSize: 13, fontWeight: "800", color: colors.muted, textTransform: "uppercase" },
  chipOn: { backgroundColor: colors.brandPrimary },
  link: { fontSize: 14, fontWeight: "700", color: colors.brandPrimary },
  rm: { minHeight: 44, justifyContent: "center", alignSelf: "flex-start" },
});
