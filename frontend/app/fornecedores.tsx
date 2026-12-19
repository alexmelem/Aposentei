import { useCallback, useState } from "react";
import { ActivityIndicator, Linking, Modal, Pressable, ScrollView, StyleSheet, Switch, Text, TextInput, View } from "react-native";
import { router, useFocusEffect } from "expo-router";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { API_URL, api, getToken } from "@/src/utils/api";
import { uploadForm } from "@/src/utils/upload";
import * as DocumentPicker from "expo-document-picker";
import { msgErro } from "@/src/utils/erro";

const brl = (v: number) => (v || 0).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
const num = (v: string) => Number(String(v).replace(/\./g, "").replace(",", ".")) || 0;
const isoDe = (b: string) => { const m = b.match(/^(\d{2})\/(\d{2})\/(\d{4})$/); return m ? `${m[3]}-${m[2]}-${m[1]}` : ""; };
const br = (i: string) => `${i.slice(8, 10)}/${i.slice(5, 7)}/${i.slice(0, 4)}`;
const TIPOS: [string, string][] = [["CPF", "CPF"], ["CNPJ", "CNPJ"], ["EMAIL", "E-mail"], ["PHONE", "Celular"], ["EVP", "Aleatória"]];

/** Fornecedores: cadastro com produtos e valores, pagamentos eventuais ou mensais pagos pela Conta Digital com a confirmação do dono. */
export default function Fornecedores() {
  const [d, setD] = useState<any>(null);
  const [form, setForm] = useState<any>(null);
  const [pag, setPag] = useState<any>(null);
  const [previa, setPrevia] = useState<any>(null);
  const [nota, setNota] = useState<any>(null);  // nota do fornecedor no pagamento (conferência do extrato)
  const anexar = async () => {
    const r = await DocumentPicker.getDocumentAsync({ type: ["application/pdf", "text/xml", "application/xml", "image/*"], copyToCacheDirectory: true });
    if (r.canceled || !r.assets?.[0]) return;
    const a = r.assets[0]; const arquivo = { uri: a.uri, name: a.name, mimeType: a.mimeType || "application/pdf" };
    setNota((n: any) => ({ ...n, arquivo, lendo: true, leitura: null }));
    try {  // lê a nota (XML direto; PDF ou foto com IA) e preenche o número
      const t = await getToken();
      const res = await uploadForm(`${API_URL}/api/office/fornecedores/pagamentos/${nota.pag_id}/nota/ler`, { headers: { Authorization: `Bearer ${t}` }, files: { file: arquivo } });
      const j = await res.json();
      if (!res.ok) throw new Error(JSON.stringify(j.detail || j));
      setNota((n: any) => ({ ...n, lendo: false, leitura: j, numero: j.numero || n.numero }));
    } catch (e) { setNota((n: any) => ({ ...n, lendo: false, leitura: { erro: msgErro(e, "Não consegui ler a nota. Digite o número.") } })); }
  };
  const salvarNota = async () => {
    setBusy(true); setNota((n: any) => ({ ...n, erro: null }));
    try {
      const t = await getToken();
      const r = await uploadForm(`${API_URL}/api/office/fornecedores/pagamentos/${nota.pag_id}/nota`, { headers: { Authorization: `Bearer ${t}` }, fields: { numero: nota.numero.trim() }, files: nota.arquivo ? { file: nota.arquivo } : {} });
      const j = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(JSON.stringify(j.detail || j));
      setNota(null); setMsg({ ok: true, t: "Nota do fornecedor guardada. O pagamento sai da lista de pendências da conferência." }); load();
    } catch (e) { setNota((n: any) => ({ ...n, erro: msgErro(e, "Não foi possível guardar a nota. Confira o arquivo e tente de novo.") })); }
    finally { setBusy(false); }
  };
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const load = useCallback(() => { api<any>("/office/fornecedores").then(setD).catch((e) => setD({ erro: msgErro(e) })); }, []);
  useFocusEffect(load);
  const run = async (f: () => Promise<string>) => { setBusy(true); setMsg(null); try { setMsg({ ok: true, t: await f() }); load(); } catch (e) { setMsg({ ok: false, t: msgErro(e) }); } finally { setBusy(false); } };
  const salvarForn = () => run(async () => {
    const prods = String(form.produtos || "").split("\n").map((l: string) => { const [n, v] = l.split(";"); return { nome: (n || "").trim(), valor: num(v || "0") }; }).filter((x: any) => x.nome);
    const b = { nome: form.nome, documento: form.documento || "", email: form.email || "", telefone: form.telefone || "", pix_tipo: form.pix_chave ? form.pix_tipo || "CPF" : null, pix_chave: form.pix_chave || "", produtos: prods };
    await api(`/office/fornecedores${form.forn_id ? `/${form.forn_id}` : ""}`, { method: form.forn_id ? "PUT" : "POST", body: JSON.stringify(b) });
    setForm(null); return "Fornecedor salvo.";
  });
  const salvarPag = () => run(async () => {
    const venc = isoDe(pag.venc || "");
    if (!venc) throw new Error("Informe o vencimento no formato dd/mm/aaaa.");
    await api(`/office/fornecedores/${pag.forn_id}/pagamentos`, { method: "POST", body: JSON.stringify({ descricao: pag.descricao, valor: num(pag.valor), vencimento: venc, recorrente: !!pag.recorrente, forma: pag.forma || "PIX", linha: pag.linha || "" }) });
    setPag(null); return "Pagamento lançado no Financeiro. No vencimento você recebe o aviso para confirmar.";
  });
  const pedir = (p: any) => run(async () => { setPrevia({ ...(await api<any>(`/office/fornecedores/pagamentos/${p.pag_id}/previa`, { method: "POST" })), pag_id: p.pag_id }); return ""; });
  const pagar = () => run(async () => { const r = await api<any>(`/office/fornecedores/pagamentos/${previa.pag_id}/pagar`, { method: "POST", body: JSON.stringify({ codigo: previa.codigo }) }); setPrevia(null); const c = r.comprovante_enviado ? " Comprovante enviado ao fornecedor por e-mail." : " Comprovante guardado em Pagos."; return (r.proximo ? `Pago. O próximo mês já está lançado (vence ${br(r.proximo)}).` : "Pago pela Conta Digital.") + c; });
  return (
    <View style={s.root}>
      <ScreenHeader title="Fornecedores" acao={{ texto: "Agenda", icone: "calendar-clock", onPress: () => router.push("/agenda-pagamentos" as any), testID: "forn-agenda" }} />
      <ScrollView contentContainerStyle={s.scroll} testID="fornecedores" keyboardShouldPersistTaps="handled">
        {msg?.t ? <Text style={[s.p, { color: msg.ok ? colors.success : colors.error, fontWeight: "700" }]} testID="forn-msg">{msg.t}</Text> : null}
        {!d ? <ActivityIndicator color={colors.brandPrimary} /> : d.erro ? <Text style={s.err}>{d.erro}</Text> : (<>
          <View style={s.card} testID="forn-pagamentos">
            <Text style={s.h}>Pagamentos a fazer</Text>
            {!d.pagamentos.length ? <Text style={s.p}>Nenhum pagamento pendente.</Text> : d.pagamentos.map((p: any) => (
              <View key={p.pag_id} style={s.item} testID={`forn-pag-${p.pag_id}`}>
                <View style={{ flex: 1 }}><Text style={s.t}>{p.fornecedor} · {brl(p.valor)}</Text><Text style={s.p}>{p.descricao} · vence {br(p.vencimento)} · {p.forma === "PIX" ? "Pix" : "Boleto"}{p.recorrente ? " · mensal" : ""}{p.status === "falhou" ? " · falhou, tente de novo" : ""}</Text></View>
                <Pressable testID={`forn-pagar-${p.pag_id}`} disabled={busy} onPress={() => pedir(p)} style={s.btP} accessibilityRole="button"><Text style={s.btT}>Pagar</Text></Pressable>
              </View>
            ))}
          </View>
          {d.pagos?.length ? <View style={s.card} testID="forn-pagos">
            <Text style={s.h}>Pagos e comprovantes</Text>
            {d.pagos.map((p: any) => (
              <View key={p.pag_id} style={s.item} testID={`forn-pago-${p.pag_id}`}>
                <View style={{ flex: 1 }}><Text style={s.t}>{p.fornecedor} · {brl(p.valor)}</Text><Text style={s.p}>{p.descricao} · pago {p.pago_em ? br(p.pago_em) : ""}{p.enviado ? " · comprovante enviado" : ""}</Text></View>
                <Pressable testID={`forn-nota-${p.pag_id}`} onPress={() => setNota({ pag_id: p.pag_id, numero: p.nota || "" })} style={s.chip} accessibilityRole="button"><Text style={s.chipT}>{p.nota ? `NF ${p.nota}` : "Nota"}</Text></Pressable>
                {p.nota_arquivo ? <Pressable testID={`forn-nota-ver-${p.pag_id}`} onPress={async () => Linking.openURL(`${API_URL}/api/office/fornecedores/pagamentos/${p.pag_id}/nota?token=${encodeURIComponent((await getToken()) || "")}`)} style={s.chip} accessibilityRole="button"><Text style={s.chipT}>Ver nota</Text></Pressable> : null}
                {p.comprovante_url ? <Pressable testID={`forn-comp-${p.pag_id}`} onPress={() => Linking.openURL(p.comprovante_url)} style={s.chip} accessibilityRole="button"><Text style={s.chipT}>Comprovante</Text></Pressable> : null}
                {p.comprovante_url ? <Pressable testID={`forn-comp-enviar-${p.pag_id}`} disabled={busy} onPress={() => run(async () => { await api(`/office/fornecedores/pagamentos/${p.pag_id}/comprovante/enviar`, { method: "POST" }); return "Comprovante enviado ao fornecedor por e-mail."; })} style={s.chip} accessibilityRole="button"><Text style={s.chipT}>Enviar</Text></Pressable> : null}
              </View>
            ))}
          </View> : null}
          <Pressable testID="forn-novo" onPress={() => setForm({ pix_tipo: "CPF" })} style={s.bt} accessibilityRole="button"><Text style={s.btT}>+ Cadastrar fornecedor</Text></Pressable>
          {d.fornecedores.map((f: any) => (
            <View key={f.forn_id} style={s.card} testID={`forn-${f.forn_id}`}>
              <Text style={s.h}>{f.nome}</Text>
              <Text style={s.p}>{f.documento || "sem documento"} · {f.pix_chave ? `Pix ${f.pix_chave}` : "sem Pix"}</Text>
              {f.produtos.map((x: any, i: number) => <Text key={i} style={s.p}>• {x.nome}: {brl(x.valor)}</Text>)}
              <View style={s.row}>
                <Pressable testID={`forn-lancar-${f.forn_id}`} onPress={() => setPag({ forn_id: f.forn_id, forma: f.pix_chave ? "PIX" : "BOLETO", descricao: f.produtos[0]?.nome || "", valor: f.produtos[0] ? String(f.produtos[0].valor).replace(".", ",") : "" })} style={s.chip}><Text style={s.chipT}>Lançar pagamento</Text></Pressable>
                <Pressable testID={`forn-editar-${f.forn_id}`} onPress={() => setForm({ ...f, produtos: f.produtos.map((x: any) => `${x.nome};${String(x.valor).replace(".", ",")}`).join("\n") })} style={s.chip}><Text style={s.chipT}>Editar</Text></Pressable>
              </View>
            </View>
          ))}
        </>)}
      </ScrollView>
      <Modal visible={!!form || !!pag || !!previa || !!nota} transparent animationType="fade" onRequestClose={() => { setForm(null); setPag(null); setPrevia(null); setNota(null); }}>
        <View style={s.fundo}><ScrollView contentContainerStyle={{ flexGrow: 1, justifyContent: "center" }} keyboardShouldPersistTaps="handled"><View style={s.modal}>
          {form ? (<View style={{ gap: spacing.sm }} testID="forn-form">
            <Text style={s.h}>{form.forn_id ? "Editar fornecedor" : "Novo fornecedor"}</Text>
            {[["nome", "Nome ou razão social"], ["documento", "CPF ou CNPJ"], ["email", "E-mail"], ["telefone", "Telefone"], ["pix_chave", "Chave Pix"]].map(([k, t]) => (
              <TextInput key={k} testID={`forn-${k}`} value={form[k] || ""} onChangeText={(v) => setForm({ ...form, [k]: v })} placeholder={t} placeholderTextColor={colors.muted} style={s.input} />
            ))}
            <View style={s.row}>{TIPOS.map(([k, t]) => <Pressable key={k} testID={`forn-pixtipo-${k}`} onPress={() => setForm({ ...form, pix_tipo: k })} style={[s.chip, form.pix_tipo === k && s.chipOn]}><Text style={[s.chipT, form.pix_tipo === k && s.chipTOn]}>{t}</Text></Pressable>)}</View>
            <TextInput testID="forn-produtos" value={form.produtos || ""} onChangeText={(v) => setForm({ ...form, produtos: v })} multiline placeholder={"Produtos e valores, um por linha\nEx.: Papel A4;35,90"} placeholderTextColor={colors.muted} style={[s.input, { minHeight: 90 }]} />
            <Pressable testID="forn-salvar" disabled={busy || (form.nome || "").trim().length < 2} onPress={salvarForn} style={s.bt}><Text style={s.btT}>Salvar</Text></Pressable>
            <Pressable onPress={() => setForm(null)} style={s.link}><Text style={s.linkT}>Cancelar</Text></Pressable>
          </View>) : pag ? (<View style={{ gap: spacing.sm }} testID="forn-pag-form">
            <Text style={s.h}>Lançar pagamento</Text>
            <TextInput testID="forn-pag-desc" value={pag.descricao} onChangeText={(v) => setPag({ ...pag, descricao: v })} placeholder="Descrição" placeholderTextColor={colors.muted} style={s.input} />
            <TextInput testID="forn-pag-valor" value={pag.valor} onChangeText={(v) => setPag({ ...pag, valor: v })} keyboardType="decimal-pad" placeholder="Valor (R$)" placeholderTextColor={colors.muted} style={s.input} />
            <TextInput testID="forn-pag-venc" value={pag.venc || ""} onChangeText={(v) => setPag({ ...pag, venc: v })} keyboardType="number-pad" placeholder="Vencimento (dd/mm/aaaa)" placeholderTextColor={colors.muted} style={s.input} />
            <View style={s.row}>{[["PIX", "Pix"], ["BOLETO", "Boleto"]].map(([k, t]) => <Pressable key={k} testID={`forn-pag-forma-${k}`} onPress={() => setPag({ ...pag, forma: k })} style={[s.chip, pag.forma === k && s.chipOn]}><Text style={[s.chipT, pag.forma === k && s.chipTOn]}>{t}</Text></Pressable>)}</View>
            {pag.forma === "BOLETO" ? <TextInput testID="forn-pag-linha" value={pag.linha || ""} onChangeText={(v) => setPag({ ...pag, linha: v })} keyboardType="number-pad" placeholder="Linha digitável do boleto" placeholderTextColor={colors.muted} style={s.input} /> : null}
            <View style={s.lin}><Text style={[s.p, { flex: 1 }]}>Repetir todo mês (recorrente)</Text><Switch testID="forn-pag-recorrente" value={!!pag.recorrente} onValueChange={(v) => setPag({ ...pag, recorrente: v })} /></View>
            <Pressable testID="forn-pag-salvar" disabled={busy} onPress={salvarPag} style={s.bt}><Text style={s.btT}>Lançar</Text></Pressable>
            <Pressable onPress={() => setPag(null)} style={s.link}><Text style={s.linkT}>Cancelar</Text></Pressable>
          </View>) : previa ? (<View style={{ gap: spacing.sm }} testID="forn-confirmar">
            <Text style={s.h}>Confirme o pagamento</Text>
            <Text style={s.t}>{previa.resumo}</Text>
            <Text style={[s.p, { color: colors.warning }]}>O dinheiro sai agora da Conta Digital.</Text>
            <Pressable testID="forn-confirmar-pagar" disabled={busy} onPress={pagar} style={[s.bt, { backgroundColor: colors.error }]}><Text style={s.btT}>{busy ? "Pagando…" : "Confirmar e pagar"}</Text></Pressable>
            <Pressable onPress={() => setPrevia(null)} style={s.link}><Text style={s.linkT}>Voltar</Text></Pressable>
          </View>) : nota ? (<View style={{ gap: spacing.sm }} testID="forn-nota-form">
            <Text style={s.h}>Nota fiscal do fornecedor</Text>
            <TextInput testID="forn-nota-numero" value={nota.numero} onChangeText={(v) => setNota({ ...nota, numero: v })} placeholder="Número da nota" placeholderTextColor={colors.muted} style={s.input} />
            <Pressable testID="forn-nota-anexar" onPress={anexar} style={s.chip}><Text style={s.chipT}>{nota.arquivo ? `Anexado: ${nota.arquivo.name}` : "Anexar PDF, XML ou foto: o app lê e preenche"}</Text></Pressable>
            {nota.lendo ? <ActivityIndicator color={colors.brandPrimary} /> : null}
            {nota.leitura ? <Text testID="forn-nota-leitura" style={[s.p, { color: nota.leitura.erro || nota.leitura.valor_confere === false ? colors.warning : colors.success, fontWeight: "700" }]}>
              {nota.leitura.erro || `Lido ${nota.leitura.fonte === "xml" ? "do XML" : "com IA"}: nota ${nota.leitura.numero || "?"}${nota.leitura.valor != null ? ` · ${brl(nota.leitura.valor)}` : ""}${nota.leitura.emitente ? ` · ${nota.leitura.emitente}` : ""}${nota.leitura.valor_confere === false ? ` · valor diferente do pago (${brl(nota.leitura.valor_pago)})` : ""}. Confira antes de salvar.`}
            </Text> : null}
            {nota.erro ? <Text testID="forn-nota-erro" style={[s.p, { color: colors.error, fontWeight: "700" }]}>{nota.erro}</Text> : null}
            <Pressable testID="forn-nota-salvar" disabled={busy || !nota.numero.trim()} onPress={salvarNota} style={[s.bt, !nota.numero.trim() && { opacity: 0.5 }]}><Text style={s.btT}>Salvar nota</Text></Pressable>
            <Pressable onPress={() => setNota(null)} style={s.link}><Text style={s.linkT}>Cancelar</Text></Pressable>
          </View>) : null}
        </View></ScrollView></View>
      </Modal>
    </View>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surfaceSecondary },
  scroll: { padding: spacing.md, gap: spacing.md, paddingBottom: spacing.xl },
  card: { gap: spacing.xs, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  item: { flexDirection: "row", alignItems: "center", gap: spacing.sm, paddingVertical: spacing.xs, borderTopWidth: 1, borderTopColor: colors.divider },
  h: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted },
  err: { color: colors.error, fontWeight: "700" },
  row: { flexDirection: "row", flexWrap: "wrap", gap: spacing.xs },
  lin: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 48 },
  chip: { minHeight: 44, justifyContent: "center", paddingHorizontal: spacing.sm, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  chipOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  chipT: { fontSize: fontSize.sm, color: colors.onSurface, fontWeight: "600" },
  chipTOn: { color: colors.onBrandPrimary },
  input: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, paddingHorizontal: spacing.sm, paddingVertical: spacing.xs, color: colors.onSurface, fontSize: fontSize.base, backgroundColor: colors.surface },
  bt: { minHeight: 48, justifyContent: "center", alignItems: "center", borderRadius: radius.sm, backgroundColor: colors.brandPrimary, paddingHorizontal: spacing.md },
  btP: { minHeight: 44, justifyContent: "center", paddingHorizontal: spacing.md, borderRadius: radius.sm, backgroundColor: colors.brandPrimary },
  btT: { color: colors.onBrandPrimary, fontWeight: "800" },
  link: { minHeight: 44, justifyContent: "center", alignItems: "center" },
  linkT: { color: colors.brandPrimary, fontWeight: "800" },
  fundo: { flex: 1, backgroundColor: "rgba(15,23,42,0.55)", padding: spacing.lg },
  modal: { maxWidth: 520, width: "100%", alignSelf: "center", padding: spacing.lg, borderRadius: radius.md, backgroundColor: colors.surface },
});
