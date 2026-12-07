import { useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View, useWindowDimensions } from "react-native";
import { useRouter } from "expo-router";
import AsyncStorage from "@react-native-async-storage/async-storage";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { RegistroForm, registroErro } from "./RegistroForm";

type Cat = "escritorio" | "contabil" | "empresa";
// Textos literais do Primeiro Ato v1.0 (Seção 3 e pedido mínimo por tipo de espaço)
const OPCOES: { k: Cat; t: string; apoio: string; linhas: string[] }[] = [
  { k: "escritorio", t: "Casos de clientes", apoio: "Leitura de CNIS, revisão de benefício e recursos", linhas: ["Leitura de CNIS", "Revisão de benefício e recursos"] },
  { k: "contabil", t: "Empresas e folha", apoio: "Conferência de folha, retenção e passivo previdenciário", linhas: ["Conferência de folha e retenção", "Passivo previdenciário"] },
  { k: "empresa", t: "Minha empresa", apoio: "Risco por função, auto de infração e passivo", linhas: ["Risco por função", "Auto de infração e passivo"] },
];
const PEDIDO: Record<Cat, { titulo: string; apoio: string }> = {
  escritorio: { titulo: "Como se chama o seu escritório?", apoio: "Você pode convidar a equipe depois." },
  contabil: { titulo: "Como se chama o seu escritório contábil?", apoio: "O registro é declarado por você. O sistema não consulta o conselho." },
  empresa: { titulo: "Qual é a empresa?", apoio: "O CNPJ é opcional e declarado por você. O sistema não consulta a Receita." },
};
const ERR: Record<string, string> = { cnpj_invalido: "Confira o CNPJ: são 14 números (ou deixe em branco).", nome_obrigatorio: "Informe o nome.", registro_obrigatorio: "Declare o registro para criar o espaço contábil." };

/** Tela de primeiro ato: não pergunta profissão, não mostra preço, plano nem crédito; o caminho escolhido cria o espaço. */
export function PrimeiroAto({ onCriado, reduzido, onCancelar, inicial }: { onCriado: () => void; reduzido?: boolean; onCancelar?: () => void; inicial?: string }) {
  const router = useRouter();
  const { width } = useWindowDimensions();
  const wide = width >= 900;
  const [cat, setCat] = useState<Cat | null>((inicial as Cat) || null);  // vem da escolha do primeiro acesso
  const [nome, setNome] = useState("");
  const [cnpj, setCnpj] = useState("");
  const [busy, setBusy] = useState(false);
  const [comCrc, setComCrc] = useState(false);  // CRC é declaratório e opcional
  const [erro, setErro] = useState<string | null>(null);
  const [convidado, setConvidado] = useState(false);
  const [codigo, setCodigo] = useState("");
  const [pend, setPend] = useState<{ token: string; nome: string }[]>([]);

  useEffect(() => {
    api<any[]>("/convites-pendentes").then(async (l) => {
      const out = await Promise.all((l || []).map(async (c) => { const v = await api<any>(`/convites/${c.token}`).catch(() => null); return v?.estado === "valido" ? { token: c.token, nome: v.escritorio } : null; }));
      setPend(out.filter(Boolean) as any);
    }).catch(() => {});
  }, []);

  const criar = async (registro?: any) => {
    if (!cat) return;
    setBusy(true); setErro(null);
    try { await api("/espacos", { method: "POST", body: JSON.stringify({ catalogo: cat, nome, cnpj, registro }) });
      const volta = await AsyncStorage.getItem("apos_login");  // veio do link de teste grátis: volta para ativar
      if (volta?.startsWith("/teste/")) { router.replace(volta as any); return; }
      onCriado(); }
    catch (e: any) {
      const m = String(e?.message || "");
      setErro(ERR[m] || registroErro(m) || "Não foi possível criar agora. Confira os dados.");
    } finally { setBusy(false); }
  };

  if (cat) {
    const p = PEDIDO[cat];
    const podeBasico = nome.trim().length >= 2;
    return (
      <View style={[s.wrap, s.form]} testID={`primeiro-ato-pedido-${cat}`}>
        <Pressable testID="primeiro-ato-voltar" onPress={() => { setCat(null); setErro(null); }} accessibilityRole="button" accessibilityLabel="Voltar" style={s.back}>
          <MaterialCommunityIcons name="arrow-left" size={28} color={colors.onSurface} />
        </Pressable>
        <Text style={s.h2} accessibilityRole="header">{p.titulo}</Text>
        <Text style={s.lead}>{p.apoio}</Text>
        {cat === "empresa" ? (<>
          <Text style={s.lbl}>Nome da empresa</Text>
          <TextInput testID="espaco-nome" value={nome} onChangeText={setNome} placeholder="Como a empresa aparece no Aposentei" placeholderTextColor={colors.muted} style={s.input} />
          <Text style={s.lbl}>CNPJ (opcional)</Text>
          <TextInput testID="espaco-cnpj" value={cnpj} onChangeText={setCnpj} keyboardType="number-pad" placeholder="00.000.000/0000-00" placeholderTextColor={colors.muted} style={s.input} />
        </>) : (<>
          <Text style={s.lbl}>Nome</Text>
          <TextInput testID="espaco-nome" value={nome} onChangeText={setNome} placeholder={cat === "contabil" ? "Nome do escritório contábil" : "Nome do escritório"} placeholderTextColor={colors.muted} style={s.input} />
          <Text style={s.lbl}>CNPJ (opcional)</Text>
          <TextInput testID="espaco-cnpj" value={cnpj} onChangeText={setCnpj} keyboardType="number-pad" placeholder="00.000.000/0000-00" placeholderTextColor={colors.muted} style={s.input} />
        </>)}
        {cat === "contabil" && comCrc ? (
          <>
            {podeBasico ? <RegistroForm tipoFixo="CRC" salvarTitulo="Salvar declaração e criar espaço" busy={busy} erro={erro} onSalvar={(r) => criar(r)} /> : <Text style={s.small}>Depois do nome, declare o registro profissional.</Text>}
            <Pressable testID="espaco-crc-agora-nao" onPress={() => setComCrc(false)} style={{ minHeight: 44, justifyContent: "center" }} accessibilityRole="button">
              <Text style={[s.small, { color: colors.brandPrimary, fontWeight: "700" }]}>Agora não, criar sem CRC</Text>
            </Pressable>
          </>
        ) : (<>
          {cat === "contabil" ? <Pressable testID="espaco-declarar-crc" onPress={() => setComCrc(true)} style={{ minHeight: 44, justifyContent: "center" }} accessibilityRole="button">
            <Text style={[s.small, { color: colors.brandPrimary, fontWeight: "700" }]}>Declarar o CRC agora (opcional)</Text>
          </Pressable> : null}
          {erro ? <Text style={[s.small, { color: colors.error }]} testID="espaco-erro">{erro}</Text> : null}
          <Pressable testID="espaco-criar" disabled={!podeBasico || busy} onPress={() => criar()} accessibilityRole="button" style={[s.btn, (!podeBasico || busy) && { opacity: 0.5 }]}>
            <Text style={s.btnT}>{busy ? "Criando..." : "Criar espaço"}</Text>
          </Pressable>
        </>)}
      </View>
    );
  }

  return (
    <View style={[s.wrap, wide && { alignItems: "center" }]} testID="primeiro-ato">
      {pend.map((c) => (
        <Pressable key={c.token} testID="primeiro-ato-convite-faixa" onPress={() => router.push(`/convite/${c.token}` as any)} accessibilityRole="button" style={s.faixa}>
          <Text style={[s.lbl, { flex: 1 }]}>Você foi convidado para o espaço {c.nome}.</Text>
          <Text style={s.linkT}>Aceitar convite</Text>
        </Pressable>
      ))}
      <Text style={[s.h1, wide && { textAlign: "center", fontSize: 44 }]} accessibilityRole="header">Com o que você vai trabalhar?</Text>
      <Text style={[s.lead, wide && { textAlign: "center" }]}>Escolha o primeiro serviço. O espaço de trabalho é criado a partir dele.</Text>
      <View style={[s.cards, wide && { flexDirection: "row", alignItems: "stretch", width: "100%" }]}>
        {OPCOES.map((o) => (
          <Pressable key={o.k} testID={`primeiro-ato-${o.k}`} onPress={() => setCat(o.k)} accessibilityRole="button" accessibilityLabel={`${o.t}. ${o.apoio}`}
            style={({ pressed }) => [s.card, wide && s.cardWide, pressed && { borderColor: colors.brandPrimary }]}>
            {wide ? (<>
              <Text style={s.cardT}>{o.t}</Text>
              <View style={{ gap: 4, flexGrow: 1 }}>{o.linhas.map((l) => <Text key={l} style={s.cardS}>{l}</Text>)}</View>
              <Text style={s.linkT}>Começar por aqui</Text>
            </>) : (
              <View style={s.cardRow}>
                <View style={{ flex: 1, gap: 4 }}><Text style={s.cardT}>{o.t}</Text><Text style={s.cardS}>{o.apoio}</Text></View>
                <MaterialCommunityIcons name="chevron-right" size={28} color={colors.muted} />
              </View>
            )}
          </Pressable>
        ))}
      </View>
      {convidado ? (
        <View style={[s.form, { width: "100%" }]}>
          <Text style={s.lbl}>Código do convite</Text>
          <TextInput testID="office-code" value={codigo} onChangeText={setCodigo} autoCapitalize="none" placeholder="Cole o código ou abra o link do e-mail" placeholderTextColor={colors.muted} style={s.input} />
          <Pressable testID="office-accept" disabled={codigo.trim().length < 20} onPress={() => router.push(`/convite/${codigo.trim()}` as any)} accessibilityRole="button" style={[s.btn, codigo.trim().length < 20 && { opacity: 0.5 }]}>
            <Text style={s.btnT}>Abrir convite</Text>
          </Pressable>
        </View>
      ) : (
        <Pressable testID="primeiro-ato-convidado" onPress={() => setConvidado(true)} accessibilityRole="button" style={s.link}>
          <Text style={s.linkT}>Fui convidado para uma equipe</Text>
        </Pressable>
      )}
      {reduzido && onCancelar ? <Pressable testID="primeiro-ato-cancelar" onPress={onCancelar} style={s.link}><Text style={s.linkMuted}>Cancelar</Text></Pressable> : null}
    </View>
  );
}

const s = StyleSheet.create({
  wrap: { gap: spacing.md, width: "100%" },
  form: { maxWidth: 560, alignSelf: "center", width: "100%" },
  back: { minWidth: 44, minHeight: 44, justifyContent: "center" },
  h1: { fontSize: 34, lineHeight: 42, fontWeight: "800", color: colors.onSurface, marginTop: spacing.md },
  h2: { fontSize: 28, lineHeight: 36, fontWeight: "800", color: colors.onSurface },
  lead: { fontSize: fontSize.base, lineHeight: 26, color: colors.muted },
  cards: { gap: spacing.md, marginTop: spacing.md },
  card: { padding: spacing.lg, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary, minHeight: 96 },
  cardWide: { flex: 1, minHeight: 240, gap: spacing.md },
  cardRow: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  cardT: { fontSize: 24, fontWeight: "700", color: colors.onSurface },
  cardS: { fontSize: fontSize.base, lineHeight: 24, color: colors.muted },
  faixa: { flexDirection: "row", flexWrap: "wrap", alignItems: "center", gap: spacing.sm, padding: spacing.md, minHeight: 56, borderRadius: radius.md, backgroundColor: colors.brandTertiary, width: "100%" },
  link: { minHeight: 48, justifyContent: "center", alignSelf: "center" },
  linkT: { fontSize: fontSize.base, fontWeight: "600", color: colors.brandPrimary },
  linkMuted: { fontSize: fontSize.base, color: colors.muted },
  lbl: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  input: { minHeight: 56, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, paddingHorizontal: spacing.md, fontSize: fontSize.base, color: colors.onSurface },
  small: { fontSize: fontSize.sm, lineHeight: 22, color: colors.muted },
  btn: { minHeight: 56, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
});
