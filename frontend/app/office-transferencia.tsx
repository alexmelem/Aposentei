import { useCallback, useState } from "react";
import { ActivityIndicator, Linking, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { useFocusEffect } from "expo-router";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api, API_URL, getToken } from "@/src/utils/api";
import { PecaEditor } from "@/src/components/pecas/PecaEditor";
import { SoProfissional } from "@/src/components/office/SoProfissional";

/** Escritório de advocacia: abre o caso do cliente pelo código de 6 dígitos e vê só o que o titular marcou. */
function OfficeTransferencia() {
  const [cod, setCod] = useState("");
  const [lista, setLista] = useState<any[] | null>(null);
  const [aberto, setAberto] = useState<any>(null);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const [dev, setDev] = useState({ titulo: "", texto: "" });
  const [editPeca, setEditPeca] = useState<string | null>(null);
  const load = useCallback(() => { api<any[]>("/office/transferencias").then(setLista).catch(() => setLista([])); }, []);
  useFocusEffect(load);
  const err = (m: string) => ({ codigo_invalido: "Código inválido, expirado ou já usado.", tentativas_excessivas: "Muitas tentativas. Aguarde 15 minutos.", so_escritorio_de_advocacia: "Só um espaço de escritório de advocacia abre casos por código.", acesso_revogado: "O cliente cancelou este acesso." } as any)[m] || "Não foi possível agora.";
  const resgatar = async () => {
    setMsg(null);
    try { await api("/office/transferencias/resgatar", { method: "POST", body: JSON.stringify({ codigo: cod }) }); setCod(""); setMsg({ ok: true, t: "Caso aberto no seu espaço." }); load(); }
    catch (e: any) { setMsg({ ok: false, t: err(String(e?.message)) }); }
  };
  const abrir = async (id: string) => { setMsg(null); try { setAberto(await api(`/office/transferencias/${id}`)); } catch (e: any) { setAberto(null); setMsg({ ok: false, t: err(String(e?.message)) }); load(); } };
  const baixar = async (path: string) => Linking.openURL(`${API_URL}/api${path}?token=${encodeURIComponent((await getToken()) || "")}`);
  const devolver = async () => {
    try { await api(`/office/transferencias/${aberto.transf_id}/devolutiva`, { method: "POST", body: JSON.stringify(dev) }); setDev({ titulo: "", texto: "" }); setMsg({ ok: true, t: "Devolutiva enviada ao aplicativo do cliente." }); }
    catch (e: any) { setMsg({ ok: false, t: err(String(e?.message)) }); }
  };
  return (
    <View style={s.root}>
      <ScreenHeader title="Abrir caso por código" />
      <ScrollView contentContainerStyle={s.scroll} keyboardShouldPersistTaps="handled">
        <Text style={s.lead}>O cliente gera o código no aplicativo e escolhe o que você vai ver.</Text>
        <TextInput testID="transf-codigo" value={cod} onChangeText={(v) => setCod(v.replace(/\D/g, "").slice(0, 6))} keyboardType="number-pad" placeholder="000000" placeholderTextColor={colors.muted} style={s.input} maxLength={6} />
        <Pressable testID="transf-abrir" disabled={cod.length !== 6} onPress={resgatar} style={[s.btn, cod.length !== 6 && { opacity: 0.5 }]} accessibilityRole="button"><Text style={s.btnT}>Abrir caso</Text></Pressable>
        {msg ? <Text style={[s.lead, { color: msg.ok ? colors.success : colors.error }]} testID="transf-msg">{msg.t}</Text> : null}
        <Text style={s.h2}>Casos recebidos</Text>
        {lista === null ? <ActivityIndicator color={colors.brandPrimary} /> : !lista.length ? <Text style={s.small}>Nenhum caso recebido.</Text> : lista.map((t) => (
          <Pressable key={t.transf_id} testID={`transf-item-${t.transf_id}`} onPress={() => abrir(t.transf_id)} style={s.card} accessibilityRole="button">
            <Text style={s.t}>{t.titular || "Acesso cancelado pelo cliente"}</Text>
            <Text style={s.small}>{t.itens_nomes.join(", ")} · {t.status === "vinculada" ? "ativo" : "encerrado"}</Text>
          </Pressable>
        ))}
        {aberto ? (
          <View style={s.card} testID="transf-aberto">
            <Text style={s.h2}>{aberto.titular}</Text>
            {aberto.relatorio ? (<>
              <Text style={s.t}>Relatório do caso</Text>
              {aberto.relatorio.motor.map((m: any) => (
                <Pressable key={m.motor_id} testID={`transf-pdf-${m.motor_id}`} onPress={() => baixar(`/office/transferencias/${aberto.transf_id}/relatorio/${m.motor_id}/pdf`)} style={s.link}>
                  <Text style={s.linkT}>Conferência regra por regra ({m.contagem.comprovado} comprovados, {m.contagem.divergente} divergentes, {m.contagem.ausente} pendentes)</Text>
                </Pressable>
              ))}
              {(aberto.relatorio.resultados || []).map((r: any) => (
                <Pressable key={r.rid} testID={`transf-res-${r.rid}`} onPress={() => baixar(`/office/transferencias/${aberto.transf_id}/resultado/${r.rid}/pdf`)} style={s.link}>
                  <Text style={s.linkT}>{r.nome}{r.em ? ` · ${new Date(r.em).toLocaleDateString("pt-BR")}` : ""} (PDF)</Text>
                </Pressable>
              ))}
              {!aberto.relatorio.motor.length && !(aberto.relatorio.resultados || []).length ? <Text style={s.small}>O cliente ainda não tem relatório.</Text> : null}
            </>) : null}
            {aberto.pecas?.length ? (<>
              <Text style={s.t}>Minutas do cliente</Text>
              {aberto.pecas.map((p: any) => (
                <View key={p.peca_id} style={{ gap: 4 }}>
                  <Text style={s.small}>{p.titulo} · versão {p.versao}{p.final ? " · final" : ""}</Text>
                  {!p.final ? <Pressable testID={`transf-revisar-${p.peca_id}`} onPress={() => setEditPeca(editPeca === p.peca_id ? null : p.peca_id)} style={s.link}><Text style={s.linkT}>{editPeca === p.peca_id ? "Fechar" : "Revisar e devolver ao cliente"}</Text></Pressable> : null}
                  {editPeca === p.peca_id ? <PecaEditor peca={p} transfId={aberto.transf_id} onDone={(m) => { setEditPeca(null); setMsg({ ok: true, t: m }); abrir(aberto.transf_id); }} testID="transf-editor" /> : null}
                </View>
              ))}
            </>) : null}
            {aberto.documentos ? (<>
              <Text style={s.t}>Documentos enviados</Text>
              {aberto.documentos.map((d: any) => (
                <Pressable key={d.doc_id} onPress={() => baixar(`/office/transferencias/${aberto.transf_id}/documentos/${d.doc_id}`)} style={s.link}><Text style={s.linkT}>{d.tipo}: {d.filename}</Text></Pressable>
              ))}
            </>) : null}
            {aberto.mapa_prova ? (<>
              <Text style={s.t}>Mapa de prova</Text>
              {(aberto.mapa_prova.periodos || []).map((p: any, i: number) => (
                <Text key={i} style={s.small}>{p.empregador || "Vínculo"} · {p.inicio} a {p.fim || "sem fim"} · {p.situacao === "com_ppp" ? "com PPP" : `${p.rotas.length} rotas de prova substituta`}</Text>
              ))}
              {!(aberto.mapa_prova.periodos || []).length ? <Text style={s.small}>Sem períodos lidos ainda.</Text> : null}
            </>) : null}
            <Text style={s.t}>Devolver ao cliente</Text>
            <TextInput testID="transf-dev-titulo" value={dev.titulo} onChangeText={(v) => setDev({ ...dev, titulo: v })} placeholder="Título" placeholderTextColor={colors.muted} style={s.input2} />
            <TextInput testID="transf-dev-texto" value={dev.texto} onChangeText={(v) => setDev({ ...dev, texto: v })} placeholder="O que foi produzido" placeholderTextColor={colors.muted} style={[s.input2, { minHeight: 96 }]} multiline />
            <Pressable testID="transf-dev-enviar" disabled={dev.titulo.length < 3 || dev.texto.length < 5} onPress={devolver} style={[s.btn, (dev.titulo.length < 3 || dev.texto.length < 5) && { opacity: 0.5 }]}><Text style={s.btnT}>Enviar devolutiva</Text></Pressable>
          </View>
        ) : null}
      </ScrollView>
    </View>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  scroll: { padding: spacing.lg, gap: spacing.md, width: "100%", maxWidth: 720, alignSelf: "center" },
  lead: { fontSize: fontSize.base, lineHeight: 24, color: colors.muted },
  small: { fontSize: fontSize.sm, color: colors.muted },
  h2: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  input: { minHeight: 64, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary, fontSize: 32, letterSpacing: 8, textAlign: "center", color: colors.onSurface },
  input2: { minHeight: 52, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface, padding: spacing.sm, fontSize: fontSize.base, color: colors.onSurface },
  card: { padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary, gap: spacing.xs },
  btn: { minHeight: 56, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.md },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
  link: { minHeight: 44, justifyContent: "center" },
  linkT: { fontSize: fontSize.base, fontWeight: "600", color: colors.brandPrimary, textDecorationLine: "underline" },
});

export default function Tela() {
  return <SoProfissional kinds={["escritorio"]}><OfficeTransferencia /></SoProfissional>;
}
