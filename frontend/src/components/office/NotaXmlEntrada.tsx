import { useState } from "react";
import { ActivityIndicator, Pressable, Text, View } from "react-native";
import * as DocumentPicker from "expo-document-picker";
import { colors, spacing } from "@/src/theme";
import { Dica } from "@/src/components/ui/Dica";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { cs, money } from "./crm/estilo";
import { BotaoAcao } from "@/src/components/BotaoAcao";

const brData = (s?: string) => (s && s.length >= 10 ? `${s.slice(8, 10)}/${s.slice(5, 7)}/${s.slice(0, 4)}` : "");

/** Entrada pela NF do fornecedor: lê o XML, mostra cada item ligado ao produto do estoque e, ao confirmar, lança a conta a pagar e dá entrada no estoque. */
export function NotaXmlEntrada({ onMudou }: { onMudou: () => void }) {
  const [xml, setXml] = useState<string | null>(null);
  const [prev, setPrev] = useState<any>(null);
  const [vinc, setVinc] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const escolher = async () => {
    setMsg(null); setPrev(null);
    const r = await DocumentPicker.getDocumentAsync({ type: ["text/xml", "application/xml", "*/*"], copyToCacheDirectory: true });
    if (r.canceled || !r.assets?.[0]) return;
    setBusy(true);
    try {
      const texto = await (await fetch(r.assets[0].uri)).text();
      const p = await api<any>("/office/gestao/notas-recebidas/xml", { method: "POST", body: JSON.stringify({ xml: texto }) });
      setXml(texto); setPrev(p); setVinc(Object.fromEntries(p.itens.map((i: any, n: number) => [String(n), i.sugestao])));
    } catch (e) { setMsg({ ok: false, t: msgErro(e, "Não consegui ler esse arquivo. Envie o .xml da NF-e.") }); }
    finally { setBusy(false); }
  };
  const confirmar = async () => {
    setBusy(true);
    try {
      const r = await api<any>("/office/gestao/notas-recebidas/xml", { method: "POST", body: JSON.stringify({ xml, confirmar: true, vinculos: vinc }) });
      setMsg({ ok: true, t: `Nota lançada: conta a pagar criada e ${r.entradas} produto(s) com entrada no estoque.` }); setPrev(null); setXml(null); onMudou();
    } catch (e) { setMsg({ ok: false, t: msgErro(e) }); }
    finally { setBusy(false); }
  };
  return (
    <View style={[cs.card, { gap: spacing.sm }]} testID="nr-xml">
      <Text style={cs.label}>Entrada pela NF do fornecedor (XML)</Text>
      <Text style={cs.p}>Envie o arquivo .xml da nota: os produtos entram no estoque e o valor vira conta a pagar. Notas de fornecedor repetidas são barradas.</Text>
      <Dica rotulo="Onde acho o XML?" testID="nr-xml-dica" t="O fornecedor manda o XML por e-mail junto com a nota. Também dá para baixar no portal da SEFAZ do seu estado com a chave de acesso de 44 números. O XML é lido pelo app, sem gastar crédito; PDF ou foto da nota usam IA e gastam 1 crédito." />
      <BotaoAcao testID="nr-xml-escolher" onPress={escolher} disabled={busy} icon="file-upload-outline" title={busy && !prev ? "Lendo a nota..." : "Escolher o XML da nota"} />
      {prev ? (
        <View style={{ gap: spacing.sm }} testID="nr-xml-previa">
          <Text style={cs.t}>NF {prev.nota.numero} · {prev.nota.emitente.nome} · {money(prev.nota.total)}</Text>
          <Text style={cs.p}>Emitida {brData(prev.nota.emissao)}{prev.nota.vencimento ? ` · vence ${brData(prev.nota.vencimento)}` : " · vence em 30 dias"}</Text>
          {prev.itens.map((i: any, n: number) => {
            const v = vinc[String(n)];
            const ops: [string, string][] = [...(i.sugestao !== "novo" ? [[i.sugestao, `Somar em "${i.sugestao_nome}"`] as [string, string]] : []), ["novo", "Novo produto"], ["ignorar", "Não entra no estoque"]];
            return (
              <View key={n} style={{ gap: 4, paddingVertical: 4, borderTopWidth: 1, borderTopColor: colors.divider }} testID={`nr-xml-item-${n}`}>
                <Text style={cs.t}>{i.descricao}</Text>
                <Text style={cs.p}>{i.quantidade} {i.unidade} × {money(i.valor_unitario)}</Text>
                <View style={[cs.row, { flexWrap: "wrap" }]}>
                  {ops.map(([k, t]) => (
                    <Pressable key={k} testID={`nr-xml-item-${n}-${k === i.sugestao && k !== "novo" ? "somar" : k}`} onPress={() => setVinc({ ...vinc, [String(n)]: k })} style={[cs.chip, v === k && cs.chipOn]} accessibilityRole="radio" accessibilityState={{ checked: v === k }}>
                      <Text style={[cs.chipT, v === k && cs.chipTOn]}>{t}</Text>
                    </Pressable>
                  ))}
                </View>
              </View>
            );
          })}
          <BotaoAcao testID="nr-xml-confirmar" onPress={confirmar} disabled={busy} icon="check-circle-outline" title="Lançar nota e dar entrada no estoque" />
          <Pressable testID="nr-xml-cancelar" onPress={() => { setPrev(null); setXml(null); }} style={cs.chip}><Text style={cs.chipT}>Cancelar</Text></Pressable>
        </View>
      ) : null}
      {busy && prev ? <ActivityIndicator color={colors.brandPrimary} /> : null}
      {msg ? <Text style={msg.ok ? [cs.p, { color: colors.success, fontWeight: "700" }] : cs.err} testID="nr-xml-msg">{msg.t}</Text> : null}
    </View>
  );
}

/** Histórico do produto: cada entrada e saída, com a nota fiscal quando veio de uma. */
export function MovsItem({ iid }: { iid: string }) {
  const [d, setD] = useState<any[] | null>(null);
  const [aberto, setAberto] = useState(false);
  const abrir = () => { setAberto(!aberto); if (!d) api<any>(`/office/gestao/estoque/${iid}/movs`).then((r) => setD(r.movs)).catch(() => setD([])); };
  return (
    <View>
      <Pressable testID="gest-est-hist" onPress={abrir} style={cs.chip}><Text style={cs.chipT}>{aberto ? "Fechar histórico" : "Entradas e saídas"}</Text></Pressable>
      {aberto ? (!d ? <ActivityIndicator color={colors.brandPrimary} /> : !d.length ? <Text style={cs.p}>Sem movimentos ainda.</Text> : d.map((m, n) => (
        <Text key={n} style={cs.p} testID="gest-est-mov">{m.em} · {m.tipo === "entrada" ? "+" : "−"}{m.qtd} · {m.nf ? `${m.nf.tipo} ${m.nf.numero}${m.nf.fornecedor ? ` (${m.nf.fornecedor})` : ""}` : m.venda ? "venda" : m.obs || "manual"}</Text>
      ))) : null}
    </View>
  );
}
