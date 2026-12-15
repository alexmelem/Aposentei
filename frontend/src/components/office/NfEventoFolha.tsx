import { useEffect, useState } from "react";
import { ActivityIndicator, Pressable, Text, TextInput, View } from "react-native";
import { colors, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { FolhaModal, OpcaoCartoes, PassoTitulo, etapasEstilo as es } from "@/src/components/ui/Etapas";
import { cs } from "./crm/estilo";

type Motivo = { codigo: string; texto: string };
const CAMPOS: [string, string][] = [["valor", "Valor (R$)"], ["descricao_servico", "Descrição do serviço"], ["tomador_nome", "Nome do tomador"], ["tomador_doc", "CPF ou CNPJ do tomador"], ["tomador_email", "E-mail do tomador"]];

/** Cancelar ou substituir a NFS-e (v6, seções 14 e 15): motivo da tabela do manual, justificativa, conferência e confirmação. */
export function NfEventoFolha({ nota, modo, onFechar, onFeito }: { nota: any; modo: "cancelar" | "substituir" | null; onFechar: () => void; onFeito: (t: string) => void }) {
  const [mot, setMot] = useState<{ cancelamento: Motivo[]; substituicao: Motivo[] } | null>(null);
  const [motivo, setMotivo] = useState("");
  const [texto, setTexto] = useState("");
  const [campos, setCampos] = useState<Record<string, string>>({});
  const [previa, setPrevia] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [req] = useState(() => `rq_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`);
  useEffect(() => { if (modo) api<any>("/office/nfse/motivos").then(setMot).catch(() => setMot({ cancelamento: [], substituicao: [] })); }, [modo]);
  const cancelar = modo === "cancelar";
  const lista = mot ? (cancelar ? mot.cancelamento : mot.substituicao) : [];
  const corpoSubst = (confirmar: boolean) => ({ motivo, descricao: texto.trim() || undefined, confirmar, requisicao_id: req,
    ...Object.fromEntries(Object.entries(campos).filter(([, v]) => v.trim()).map(([k, v]) => [k, k === "valor" ? Number(v.replace(",", ".")) : v.trim()])) });
  const enviar = async (confirmar: boolean) => {
    setBusy(true); setErr(null);
    try {
      if (cancelar) {
        await api(`/office/nfse/notas/${nota.nf_id}/cancelar`, { method: "POST", body: JSON.stringify({ motivo, justificativa: texto.trim(), requisicao_id: req }) });
        onFeito("Pedido de cancelamento enviado à prefeitura.");
      } else {
        const r = await api<any>(`/office/nfse/notas/${nota.nf_id}/substituir`, { method: "POST", body: JSON.stringify(corpoSubst(confirmar)) });
        if (r.previa) { setPrevia(r); return; }
        onFeito("Nota substituta enviada. A nota antiga fica marcada como substituída.");
      }
    } catch (e) { setErr(msgErro(e)); } finally { setBusy(false); }
  };
  const curto = texto.trim().length < 15;
  const pronto = !!motivo && (cancelar ? !curto : motivo !== "99" || !curto);
  return (
    <FolhaModal visivel={!!modo} titulo={cancelar ? "Cancelar nota" : "Substituir nota"} onFechar={onFechar} testID="nf-evento">
      <Text style={es.intro}>{nota ? `${nota.tomador_nome} · R$ ${Number(nota.valor).toFixed(2).replace(".", ",")}${nota.numero ? ` · Nº ${nota.numero}` : ""}` : ""}</Text>
      <Text style={es.small}>{cancelar ? "Cancele só quando o serviço não foi prestado ou houve erro que não se corrige por substituição. O prazo segue a regra da prefeitura." : "A substituição emite uma nota nova no lugar desta, com os campos corrigidos."}</Text>
      <PassoTitulo n={1}>Motivo</PassoTitulo>
      {!mot ? <ActivityIndicator color={colors.brandPrimary} /> : <OpcaoCartoes testID="nf-evento-motivo" marcado={(v) => v === motivo} onEscolher={setMotivo} opcoes={lista.map((m) => ({ valor: m.codigo, titulo: m.texto }))} />}
      <PassoTitulo n={2}>{cancelar ? "Justificativa" : "O que muda"}</PassoTitulo>
      {!cancelar ? CAMPOS.map(([k, r]) => (
        <View key={k} style={{ gap: 4 }}>
          <Text style={cs.label}>{r} — hoje: {String(nota?.[k === "descricao_servico" ? "descricao" : k] ?? "—").slice(0, 60)}</Text>
          <TextInput testID={`nf-subst-${k}`} value={campos[k] || ""} onChangeText={(t) => { setCampos((o) => ({ ...o, [k]: t })); setPrevia(null); }} placeholder="Deixe vazio para manter"
            placeholderTextColor={colors.muted} style={cs.input} keyboardType={k === "valor" ? "decimal-pad" : "default"} />
        </View>
      )) : null}
      {cancelar || motivo === "99" ? (
        <TextInput testID="nf-evento-texto" value={texto} onChangeText={setTexto} placeholder={cancelar ? "Explique o motivo (15 letras ou mais)" : "Descreva o motivo (15 letras ou mais)"} multiline
          placeholderTextColor={colors.muted} style={[cs.input, { minHeight: 88, textAlignVertical: "top" }]} maxLength={255} />
      ) : null}
      {previa ? (
        <View style={es.bloco} testID="nf-subst-conferencia">
          <Text style={es.blocoT}>Conferência</Text>
          {previa.mudou.map((m: any) => <Text key={m.campo} style={es.small}>{m.campo}: {String(m.antes ?? "—")} → {String(m.depois)}</Text>)}
          <Text style={es.small}>Motivo: {previa.motivo}</Text>
        </View>
      ) : null}
      {err ? <Text style={cs.err} testID="nf-evento-erro">{err}</Text> : null}
      <Pressable testID="nf-evento-enviar" disabled={!pronto || busy} onPress={() => enviar(cancelar || !!previa)} style={[es.principal, (!pronto || busy) && { opacity: 0.5 }]} accessibilityRole="button" accessibilityState={{ disabled: !pronto || busy }}>
        {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : null}
        <Text style={es.principalT}>{cancelar ? "Confirmar cancelamento" : previa ? "Confirmar substituição" : "Conferir mudanças"}</Text>
      </Pressable>
      <View style={{ height: spacing.md }} />
    </FolhaModal>
  );
}
