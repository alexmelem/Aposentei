import { useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

const erroTxt = (e: any, pad: string) => { try { return JSON.parse(e.message).texto || pad; } catch { return pad; } };

/** Ações do cadastro do cliente: editar, duplicar (com os documentos da ficha) e apagar (vai para a lixeira por 30 dias). */
export function AcoesCliente({ c, podeApagar, onMudou }: { c: any; podeApagar: boolean; onMudou: (msg: string) => void }) {
  const [modo, setModo] = useState<"" | "editar" | "apagar">("");
  const [f, setF] = useState({ name: c.name || "", contact: c.contact || "" });
  const [busy, setBusy] = useState("");
  const [erro, setErro] = useState("");
  const [ok, setOk] = useState("");
  const run = async (k: string, fn: () => Promise<any>, ok: (r: any) => string) => {
    setBusy(k); setErro(""); setOk("");
    try { const r = await fn(); const t = ok(r); setModo(""); setOk(t); onMudou(t); }
    catch (e: any) { setErro(erroTxt(e, "Não foi possível concluir agora. Tente de novo.")); }
    finally { setBusy(""); }
  };
  const id = c.client_id;
  return (
    <View style={{ gap: spacing.sm }} testID={`cliente-acoes-${id}`}>
      <View style={s.row}>
        <Botao id={`cliente-${id}-editar`} icon="pencil-outline" t="Editar" on={() => setModo(modo === "editar" ? "" : "editar")} />
        <Botao id={`cliente-${id}-duplicar`} icon="content-copy" t="Duplicar" busy={busy === "dup"}
          on={() => run("dup", () => api<any>(`/office/clients/${id}/duplicar`, { method: "POST" }), (r) => `Cadastro duplicado com ${r.documentos} documento(s). A cópia está na lista como "${c.name} (cópia)".`)} />
        {podeApagar ? <Botao id={`cliente-${id}-apagar`} icon="trash-can-outline" t="Apagar" perigo on={() => setModo(modo === "apagar" ? "" : "apagar")} /> : null}
      </View>
      {modo === "editar" ? (
        <View style={s.box} testID={`cliente-${id}-form`}>
          <Text style={s.lbl}>Nome</Text>
          <TextInput testID={`cliente-${id}-nome`} value={f.name} onChangeText={(name) => setF({ ...f, name })} style={s.input} placeholderTextColor={colors.muted} />
          <Text style={s.lbl}>Contato (telefone ou e-mail)</Text>
          <TextInput testID={`cliente-${id}-contato`} value={f.contact} onChangeText={(contact) => setF({ ...f, contact })} style={s.input} placeholderTextColor={colors.muted} />
          <Pressable testID={`cliente-${id}-salvar`} disabled={!!busy || f.name.trim().length < 2} style={[s.cta, (busy || f.name.trim().length < 2) && { opacity: 0.5 }]} accessibilityRole="button"
            onPress={() => run("edit", () => api(`/office/clients/${id}`, { method: "PUT", body: JSON.stringify({ name: f.name.trim(), contact: f.contact.trim(), situation: c.situation || "novo" }) }), () => "Cadastro atualizado.")}>
            {busy === "edit" ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.ctaT}>Salvar</Text>}
          </Pressable>
        </View>
      ) : null}
      {modo === "apagar" ? (
        <View style={[s.box, { borderColor: colors.error }]} testID={`cliente-${id}-confirmar-apagar`}>
          <Text style={s.t}>Apagar {c.name}?</Text>
          <Text style={s.p}>O cliente, os casos e os documentos dele vão para a lixeira. Dá para restaurar por 30 dias; depois são apagados de vez.</Text>
          <View style={s.row}>
            <Pressable testID={`cliente-${id}-apagar-sim`} disabled={!!busy} style={[s.cta, { backgroundColor: colors.error, flex: 1 }]} accessibilityRole="button"
              onPress={() => run("del", () => api(`/office/clients/${id}`, { method: "DELETE" }), () => `${c.name} foi para a lixeira. Restaure em até 30 dias.`)}>
              {busy === "del" ? <ActivityIndicator color={colors.onError} /> : <Text style={[s.ctaT, { color: colors.onError }]}>Apagar</Text>}
            </Pressable>
            <Pressable testID={`cliente-${id}-apagar-nao`} onPress={() => setModo("")} style={[s.btn, { flex: 1 }]} accessibilityRole="button"><Text style={s.btnT}>Cancelar</Text></Pressable>
          </View>
        </View>
      ) : null}
      {erro ? <Text style={s.erro}>{erro}</Text> : null}
      {ok ? <Text style={s.ok} testID={`cliente-${id}-ok`}>{ok}</Text> : null}
    </View>
  );
}

function Botao({ id, icon, t, on, perigo, busy }: { id: string; icon: string; t: string; on: () => void; perigo?: boolean; busy?: boolean }) {
  const cor = perigo ? colors.error : colors.brandPrimary;
  return (
    <Pressable testID={id} onPress={on} disabled={busy} style={[s.btn, { borderColor: cor }]} accessibilityRole="button">
      {busy ? <ActivityIndicator color={cor} /> : <MaterialCommunityIcons name={icon as any} size={18} color={cor} />}
      <Text style={[s.btnT, { color: cor }]}>{t}</Text>
    </Pressable>
  );
}

/** Lixeira: clientes apagados nos últimos 30 dias, com restaurar. */
export function LixeiraClientes({ onMudou }: { onMudou: (msg: string) => void }) {
  const [d, setD] = useState<any[] | null | false>(null);
  const [aberta, setAberta] = useState(false);
  const [busy, setBusy] = useState("");
  const carregar = () => api<any[]>("/office/clients/lixeira").then(setD).catch(() => setD(false));
  const restaurar = async (x: any) => {
    setBusy(x.client_id);
    try { await api(`/office/clients/${x.client_id}/restaurar`, { method: "POST" }); onMudou(`${x.name} foi restaurado.`); carregar(); }
    catch { onMudou("Não foi possível restaurar agora. Tente de novo."); }
    finally { setBusy(""); }
  };
  return (
    <View style={{ gap: spacing.sm }} testID="clientes-lixeira">
      <Pressable testID="clientes-lixeira-abrir" onPress={() => { if (!aberta) carregar(); setAberta(!aberta); }} style={s.btn} accessibilityRole="button" accessibilityState={{ expanded: aberta }}>
        <MaterialCommunityIcons name="delete-restore" size={18} color={colors.brandPrimary} /><Text style={s.btnT}>{aberta ? "Fechar lixeira" : "Lixeira"}</Text>
      </Pressable>
      {aberta ? (d === null ? <ActivityIndicator color={colors.brandPrimary} /> : d === false ? <Text style={s.erro}>Não foi possível abrir a lixeira.</Text> : d.length ? d.map((x) => (
        <View key={x.client_id} style={[s.box, s.row, { alignItems: "center" }]} testID={`lixeira-${x.client_id}`}>
          <View style={{ flex: 1, minWidth: 0 }}>
            <Text style={s.t} numberOfLines={2}>{x.name}</Text>
            <Text style={s.p}>{x.casos} caso(s) · apagado de vez em {new Date(x.apaga_de_vez_em).toLocaleDateString("pt-BR")}</Text>
          </View>
          <Pressable testID={`lixeira-${x.client_id}-restaurar`} disabled={!!busy} onPress={() => restaurar(x)} style={s.cta} accessibilityRole="button">
            {busy === x.client_id ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.ctaT}>Restaurar</Text>}
          </Pressable>
        </View>
      )) : <Text style={s.p}>A lixeira está vazia.</Text>) : null}
    </View>
  );
}

const s = StyleSheet.create({
  row: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  box: { gap: spacing.xs, padding: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary },
  t: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  lbl: { fontSize: fontSize.sm, fontWeight: "700", color: colors.muted },
  erro: { fontSize: fontSize.sm, color: colors.error },
  ok: { fontSize: fontSize.sm, color: colors.success, fontWeight: "700" },
  input: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, paddingHorizontal: spacing.sm, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surface },
  btn: { flexDirection: "row", alignItems: "center", justifyContent: "center", gap: 6, minHeight: 44, paddingHorizontal: spacing.md, borderRadius: 22, borderWidth: 1, borderColor: colors.brandPrimary, backgroundColor: colors.surface },
  btnT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary },
  cta: { minHeight: 48, paddingHorizontal: spacing.lg, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  ctaT: { color: colors.onBrandPrimary, fontWeight: "800", fontSize: fontSize.sm },
});
