import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Modal, Text, View } from "react-native";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { abrirRelatorio } from "@/src/utils/abrirRelatorio";
import { api } from "@/src/utils/api";
import { colors, spacing } from "@/src/theme";
import { Campo, Opcoes, brl, erroTexto, num, ui } from "./ui";

const MES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];
const SEMANA: [string, string][] = [["1", "Seg"], ["2", "Ter"], ["3", "Qua"], ["4", "Qui"], ["5", "Sex"], ["6", "Sáb"], ["7", "Dom"]];
const mesTxt = (m: string) => `${MES[Number(m.slice(5)) - 1]}/${m.slice(0, 4)}`;
const mesAtual = (atras = 0) => { const d = new Date(); d.setDate(1); d.setMonth(d.getMonth() - atras); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`; };

/** Acertos de conta (só o dono): conferência Asaas x Financeiro, fechamento mensal em PDF e saque automático. */
export function Acertos() {
  const [d, setD] = useState<any>(null);
  const [busy, setBusy] = useState("");
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const load = useCallback(() => api<any>("/office/conta-digital/acertos").then(setD).catch((e) => setD({ erro: erroTexto(e) })), []);
  useEffect(() => { load(); }, [load]);
  const rodar = async (id: string, f: () => Promise<string>) => {
    setBusy(id); setMsg(null);
    try { setMsg({ ok: true, t: await f() }); load(); } catch (e) { setMsg({ ok: false, t: erroTexto(e) }); } finally { setBusy(""); }
  };
  if (!d) return <ActivityIndicator color={colors.brandPrimary} />;
  if (d.erro) return <Text style={ui.err}>{d.erro}</Text>;
  const c = d.conciliacao;
  return (
    <View style={{ gap: spacing.md }} testID="cd-acertos">
      {msg ? <Text style={msg.ok ? ui.ok : ui.err} testID="ac-msg">{msg.t}</Text> : null}
      <View style={ui.card} testID="ac-conferencia">
        <Text style={ui.h}>Conferência Asaas x Financeiro</Text>
        <Text style={ui.p}>Todo dia às 6h o app compara o que o Asaas recebeu com o Financeiro, dá baixa no que faltou e confere a taxa da plataforma.</Text>
        {!c ? <Text style={ui.p}>Ainda não rodou.</Text> : (<>
          <Text style={ui.t}>Última: {new Date(c.em).toLocaleString("pt-BR")} · {c.conferidas} cobrança(s) paga(s) conferida(s)</Text>
          {!c.corrigidos.length && !c.divergencias.length ? <Text style={ui.ok}>Tudo certo: nada para acertar.</Text> : null}
          {c.corrigidos.map((x: any, i: number) => <Text key={`c${i}`} style={ui.p}>✓ {x.texto}</Text>)}
          {c.divergencias.map((x: any, i: number) => <Text key={`d${i}`} style={[ui.p, { color: colors.warning }]} testID={`ac-div-${i}`}>! {x.texto}</Text>)}
        </>)}
        <PrimaryButton testID="ac-conferir" title="Conferir agora" variant="outline" loading={busy === "conf"}
          onPress={() => rodar("conf", async () => { const r = await api<any>("/office/conta-digital/conciliar", { method: "POST" }); return `Conferência feita: ${r.corrigidos.length} acerto(s), ${r.divergencias.length} ponto(s) para conferir.`; })} />
      </View>
      <View style={ui.card} testID="ac-fechamentos">
        <Text style={ui.h}>Fechamento mensal</Text>
        <Text style={ui.p}>No dia 1 sai o fechamento do mês anterior: recebidos, taxas, tarifas do Asaas, transferências e saldo, com o PDF.</Text>
        {d.fechamentos.map((f: any) => (
          <View key={f.mes} style={[ui.lin, { borderTopWidth: 1, borderTopColor: colors.divider, paddingTop: spacing.xs }]} testID={`ac-fech-${f.mes}`}>
            <View style={{ flex: 1 }}>
              <Text style={ui.t}>{mesTxt(f.mes)}{f.fechado ? "" : " (parcial)"}</Text>
              <Text style={ui.p}>{f.cobrancas_pagas} paga(s) · {brl(f.recebido_liquido)} líquidos · taxa {brl(f.taxa_plataforma)} · saldo {brl(f.saldo_final)}</Text>
            </View>
            <PrimaryButton testID={`ac-pdf-${f.mes}`} title="PDF" variant="outline" loading={busy === `pdf${f.mes}`}
              onPress={async () => { setBusy(`pdf${f.mes}`); const e = await abrirRelatorio(`/office/conta-digital/fechamentos/${f.mes}/pdf-link`); setBusy(""); if (e) setMsg({ ok: false, t: e }); }} />
          </View>
        ))}
        <View style={ui.wrap}>
          {[0, 1].map((n) => { const m = mesAtual(n); return (
            <PrimaryButton key={m} testID={`ac-gerar-${n}`} title={`Gerar ${mesTxt(m)}${n ? "" : " (parcial)"}`} variant="outline" loading={busy === `g${m}`}
              onPress={() => rodar(`g${m}`, async () => { await api(`/office/conta-digital/fechamentos/${m}`, { method: "POST" }); return `Fechamento de ${mesTxt(m)} gerado.`; })} />); })}
        </View>
      </View>
      <SaqueAuto saque={d.saque} onMudou={load} />
    </View>
  );
}

function SaqueAuto({ saque, onMudou }: { saque: any; onMudou: () => void }) {
  const [f, setF] = useState<any>({ frequencia: saque?.frequencia || "semanal", dia: String(saque?.dia || 5), manter: saque?.manter != null ? String(saque.manter).replace(".", ",") : "0",
    minimo: saque?.minimo != null ? String(saque.minimo).replace(".", ",") : "50", pixTipo: saque?.pixTipo || "CPF", pixChave: saque?.pixChave || "" });
  const [previa, setPrevia] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const set = (k: string) => (v: string) => setF((x: any) => ({ ...x, [k]: v }));
  const revisar = async () => {
    setErr("");
    const manter = num(f.manter) ?? 0, minimo = num(f.minimo), dia = Number(f.dia) || 1;
    if (!minimo || minimo < 10) return setErr("O valor mínimo do saque é R$ 10,00.");
    if (f.frequencia === "mensal" && (dia < 1 || dia > 28)) return setErr("Escolha um dia do mês entre 1 e 28.");
    if (!f.pixChave.trim()) return setErr("Informe a chave Pix de destino.");
    setBusy(true);
    try { setPrevia(await api<any>("/office/conta-digital/saque-auto/previa", { method: "POST", body: JSON.stringify({ ...f, dia, manter, minimo }) })); }
    catch (e) { setErr(erroTexto(e)); } finally { setBusy(false); }
  };
  const confirmar = async () => {
    setBusy(true);
    try { await api("/office/conta-digital/saque-auto", { method: "POST", body: JSON.stringify({ codigo: previa.codigo }) }); setPrevia(null); onMudou(); }
    catch (e) { setErr(erroTexto(e)); setPrevia(null); } finally { setBusy(false); }
  };
  const desligar = async () => { setBusy(true); try { await api("/office/conta-digital/saque-auto", { method: "DELETE" }); onMudou(); } catch (e) { setErr(erroTexto(e)); } finally { setBusy(false); } };
  return (
    <View style={ui.card} testID="ac-saque">
      <Text style={ui.h}>Saque automático</Text>
      {saque?.ativo ? (<>
        <Text style={ui.ok} testID="ac-saque-ativo">Ligado</Text>
        <Text style={ui.p}>{saque.resumo}</Text>
        {saque.ultimo_resultado ? <Text style={ui.p}>Último: {saque.ultimo_resultado}</Text> : null}
        <PrimaryButton testID="ac-saque-desligar" title="Desligar saque automático" variant="outline" loading={busy} onPress={desligar} />
      </>) : <Text style={ui.p}>O saldo vai sozinho para a sua conta pelo Pix, na frequência que você escolher.</Text>}
      <Text style={ui.label}>Frequência</Text>
      <Opcoes id="ac-freq" itens={[["diaria", "Todo dia"], ["semanal", "Toda semana"], ["mensal", "Todo mês"]]} valor={f.frequencia} set={(v) => setF((x: any) => ({ ...x, frequencia: v, dia: v === "semanal" ? "5" : "1" }))} />
      {f.frequencia === "semanal" ? <Opcoes id="ac-semana" itens={SEMANA} valor={f.dia} set={set("dia")} /> : null}
      {f.frequencia === "mensal" ? <Campo id="ac-dia" rot="Dia do mês (1 a 28)" v={f.dia} set={set("dia")} teclado="number-pad" /> : null}
      <View style={ui.wrap}>
        <Campo flex id="ac-manter" rot="Deixar na conta (R$)" v={f.manter} set={set("manter")} teclado="decimal-pad" />
        <Campo flex id="ac-minimo" rot="Só sacar acima de (R$)" v={f.minimo} set={set("minimo")} teclado="decimal-pad" />
      </View>
      <Text style={ui.label}>Chave Pix de destino</Text>
      <Opcoes id="ac-pixtipo" itens={[["CPF", "CPF"], ["CNPJ", "CNPJ"], ["EMAIL", "E-mail"], ["PHONE", "Celular"], ["EVP", "Aleatória"]]} valor={f.pixTipo} set={set("pixTipo")} />
      <Campo id="ac-chave" rot="Chave Pix" v={f.pixChave} set={set("pixChave")} />
      {err ? <Text style={ui.err} testID="ac-saque-erro">{err}</Text> : null}
      <PrimaryButton testID="ac-saque-revisar" title={saque?.ativo ? "Revisar mudança" : "Revisar e ligar"} loading={busy && !previa} onPress={revisar} />
      <Modal visible={!!previa} transparent animationType="fade" onRequestClose={() => setPrevia(null)}>
        <View style={{ flex: 1, backgroundColor: "rgba(15,23,42,0.55)", justifyContent: "center", padding: spacing.lg }}>
          <View style={[ui.card, { maxWidth: 480, width: "100%", alignSelf: "center" }]} testID="ac-saque-modal">
            <Text style={ui.h}>Confirme o saque automático</Text>
            <Text style={ui.t}>{previa?.resumo}</Text>
            <Text style={[ui.p, { color: colors.warning }]}>O dinheiro sairá sozinho da Conta Digital para essa chave. Confira se ela é sua.</Text>
            <PrimaryButton testID="ac-saque-confirmar" title="Confirmar" variant="danger" loading={busy} onPress={confirmar} />
            <PrimaryButton testID="ac-saque-cancelar" title="Voltar e corrigir" variant="outline" onPress={() => setPrevia(null)} />
          </View>
        </View>
      </Modal>
    </View>
  );
}
