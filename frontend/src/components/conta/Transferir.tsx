import { useState } from "react";
import { Modal, Text, View } from "react-native";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { api } from "@/src/utils/api";
import { colors, spacing } from "@/src/theme";
import { Campo, Opcoes, erroTexto, mascara, num, ui } from "./ui";

/** Transferências (só o dono): 1º confere e mostra o resumo; 2º o dono confirma de novo e o dinheiro sai. */
export function Transferir({ onFeita }: { onFeita: () => void }) {
  const [tipo, setTipo] = useState("PIX");
  const [f, setF] = useState<any>({ valor: "", pixTipo: "CPF", pixChave: "", walletId: "", banco: "", agencia: "", conta: "", digito: "", titular: "", cpfCnpj: "", tipoConta: "CONTA_CORRENTE", descricao: "" });
  const [previa, setPrevia] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [ok, setOk] = useState("");
  const set = (k: string, m?: (t: string) => string) => (v: string) => setF((x: any) => ({ ...x, [k]: m ? m(v) : v }));
  const revisar = async () => {
    setErr(""); setOk("");
    const valor = num(f.valor);
    if (!valor) return setErr("Informe o valor.");
    setBusy(true);
    try { setPrevia(await api<any>("/office/conta-digital/transferencias/previa", { method: "POST", body: JSON.stringify({ ...f, tipo, valor }) })); }
    catch (e) { setErr(erroTexto(e)); } finally { setBusy(false); }
  };
  const confirmar = async () => {
    setBusy(true); setErr("");
    try {
      const r = await api<any>("/office/conta-digital/transferencias", { method: "POST", body: JSON.stringify({ codigo: previa.codigo }) });
      setOk(`Transferência enviada: ${previa.resumo}. Situação: ${r.status === "DONE" ? "concluída" : "em processamento"}.`);
      setPrevia(null); setF((x: any) => ({ ...x, valor: "" })); onFeita();
    } catch (e) { setErr(erroTexto(e)); setPrevia(null); } finally { setBusy(false); }
  };
  return (
    <View style={ui.card} testID="cd-transferir">
      <Text style={ui.h}>Transferir</Text>
      <Opcoes id="tr-tipo" itens={[["PIX", "Pix"], ["TED", "TED"], ["ASAAS_WALLET", "Entre contas Asaas"]]} valor={tipo} set={setTipo} />
      {tipo === "PIX" ? (<>
        <Text style={ui.label}>Tipo de chave</Text>
        <Opcoes id="tr-pixtipo" itens={[["CPF", "CPF"], ["CNPJ", "CNPJ"], ["EMAIL", "E-mail"], ["PHONE", "Celular"], ["EVP", "Aleatória"]]} valor={f.pixTipo} set={set("pixTipo")} />
        <Campo id="tr-chave" rot="Chave Pix" v={f.pixChave} set={set("pixChave")} />
      </>) : tipo === "TED" ? (<>
        <View style={ui.wrap}>
          <Campo flex id="tr-banco" rot="Código do banco" v={f.banco} set={set("banco")} teclado="number-pad" />
          <Campo flex id="tr-agencia" rot="Agência" v={f.agencia} set={set("agencia")} teclado="number-pad" />
          <Campo flex id="tr-conta" rot="Conta" v={f.conta} set={set("conta")} teclado="number-pad" />
          <Campo flex id="tr-digito" rot="Dígito" v={f.digito} set={set("digito")} teclado="number-pad" />
        </View>
        <Opcoes id="tr-tipoconta" itens={[["CONTA_CORRENTE", "Conta corrente"], ["CONTA_POUPANCA", "Poupança"]]} valor={f.tipoConta} set={set("tipoConta")} />
        <View style={ui.wrap}>
          <Campo flex id="tr-titular" rot="Titular" v={f.titular} set={set("titular")} />
          <Campo flex id="tr-doc" rot="CPF/CNPJ do titular" v={f.cpfCnpj} set={set("cpfCnpj", mascara.doc)} teclado="number-pad" />
        </View>
      </>) : <Campo id="tr-wallet" rot="Wallet ID da conta de destino" v={f.walletId} set={set("walletId")} />}
      <View style={ui.wrap}>
        <Campo flex id="tr-valor" rot="Valor (R$)" v={f.valor} set={set("valor")} teclado="decimal-pad" />
        <Campo flex id="tr-desc" rot="Descrição (opcional)" v={f.descricao} set={set("descricao")} />
      </View>
      {err ? <Text style={ui.err} testID="tr-erro">{err}</Text> : null}
      {ok ? <Text style={ui.ok} testID="tr-ok">{ok}</Text> : null}
      <PrimaryButton testID="tr-revisar" title="Revisar transferência" loading={busy && !previa} onPress={revisar} />
      <Modal visible={!!previa} transparent animationType="fade" onRequestClose={() => setPrevia(null)}>
        <View style={{ flex: 1, backgroundColor: "rgba(15,23,42,0.55)", justifyContent: "center", padding: spacing.lg }}>
          <View style={[ui.card, { maxWidth: 480, width: "100%", alignSelf: "center" }]} testID="tr-confirmar-modal">
            <Text style={ui.h}>Confirme a transferência</Text>
            <Text style={[ui.saldo, { fontSize: 26 }]}>{previa ? Number(previa.valor).toLocaleString("pt-BR", { style: "currency", currency: "BRL" }) : ""}</Text>
            <Text style={ui.t}>{previa?.destino}</Text>
            <Text style={[ui.p, { color: colors.warning }]}>O dinheiro sai da Conta Digital na hora e não dá para desfazer pelo app. Confira o destino.</Text>
            <PrimaryButton testID="tr-confirmar" title="Confirmar e transferir" variant="danger" loading={busy} onPress={confirmar} />
            <PrimaryButton testID="tr-cancelar" title="Voltar e corrigir" variant="outline" onPress={() => setPrevia(null)} />
          </View>
        </View>
      </Modal>
    </View>
  );
}
