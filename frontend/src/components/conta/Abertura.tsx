import { useState } from "react";
import { Pressable, Switch, Text, View } from "react-native";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { api } from "@/src/utils/api";
import { Campo, Opcoes, erroTexto, isoDe, mascara, num, ui } from "./ui";

const EMPRESA: [string, string][] = [["MEI", "MEI"], ["LIMITED", "Ltda"], ["INDIVIDUAL", "Individual"], ["ASSOCIATION", "Associação"]];

/** Abertura da Conta Digital (PF ou PJ): o dono preenche; o Asaas analisa e pede os documentos depois. */
export function Abertura({ onAberta }: { onAberta: (d: any) => void }) {
  const [f, setF] = useState<any>({ personType: "PJ", name: "", cpfCnpj: "", email: "", mobilePhone: "", incomeValue: "", postalCode: "", address: "", addressNumber: "", complement: "", province: "", birthDate: "", companyType: "LIMITED", aceite: false });
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [cepMsg, setCepMsg] = useState("");
  const set = (k: string, m?: (t: string) => string) => (v: any) => setF((x: any) => ({ ...x, [k]: m ? m(v) : v }));
  const pf = f.personType === "PF";
  const buscarCep = async (v: string) => {
    const c = mascara.cep(v);
    setF((x: any) => ({ ...x, postalCode: c }));
    if (c.replace(/\D/g, "").length !== 8) return;
    try { const r = await api<any>(`/cep/${c.replace(/\D/g, "")}`); setF((x: any) => ({ ...x, address: r.logradouro || x.address, province: r.bairro || x.province })); setCepMsg(`${r.cidade || ""}/${r.uf || ""}`); }
    catch { setCepMsg("CEP não encontrado: preencha o endereço."); }
  };
  const abrir = async () => {
    setErr("");
    const d = f.cpfCnpj.replace(/\D/g, "");
    if (f.name.trim().length < 3) return setErr(pf ? "Informe o nome completo." : "Informe a razão social.");
    if (d.length !== (pf ? 11 : 14)) return setErr(pf ? "Confira o CPF." : "Confira o CNPJ.");
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(f.email.trim())) return setErr("Confira o e-mail.");
    if (f.mobilePhone.replace(/\D/g, "").length < 10) return setErr("Confira o celular com DDD.");
    if (f.postalCode.replace(/\D/g, "").length !== 8 || f.address.trim().length < 2 || !f.addressNumber.trim() || f.province.trim().length < 2) return setErr("Confira CEP, logradouro, número e bairro.");
    const renda = num(f.incomeValue);
    if (!renda) return setErr(pf ? "Informe a renda mensal." : "Informe o faturamento mensal.");
    const nasc = pf ? isoDe(f.birthDate) : null;
    if (pf && !nasc) return setErr("Confira a data de nascimento (DD/MM/AAAA).");
    setBusy(true);
    try {
      const corpo = { ...f, incomeValue: renda, birthDate: nasc, companyType: pf ? null : f.companyType };
      onAberta(await api<any>("/office/conta-digital", { method: "POST", body: JSON.stringify(corpo) }));
    } catch (e) { setErr(erroTexto(e)); } finally { setBusy(false); }
  };
  return (
    <View style={ui.card} testID="cd-abertura">
      <Text style={ui.h}>Abrir a Conta Digital</Text>
      <Text style={ui.p}>Conta de pagamento do seu espaço para receber por Pix, boleto e cartão e transferir. Depois do cadastro, o Asaas pede os documentos e a selfie para aprovar.</Text>
      <Opcoes id="cd-pessoa" itens={[["PF", "Pessoa Física (PF)"], ["PJ", "Pessoa Jurídica (PJ)"]]} valor={f.personType} set={(v) => setF((x: any) => (x.personType === v ? x : { ...x, personType: v, cpfCnpj: "" }))} />
      <Campo id="cd-nome" rot={pf ? "Nome completo" : "Razão social"} v={f.name} set={set("name")} />
      <View style={ui.wrap}>
        <Campo flex id="cd-doc" rot={pf ? "CPF" : "CNPJ"} v={f.cpfCnpj} set={set("cpfCnpj", mascara.doc)} teclado="number-pad" />
        {pf ? <Campo flex id="cd-nasc" rot="Data de nascimento" v={f.birthDate} set={set("birthDate", mascara.data)} ph="DD/MM/AAAA" teclado="number-pad" /> : null}
      </View>
      {!pf ? (<>
        <Text style={ui.label}>Tipo de empresa</Text>
        <Opcoes id="cd-empresa" itens={EMPRESA} valor={f.companyType} set={set("companyType")} />
      </>) : null}
      <View style={ui.wrap}>
        <Campo flex id="cd-email" rot="E-mail" v={f.email} set={set("email")} teclado="email-address" />
        <Campo flex id="cd-fone" rot="Celular" v={f.mobilePhone} set={set("mobilePhone", mascara.fone)} teclado="phone-pad" />
        <Campo flex id="cd-renda" rot={pf ? "Renda mensal (R$)" : "Faturamento mensal (R$)"} v={f.incomeValue} set={set("incomeValue")} teclado="decimal-pad" />
      </View>
      <View style={ui.wrap}>
        <Campo flex id="cd-cep" rot="CEP" v={f.postalCode} set={buscarCep} teclado="number-pad" />
        <Campo flex id="cd-bairro" rot="Bairro" v={f.province} set={set("province")} />
      </View>
      {cepMsg ? <Text style={ui.p} testID="cd-cep-msg">{cepMsg}</Text> : null}
      <View style={ui.wrap}>
        <Campo flex id="cd-rua" rot="Logradouro" v={f.address} set={set("address")} />
        <Campo flex id="cd-numero" rot="Número" v={f.addressNumber} set={set("addressNumber")} />
        <Campo flex id="cd-compl" rot="Complemento (opcional)" v={f.complement} set={set("complement")} />
      </View>
      <Pressable onPress={() => set("aceite")(!f.aceite)} style={[ui.lin, { minHeight: 44 }]} testID="cd-aceite-linha">
        <Switch testID="cd-aceite" value={f.aceite} onValueChange={set("aceite")} />
        <Text style={[ui.p, { flex: 1 }]}>Li e aceito os termos da conta de pagamento do Asaas e autorizo o envio destes dados para a abertura da conta.</Text>
      </Pressable>
      {err ? <Text style={ui.err} testID="cd-abrir-erro">{err}</Text> : null}
      <PrimaryButton testID="cd-abrir" title="Abrir minha conta" loading={busy} disabled={!f.aceite} onPress={abrir} />
    </View>
  );
}
