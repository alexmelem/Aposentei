import { useEffect, useMemo, useState } from "react";
import { Pressable, ScrollView, Text, TextInput, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, spacing } from "@/src/theme";
import { GRUPOS_FINALIDADE, listarServicosParaPerfil, type PerfilAposentei } from "@/src/screens/AposenteiTelaServicosTrilha";
import { atalhosDoPerfil, FAMILIAS_EXTRAS, type Atalho, type PerfilEspaco } from "@/src/catalogoUnificado";
import { cs } from "./crm/estilo";
import { CatalogoIntegracoes } from "./CatalogoIntegracoes";
import { definirAlvo } from "@/src/utils/servicoAlvo";
import { api } from "@/src/utils/api";
import { BALOES_ADM, BALOES_JUD, type BalaoPrev } from "@/src/catalogoPrevidenciario";
import { moduloDesligado, servicoOculto, useLiberados } from "@/src/utils/liberados";

const balao = (b: BalaoPrev): ItemServico => ({ slug: b.slug, nome: b.nome, resumo: b.resumo, at: null, rota: `/espaco-servico/${b.base}`, tipo: "prev", especie: b.especie, base: b.base });

const PERFIL: Record<string, PerfilAposentei> = { escritorio: "escritorio_advogado", contabil: "contador", empresa: "empresa" };
// tipo de cada família de serviços (todos os perfis têm acesso a todos)
export const TIPOS = [{ id: "prev", titulo: "Previdenciários", icone: "account-clock-outline" }, { id: "cont", titulo: "Contábeis", icone: "calculator-variant-outline" }, { id: "adm", titulo: "Administrativos", icone: "briefcase-outline" }] as const;
const TIPO_FAMILIA: Record<string, string> = { vinculos_e_tempo: "prev", regras_e_revisao: "prev", beneficios_e_planejamento: "prev", defesa_e_parecer: "prev", pecas_judiciais: "prev", rotina_e_escritorio: "cont", folha_e_fiscalizacao: "cont" };
const ADM_SLUGS = new Set(["crm-clientes-e-casos", "rotina-administrativa-e-gestao", "acompanhamento-protocolos-e-retornos", "atualizacao-periodica-dados-bases"]);  // rotina do escritório
export type ItemServico = { slug: string; nome: string; resumo: string; at: Atalho | null; rota?: string; tipo: string; aba?: string; fiscal?: string; especie?: string; base?: string };
// serviços que abrem telas próprias (antes ficavam em "Ferramentas")
const PROPRIOS: ItemServico[] = [
  { slug: "cumprimento-sentenca", nome: "Cálculo de cumprimento de sentença", resumo: "A IA lê a sentença e os documentos do processo; o motor calcula o valor atualizado pelo Manual da JF e pelo CPC, com memória em PDF. 1 crédito por documento lido; o cálculo é uso livre.", at: null, rota: "/cumprimento-sentenca", tipo: "prev" },
  { slug: "ler-cnis-ppp", nome: "Ler CNIS e PPP", resumo: "Leitura do CNIS e do PPP com vínculos, salários e agentes nocivos.", at: null, rota: "/escritorio?aba=Tempo&docs=1", tipo: "prev" },
  { slug: "peca-administrativa-previdenciaria", nome: "Peça administrativa previdenciária", resumo: "Requerimento ou defesa no INSS montados a partir da análise do caso.", at: null, rota: "/espaco-servico/peca-administrativa-previdenciaria", tipo: "prev" },
  { slug: "recurso-administrativo-previdenciario", nome: "Recurso administrativo", resumo: "Recurso ao CRPS a partir da análise do caso. Envie a decisão do INSS para análise.", at: null, rota: "/espaco-servico/recurso-administrativo-previdenciario", tipo: "prev" },
  { slug: "parecer-exigencia-mob", nome: "Parecer sobre exigência e MOB", resumo: "Analisa a carta de exigência ou o MOB e indica o que responder e com quais documentos.", at: null, rota: "/espaco-servico/parecer-exigencia-mob", tipo: "prev" },
  { slug: "peca-judicial-previdenciaria", nome: "Peça judicial previdenciária", resumo: "Petição inicial a partir da análise do caso (minuta completa exige OAB).", at: null, rota: "/espaco-servico/peca-judicial-previdenciaria", tipo: "prev" },
  { slug: "recurso-judicial-previdenciario", nome: "Recurso judicial", resumo: "Recurso contra sentença ou decisão. Envie a decisão para análise.", at: null, rota: "/espaco-servico/recurso-judicial-previdenciario", tipo: "prev" },
  { slug: "preparacao-pericia", nome: "Orientação para perícia", resumo: "O que levar, como se preparar e o que o perito avalia.", at: null, rota: "/espaco-servico/preparacao-pericia", tipo: "prev" },
  { slug: "analise-documental", nome: "Análise documental", resumo: "Análise isolada de documentos: você declara o objetivo e o sistema guia a leitura.", at: null, rota: "/espaco-servico/analise-documental", tipo: "prev" },
  { slug: "peca-administrativa-fiscal", nome: "Peça administrativa fiscal", resumo: "Impugnação ou defesa no órgão fiscal a partir da análise do caso.", at: null, rota: "/espaco-servico/peca-administrativa-fiscal", tipo: "cont" },
  { slug: "peca-judicial-fiscal", nome: "Peça judicial fiscal", resumo: "Peça judicial em matéria fiscal (minuta completa exige OAB).", at: null, rota: "/espaco-servico/peca-judicial-fiscal", tipo: "cont" },
  { slug: "assinatura-digital", nome: "Envio para assinatura digital", resumo: "Manda contratos, procurações e declarações para assinar pelo Autentique (1 crédito por documento).", at: null, rota: "/office-assinaturas", tipo: "adm" },
  { slug: "guia-empresa", nome: "Guia de orientação da empresa", resumo: "Passo a passo de obrigações e documentos da empresa.", at: null, rota: "/office-empresa", tipo: "adm" },
  // serviços das integrações do app (abrem a tela da integração, sem precisar escolher cliente)
  { slug: "int-nfe", nome: "Emitir NF-e e NFC-e", resumo: "Nota de produto e cupom pela integração ACBr, com preencher igual à última.", at: null, tipo: "cont", aba: "Fiscal", fiscal: "nfe" },
  { slug: "int-nfse", nome: "NFS-e e guias do DAS", resumo: "Nota de serviço, cancelamento, DAS do Simples e lembrete antes do vencimento.", at: null, tipo: "cont", aba: "Fiscal", fiscal: "nfse" },
  { slug: "int-integra", nome: "Integra Contador (Receita)", resumo: "Situação fiscal, DAS, parcelamentos, declarações e caixa postal pela integração Serpro.", at: null, tipo: "cont", aba: "Fiscal", fiscal: "integra" },
  { slug: "int-esocial", nome: "eSocial", resumo: "Eventos de folha, admissões, afastamentos e retornos.", at: null, tipo: "cont", aba: "Fiscal", fiscal: "esocial" },
  { slug: "int-fgts", nome: "FGTS Digital", resumo: "Guias do FGTS, conferência e prazos.", at: null, tipo: "cont", aba: "Fiscal", fiscal: "fgts" },
  { slug: "int-acbr", nome: "Consultas ACBr", resumo: "CNPJ, CEP, situação de notas na SEFAZ e certificados.", at: null, tipo: "cont", aba: "Fiscal", fiscal: "acbr" },
  { slug: "int-resumo-fiscal", nome: "Resumo fiscal", resumo: "Notas emitidas, impostos do mês e pendências.", at: null, tipo: "cont", aba: "Fiscal", fiscal: "resumo" },
  { slug: "int-asaas", nome: "Financeiro (conta Asaas)", resumo: "Saldo, recebimentos, cobranças a receber e vencidas da conta Asaas do escritório.", at: null, tipo: "adm", aba: "Gestão" },
  { slug: "int-djen", nome: "Publicações do diário (DJEN)", resumo: "Publicações no nome do escritório ou do advogado com OAB, com prazo no Calendário.", at: null, tipo: "adm", aba: "Publicacoes" },
  { slug: "int-agenda", nome: "Calendário e prazos", resumo: "Compromissos, perícias, audiências e prazos, com aviso ao cliente.", at: null, tipo: "adm", aba: "Agenda" },
  { slug: "caso-por-codigo", nome: "Abrir caso de cliente por código", resumo: "Recebe o caso que o cliente compartilhou pelo app.", at: null, rota: "/office-transferencia", tipo: "adm" },
];
// cartão da trilha → serviço equivalente do catálogo de créditos
const EQUIV: Record<string, string> = {
  "ler-cnis-ppp": "leitura-cnis-ppp", "tempo-especial-e-ppp": "leitura-cnis-ppp", "leitura-cnis-e-vinculos": "leitura-cnis",
  "restituicao-contribuicao-acima-do-teto": "restituicao-teto", "isencao-ir-e-restituicao-doenca-grave": "isencao-ir-doenca-grave",
  "regras-transicao-e-vantajosidade": "simulacao-aposentadoria", "revisao-e-valores-nao-recebidos": "analise-revisao",
  "conferencia-correcao-e-entrega": "conferencia-pagamento", "recurso-pericia-e-parecer": "recurso-indeferimento",
  "declaracoes-e-documentos-caso": "procuracao", "acompanhamento-andamento-e-pedidos": "acompanhamento-caso",
  "peca-administrativa-previdenciaria": "peca-judicial-recurso", "recurso-administrativo-previdenciario": "peca-judicial-recurso",
  "peca-judicial-previdenciaria": "peca-judicial-recurso", "recurso-judicial-previdenciario": "peca-judicial-recurso", "parecer-exigencia-mob": "recurso-indeferimento",
  "peca-administrativa-fiscal": "peca-judicial-recurso", "peca-judicial-fiscal": "peca-judicial-recurso",
};
// cartões cujo custo depende do uso: texto curto no lugar do número
const CUSTO_TXT: Record<string, string> = {
  "analise-documental": "⚡ 1 por arquivo lido", "assinatura-digital": "⚡ 1 por documento", "int-integra": "⚡ 1 a cada 20 consultas",
  "consulta-situacao-fiscal": "⚡ 1 a cada 20 consultas", "consulta-debitos-e-parcelamentos": "⚡ 1 a cada 20 consultas", "consulta-declaracoes-e-obrigacoes": "⚡ 1 a cada 20 consultas",
  "consulta-documentos-fiscais": "⚡ 1 a cada 20 consultas", "emissao-consulta-comprovantes-guias": "⚡ 1 a cada 15 emissões", "emissao-fiscal-e-guias": "⚡ 1 a cada 15 emissões",
  "int-nfe": "⚡ 1 por nota acima da franquia", "int-nfse": "⚡ 1 por nota acima da franquia", "int-acbr": "⚡ só emissões", "int-fgts": "⚡ 1 por consulta",
  "int-esocial": "Conferência · uso livre", "int-resumo-fiscal": "Uso livre", "int-asaas": "Uso livre", "guia-empresa": "Uso livre",
  "crm-clientes-e-casos": "Uso livre", "rotina-administrativa-e-gestao": "Uso livre", "atualizacao-periodica-dados-bases": "Uso livre",
  "conferencia-lancamentos-movimentacoes": "Uso livre", "acompanhamento-protocolos-e-retornos": "Uso livre",
};
const custoRot = (v: number | string | undefined, slug: string) => CUSTO_TXT[slug] ?? (v === undefined ? "" : v ? `⚡ ${v} crédito${Number(v) > 1 ? "s" : ""}` : "Uso livre");

export const perfilDoKind = (kind: string): PerfilAposentei => PERFIL[kind] || "escritorio_advogado";

/** Catálogo de serviços igual em toda parte (aba Serviços do escritório e página inicial): Previdenciários, Contábeis e Administrativos, busca e carrossel por família. */
export function CatalogoServicos({ kind, tipoInicial, onTocar, destaque, desativado, idPrefixo = "office", semIntegracoes, soFamilias }: {
  semIntegracoes?: boolean; soFamilias?: string[]; kind: string; tipoInicial?: string; onTocar: (sv: ItemServico) => void; destaque?: string; desativado?: boolean; idPrefixo?: string;
}) {
  const perfil = perfilDoKind(kind);
  const lib = useLiberados(["escritorio", "contabil", "empresa"].includes(kind));  // dez/2026: só o que o perfil tem liberado aparece
  const aparece = (x: ItemServico) => !servicoOculto(lib, EQUIV[x.slug], x.base, x.slug) && !(x.aba === "Publicacoes" && moduloDesligado(lib, "djen")) && !(x.aba === "Fiscal" && moduloDesligado(lib, "notas"));
  const [busca, setBusca] = useState("");
  const [tipo, setTipo] = useState<string>(tipoInicial && TIPOS.some((t) => t.id === tipoInicial) ? tipoInicial : "prev");
  const servicos = useMemo(() => listarServicosParaPerfil(perfil, busca), [perfil, busca]);
  const [cred, setCred] = useState<Record<string, number | string>>({});  // créditos de cada serviço, mostrados no cartão
  useEffect(() => {
    api<{ itens: { slug: string; creditos: number }[] }>(`/catalogo?perfil=${kind === "empresa" ? "empresa" : "escritorio"}`)
      .then((r) => {
        const base: Record<string, number> = Object.fromEntries(r.itens.map((i) => [i.slug, i.creditos]));
        const eq: Record<string, number> = { ...base, ...Object.fromEntries(Object.entries(EQUIV).filter(([, b]) => base[b] !== undefined).map(([a, b]) => [a, base[b]])) };
        [...BALOES_ADM, ...BALOES_JUD].forEach((x) => { if (eq[x.base] !== undefined) eq[x.slug] = eq[x.base]; });
        setCred(eq);
      }).catch(() => {});
  }, [kind]);
  const atalhos = useMemo(() => atalhosDoPerfil((["escritorio", "contabil", "empresa"].includes(kind) ? kind : "escritorio") as PerfilEspaco, busca), [kind, busca]);
  const t = busca.trim().toLowerCase();
  const filtra = (xs: BalaoPrev[]) => (kind === "escritorio" ? xs : []).filter((x) => !t || x.nome.toLowerCase().includes(t)).map(balao);
  const familias = [
    { id: "prev-adm", titulo: "Requerimentos administrativos (INSS)", tipo: "prev", itens: filtra(BALOES_ADM) },
    { id: "prev-jud", titulo: "Ações judiciais previdenciárias", tipo: "prev", itens: filtra(BALOES_JUD) },
    ...GRUPOS_FINALIDADE.map((g) => ({ id: g.id as string, titulo: g.titulo, tipo: TIPO_FAMILIA[g.id] || "prev", itens: servicos.filter((x) => x.grupo === g.id && !ADM_SLUGS.has(x.slug)).map((x) => ({ slug: x.slug, nome: x.nome, resumo: x.resumoDemanda, at: null, tipo: TIPO_FAMILIA[g.id] || "prev" } as ItemServico)) })),
    { id: "rotina-adm", titulo: "Rotina do escritório", tipo: "adm", itens: servicos.filter((x) => ADM_SLUGS.has(x.slug)).map((x) => ({ slug: x.slug, nome: x.nome, resumo: x.resumoDemanda, at: null, tipo: "adm" } as ItemServico)) },
    ...FAMILIAS_EXTRAS.map((f) => ({ id: f.id as string, titulo: f.titulo, tipo: TIPO_FAMILIA[f.id] || "prev", itens: atalhos.filter((a) => a.familia === f.id).map((a) => ({ slug: a.slug, nome: a.nome, resumo: a.resumo, at: a, tipo: TIPO_FAMILIA[f.id] || "prev" } as ItemServico)) })),
    { id: "proprios-prev", titulo: "Peças, recursos, pareceres e análises", tipo: "prev", itens: PROPRIOS.filter((x) => x.tipo === "prev" && (!t || x.nome.toLowerCase().includes(t))) },
    { id: "integracoes-cont", titulo: "Integrações contábeis e fiscais", tipo: "cont", itens: PROPRIOS.filter((x) => x.aba && x.tipo === "cont" && (!t || x.nome.toLowerCase().includes(t))) },
    { id: "integracoes-adm", titulo: "Integrações do escritório", tipo: "adm", itens: PROPRIOS.filter((x) => x.aba && x.tipo === "adm" && (kind === "escritorio" || x.aba !== "Publicacoes") && (!t || x.nome.toLowerCase().includes(t))) },
    { id: "proprios-cont", titulo: "Peças fiscais", tipo: "cont", itens: PROPRIOS.filter((x) => !x.aba && x.tipo === "cont" && (!t || x.nome.toLowerCase().includes(t))) },
    { id: "proprios-adm", titulo: "Documentos e rotina do escritório", tipo: "adm", itens: PROPRIOS.filter((x) => !x.aba && x.tipo === "adm" && (!t || x.nome.toLowerCase().includes(t))) },
  ].map((f) => ({ ...f, itens: f.itens.filter(aparece) })).filter((f) => f.itens.length && !(semIntegracoes && f.id.startsWith("integracoes")));  // apoio não usa Fiscal, Financeiro nem Publicações
  // área "Peças e análises": só as famílias pedidas, de todos os tipos, um cartão por serviço (em grade)
  const vis = soFamilias ? familias.filter((f) => soFamilias.includes(f.id)) : familias.filter((f) => t || f.tipo === tipo);
  const grade = !!soFamilias;
  const p = idPrefixo;
  return (
    <View style={{ gap: spacing.sm }}>
      {!grade ? <View style={{ flexDirection: "row", gap: spacing.xs, flexWrap: "wrap" }} accessibilityRole="tablist" testID={`${p}-tipos`}>
        {TIPOS.filter((x) => x.id === "cont" || familias.some((f) => f.tipo === x.id)).map((x) => { const on = tipo === x.id; return (
          <Pressable key={x.id} onPress={() => setTipo(x.id)} testID={`${p}-tipo-${x.id}`} accessibilityRole="tab" accessibilityState={{ selected: on }} aria-selected={on}
            style={{ flexDirection: "row", alignItems: "center", gap: 6, minHeight: 48, paddingHorizontal: spacing.md, borderRadius: 24, borderWidth: 1.5, borderColor: colors.brandPrimary, backgroundColor: on ? colors.brandPrimary : colors.surface }}>
            <MaterialCommunityIcons name={x.icone as any} size={20} color={on ? colors.onBrandPrimary : colors.brandPrimary} />
            <Text style={{ fontWeight: "800", color: on ? colors.onBrandPrimary : colors.brandPrimary }}>{x.titulo}</Text>
          </Pressable>); })}
      </View> : null}
      <TextInput value={busca} onChangeText={setBusca} placeholder="Buscar serviço" placeholderTextColor={colors.muted} testID={`${p}-servicos-busca`}
        style={{ minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: 10, paddingHorizontal: spacing.md, color: colors.onSurface, backgroundColor: colors.surface }} />
      {vis.length === 0 ? <Text style={cs.p} testID={`${p}-servicos-vazio`}>Nenhum serviço encontrado{t ? ` para “${busca}”` : ""}.</Text> : null}
      {tipo === "cont" && !semIntegracoes && !t && !grade ? (
        <CatalogoIntegracoes idPrefixo={`${p}-intcat`} onAbrir={(fiscal, nome) => desativado ? definirAlvo("") : onTocar({ slug: `int-${fiscal}`, nome, resumo: "", at: null, tipo: "cont", aba: "Fiscal", fiscal })} />
      ) : null}
      <View style={{ gap: spacing.md }} testID={`${p}-servicos-lista`}>
        {vis.map((f) => (
          <View key={f.id} style={{ gap: spacing.xs }} testID={`${p}-familia-${f.id}`}>
            <Text style={{ fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface }}>{f.titulo} · {f.itens.length}</Text>
            <ScrollView horizontal={!grade} scrollEnabled={!grade} showsHorizontalScrollIndicator={!grade} contentContainerStyle={[{ gap: spacing.sm, paddingBottom: spacing.xs }, grade && { flexDirection: "row", flexWrap: "wrap" }]} testID={`${p}-carrossel-${f.id}`}>
              {f.itens.map((sv) => (
                <Pressable key={sv.slug} onPress={() => onTocar(sv)} disabled={desativado} testID={`${p}-servico-${sv.slug}`} accessibilityRole="button" accessibilityLabel={sv.nome}
                  style={({ pressed }) => [{ width: grade ? undefined : 260, flexGrow: grade ? 1 : 0, flexBasis: grade ? 260 : undefined, maxWidth: grade ? 420 : undefined, minHeight: 150, padding: spacing.md, borderRadius: 12, borderWidth: 1.5, borderColor: destaque === sv.slug ? colors.brandPrimary : colors.border, backgroundColor: colors.surfaceSecondary, gap: 4 }, pressed && { opacity: 0.8 }]}>
                  <Text style={{ color: colors.onSurface, fontWeight: "800" }} numberOfLines={2}>{sv.nome}</Text>
                  <Text style={cs.p} numberOfLines={5}>{sv.resumo}</Text>
                  <View style={{ marginTop: "auto", flexDirection: "row", alignItems: "center", justifyContent: "space-between", gap: spacing.xs }}>
                    {custoRot(cred[sv.slug], sv.slug) ? <Text style={{ flexShrink: 1, fontSize: 13, fontWeight: "800", color: custoRot(cred[sv.slug], sv.slug).startsWith("⚡") ? colors.onSurface : colors.success }} testID={`${p}-cred-${sv.slug}`}>{custoRot(cred[sv.slug], sv.slug)}</Text> : <View />}
                    <Text style={{ color: colors.brandPrimary, fontWeight: "800" }}>Abrir ›</Text>
                  </View>
                </Pressable>
              ))}
            </ScrollView>
          </View>
        ))}
      </View>
    </View>
  );
}
