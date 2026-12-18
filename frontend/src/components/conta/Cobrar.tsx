import { useState } from "react";
import { Image, Linking, Pressable, Share, Text, View } from "react-native";
import * as Clipboard from "expo-clipboard";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { api } from "@/src/utils/api";
import { Campo, Opcoes, brl, erroTexto, isoDe, mascara, num, ui } from "./ui";

/** Receber: gera Pix (QR + copia e cola), boleto (linha digitável + PDF) ou link de cartão do Asaas. */
export function Cobrar({ taxa, onFeita }: { taxa: number; onFeita: () => void }) {
  const [f, setF] = useState({ nome: "", cpfCnpj: "", email: "", valor: "", vencimento: "", descricao: "", forma: "PIX" });
  const [r, setR] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [copiado, setCopiado] = useState("");
  const set = (k: string, m?: (t: string) => string) => (v: string) => setF((x) => ({ ...x, [k]: m ? m(v) : v }));
  const gerar = async () => {
    setErr(""); setR(null);
    const valor = num(f.valor), venc = isoDe(f.vencimento);
    if (!valor || valor < 5) return setErr("O valor mínimo é R$ 5,00.");
    if (!venc) return setErr("Confira o vencimento (DD/MM/AAAA).");
    setBusy(true);
    try { setR(await api<any>("/office/conta-digital/cobrancas", { method: "POST", body: JSON.stringify({ ...f, valor, vencimento: venc }) })); onFeita(); }
    catch (e) { setErr(erroTexto(e)); } finally { setBusy(false); }
  };
  const copiar = async (t: string, o: string) => { await Clipboard.setStringAsync(t); setCopiado(o); };
  return (
    <View style={{ gap: 12 }}>
      <View style={ui.card} testID="cd-cobrar">
        <Text style={ui.h}>Nova cobrança</Text>
        <Campo id="cb-nome" rot="Nome do pagador" v={f.nome} set={set("nome")} />
        <View style={ui.wrap}>
          <Campo flex id="cb-doc" rot="CPF ou CNPJ" v={f.cpfCnpj} set={set("cpfCnpj", mascara.doc)} teclado="number-pad" />
          <Campo flex id="cb-email" rot="E-mail (opcional)" v={f.email} set={set("email")} teclado="email-address" />
        </View>
        <View style={ui.wrap}>
          <Campo flex id="cb-valor" rot="Valor (R$)" v={f.valor} set={set("valor")} teclado="decimal-pad" />
          <Campo flex id="cb-venc" rot="Vencimento" v={f.vencimento} set={set("vencimento", mascara.data)} ph="DD/MM/AAAA" teclado="number-pad" />
        </View>
        <Campo id="cb-desc" rot="Descrição" v={f.descricao} set={set("descricao")} />
        <Text style={ui.label}>Forma de pagamento</Text>
        <Opcoes id="cb-forma" itens={[["PIX", "Pix"], ["BOLETO", "Boleto"], ["CREDIT_CARD", "Cartão de crédito"]]} valor={f.forma} set={set("forma")} />
        {taxa > 0 ? <Text style={ui.p}>Taxa da plataforma: {String(taxa).replace(".", ",")}% de cada pagamento recebido (além das tarifas do Asaas).</Text> : null}
        {err ? <Text style={ui.err} testID="cb-erro">{err}</Text> : null}
        <PrimaryButton testID="cb-gerar" title="Gerar cobrança" loading={busy} onPress={gerar} />
      </View>
      {r ? (
        <View style={[ui.card, { borderColor: ui.saldo.color, borderWidth: 2 }]} testID="cb-resultado">
          <Text style={ui.h}>Cobrança criada · {brl(num(f.valor))}</Text>
          {r.pix ? (<>
            {r.pix.imagem ? <Image source={{ uri: `data:image/png;base64,${r.pix.imagem}` }} style={{ width: 220, height: 220, alignSelf: "center" }} accessibilityLabel="QR Code Pix" /> : null}
            <Text style={ui.codigo} selectable testID="cb-pix-codigo">{r.pix.copia_cola}</Text>
            <PrimaryButton testID="cb-copiar-pix" title={copiado === "pix" ? "Código copiado" : "Copiar código Pix"} variant="outline" onPress={() => copiar(r.pix.copia_cola, "pix")} />
          </>) : null}
          {r.boleto ? (<>
            <Text style={ui.codigo} selectable testID="cb-linha">{r.boleto.linha}</Text>
            <PrimaryButton testID="cb-copiar-linha" title={copiado === "linha" ? "Linha copiada" : "Copiar linha digitável"} variant="outline" onPress={() => copiar(r.boleto.linha || "", "linha")} />
            {r.boleto.pdf ? <Pressable onPress={() => Linking.openURL(r.boleto.pdf)} testID="cb-boleto-pdf" style={ui.chip}><Text style={ui.chipT}>Abrir o boleto em PDF</Text></Pressable> : null}
          </>) : null}
          {r.link ? (<>
            <Text style={ui.p}>Link de pagamento{f.forma === "CREDIT_CARD" ? " (o cliente digita o cartão na página segura do Asaas)" : ""}:</Text>
            <Text style={ui.codigo} selectable testID="cb-link">{r.link}</Text>
            <View style={ui.wrap}>
              <Pressable onPress={() => Share.share({ message: `Pagamento: ${r.link}` })} testID="cb-compartilhar" style={ui.chip}><Text style={ui.chipT}>Compartilhar link</Text></Pressable>
              <Pressable onPress={() => copiar(r.link, "link")} testID="cb-copiar-link" style={ui.chip}><Text style={ui.chipT}>{copiado === "link" ? "Link copiado" : "Copiar link"}</Text></Pressable>
            </View>
          </>) : null}
        </View>
      ) : null}
    </View>
  );
}
