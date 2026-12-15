import { ExcluirEspaco } from "@/src/components/office/ExcluirEspaco";
import { IntegraContadorCard } from "@/src/components/office/IntegraContadorCard";
import { GestaoCard } from "@/src/components/office/GestaoCard";
import { EmpresaVisao } from "@/src/components/office/EmpresaVisao";
import { useAuth } from "@/src/utils/auth";
import { PaginaCard } from "@/src/components/office/PaginaCard";
import { useCallback, useRef, useState } from "react";
import { Pressable, ScrollView, StyleSheet, Text, TextInput, View, useWindowDimensions } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { useFocusEffect, useLocalSearchParams, useRouter } from "expo-router";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { BillingCard } from "@/src/components/office/BillingCard";
import { ConflictPanel } from "@/src/components/office/ConflictPanel";
import { BrandCard } from "@/src/components/office/BrandCard";
import { PrimeiroAto } from "@/src/components/office/PrimeiroAto";
import { EspacoSeletor } from "@/src/components/office/EspacoSeletor";
import { PainelEspaco } from "@/src/components/office/PainelEspaco";
import { msgErro } from "@/src/utils/erro";
import { QuizPerfil } from "@/src/components/home/QuizPerfil";
import { ClientesServicos } from "@/src/components/office/ClientesServicos";
import { PainelInicio } from "@/src/components/office/PainelInicio";
import { ServicosEspaco } from "@/src/components/office/ServicosEspaco";
import { compraNoApp } from "@/src/utils/compras";
import { CrmEscritorio, CrmInicio } from "@/src/components/office/crm/CrmEscritorio";
import { DjenCard } from "@/src/components/office/DjenCard";
import { DjenCalendario } from "@/src/components/office/DjenCalendario";
import { SuporteIA } from "@/src/components/SuporteIA";
import { FiscalResumo } from "@/src/components/office/FiscalResumo";
import { AcbrConsole } from "@/src/components/office/AcbrConsole";
import { NfeGuiada } from "@/src/components/office/NfeGuiada";
import { FontesTema, OfficialBanner } from "@/src/components/OfficialNotice";

const ROLES = ["advogado", "apoio", "compliance", "contabil"] as const;
const ERR: Record<string, string> = {
  so_proprietario: "Só o proprietário pode fazer isso.", apoio_sem_conteudo: "O papel Apoio não pode registrar conteúdo de análise.",
  ja_convidado: "Esse e-mail já foi convidado.", convite_invalido: "Código inválido, vencido ou de outro e-mail.", membro_nao_encontrado: "Usuário não encontrado.",
  sem_permissao: "Seu papel não permite esta ação.", acesso_recusado: "Seu papel não permite esta ação.",
};
const TABS = ["Carteira", "CRM", "Gestão", "Fiscal", "Clientes", "Casos", "Serviços", "Equipe", "Conta"] as const;
type Aba = (typeof TABS)[number];
// Correção v3.0: áreas da barra por perfil; Atendimento/Clientes têm sub-abas. Equipe e Ajustes ficam atrás do avatar (Ajustes).
const AREAS: Record<string, [string, string, Aba[]][]> = {
  escritorio: [["Início", "home-outline", ["Carteira"]], ["Atendimento", "account-group-outline", ["CRM", "Clientes", "Casos"]], ["Serviços", "toolbox-outline", ["Serviços"]], ["Financeiro", "cash-multiple", ["Gestão"]]],
  contabil: [["Início", "home-outline", ["Carteira"]], ["Serviços", "toolbox-outline", ["Serviços"]], ["Clientes", "account-group-outline", ["Clientes", "CRM", "Casos"]], ["Fiscal", "file-document-outline", ["Fiscal"]]],
  empresa: [["Início", "home-outline", ["Carteira"]], ["Serviços", "toolbox-outline", ["Serviços"]], ["Clientes", "account-group-outline", ["Clientes", "CRM", "Casos"]], ["Fiscal", "file-document-outline", ["Fiscal"]], ["Financeiro", "cash-multiple", ["Gestão"]]],
};
const SUB_LABEL: Record<string, string> = { CRM: "CRM", Clientes: "Clientes", Casos: "Casos" };
const ROLE_LABEL: Record<string, string> = { proprietario: "Proprietário", advogado: "Advogado", apoio: "Apoio", compliance: "Compliance", contabil: "Contábil" };

/** Etapa 1: escritório (ou contábil/empresa), equipe com papéis fechados e clientes isolados por escritório. */
export default function Escritorio() {
  const insets = useSafeAreaInsets();
  const [mine, setMine] = useState<any[] | null>(null);
  const [d, setD] = useState<any>(null);
  const [clients, setClients] = useState<any[]>([]);
  const router = useRouter();
  const [inv, setInv] = useState({ email: "", role: "apoio" as string });
  const [cli, setCli] = useState({ name: "", contact: "" });
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [cur, setCur] = useState<string | null>(null);
  const [lastCode, setLastCode] = useState<string | null>(null);
  const [cases, setCases] = useState<any[]>([]);
  const [caseTitle, setCaseTitle] = useState("");
  const [caseCli, setCaseCli] = useState<string | null>(null);
  const [proto, setProto] = useState<any>(null);
  const [check, setCheck] = useState<Record<string, boolean>>({});
  const [tab, setTab] = useState<Aba>("Carteira");
  const [novoCli, setNovoCli] = useState(false);
  const [q, setQ] = useState("");
  const [outro, setOutro] = useState(false);
  const { perfil: perfilParam, servico: servicoParam } = useLocalSearchParams<{ perfil?: string; servico?: string }>();
  const { user: eu } = useAuth() as any;
  const perfilIni = perfilParam || (["escritorio", "contabil", "empresa"].includes(eu?.perfil_inicial) ? eu.perfil_inicial : undefined);  // não pergunta de novo o que já foi escolhido
  const [encerrado, setEncerrado] = useState(false);
  // veio de "Serviços dos outros perfis" sem espaço desse tipo: mostra a criação e depois abre o serviço
  const faltaEspaco = !!(servicoParam && perfilParam && mine && mine.length && !mine.some((m: any) => m.kind === perfilParam));
  const [servicos, setServicos] = useState<any[]>([]);
  const [rk, setRk] = useState(0);
  const seqRef = useRef(0);
  const { width } = useWindowDimensions();
  const wide = width >= 900;
  const match = (t?: string) => !q.trim() || String(t || "").toLowerCase().includes(q.trim().toLowerCase());
  const oh = (id: string | null) => (id ? { headers: { "X-Office-Id": id } } : {});

  const [assento, setAssento] = useState<string | null>(null);
  const [gestIni, setGestIni] = useState<{ aba: string; tipo?: string; k: number } | null>(null);
  const load = useCallback(async () => {
    setAssento(null);
    try {
      const seq = ++seqRef.current;  // descarta respostas de uma troca anterior (evita lista do espaço antigo)
      const m = await api<any[]>("/offices/mine"); setMine(m);
      const esp = m.length ? await api<any>("/espacos").catch(() => null) : null;
      const id = esp?.espacos?.find((e: any) => e.atual)?.office_id || m[0]?.office_id || null;  // o espaço ativo vem da sessão
      setCur(id);
      if (id) {
        setD(await api<any>("/office/members", oh(id))); setClients(await api<any[]>("/office/clients", oh(id)));
        setCases(await api<any[]>("/office/cases", oh(id))); api<any>("/protocolos").then(setProto).catch(() => {});
      } else { setD(null); setClients([]); setCases([]); }
      if (id) api<any>("/espaco/servicos").then((r) => { if (seq === seqRef.current) setServicos(r.servicos); }).catch(() => setServicos([]));
    } catch (e: any) {
      const m = String(e?.message || "");
      if (m === "vinculo_encerrado") { setEncerrado(true); setCur(null); }
      else if (m.includes("AS-01")) setAssento(msgErro(e, "Todos os usuários do plano do seu escritório estão conectados."));  // barrado pelo limite: não é "sem escritório"
      else setMine([]);
    }
  }, [cur]);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  const run = async (fn: () => Promise<any>, ok: string, after?: (r: any) => void) => {
    setBusy(true); setMsg(null);
    try { const r = await fn(); after?.(r); setMsg({ ok: true, t: ok }); await load(); }
    catch (e: any) { setMsg({ ok: false, t: ERR[String(e?.message || "")] || "Não foi possível agora. Confira os dados." }); }
    finally { setBusy(false); }
  };

  const owner = d?.role === "proprietario";
  const abrirFuncao = (slug: string) => {  // funções do espaço listadas em Serviços abrem a área certa
    const k = d?.office?.kind;
    const ir = (t: Aba, aba?: string) => { if (aba) setGestIni({ aba, k: Date.now() }); setTab(t); };
    if (slug === "emissao-nfse") return k === "escritorio" ? ir("Gestão", "nfse") : ir("Fiscal", "nfse");
    if (slug === "integra-contador" || slug === "consulta-receita") return ir("Fiscal");
    if (slug === "gestao-caixa") return k === "contabil" ? ir("Fiscal", "fin") : ir("Gestão", "fin");
    if (slug === "relatorio-pendencias") return ir("Casos");
    return ir("CRM");  // honorários e procuração ficam na ficha do cliente, no CRM
  };
  const formCli = (foco: boolean) => (
    <>
      <Text style={styles.h}>Novo cliente</Text>
      <TextInput testID="office-client-name" autoFocus={foco} style={styles.input} value={cli.name} onChangeText={(v) => setCli({ ...cli, name: v })} placeholder="Nome do cliente" placeholderTextColor={colors.muted} />
      <TextInput testID="office-client-contact" style={styles.input} value={cli.contact} onChangeText={(v) => setCli({ ...cli, contact: v })} placeholder="Telefone com DDD ou e-mail" placeholderTextColor={colors.muted} />
      <PrimaryButton testID="office-client-add" title="Adicionar cliente" variant="outline" loading={busy} disabled={cli.name.trim().length < 2}
        onPress={() => run(() => api("/office/clients", { method: "POST", body: JSON.stringify(cli), ...oh(cur) }), "Cliente adicionado.", () => { setCli({ name: "", contact: "" }); setNovoCli(false); })} />
      {foco ? <Pressable testID="clientes-form-cancelar" onPress={() => setNovoCli(false)} style={{ minHeight: 44, justifyContent: "center", alignItems: "center" }} accessibilityRole="button"><Text style={styles.small}>Cancelar</Text></Pressable> : null}
    </>
  );

  return (
    <View style={styles.root}>
      <ScreenHeader title={(d?.office?.kind || perfilParam || eu?.perfil_inicial) === "contabil" ? "Minha contabilidade" : (d?.office?.kind || perfilParam || eu?.perfil_inicial) === "empresa" ? "Minha empresa" : "Meu escritório"} onBack={() => router.replace("/(tabs)/profile" as any)}
        acao={tab === "Conta" ? { texto: "Trocar perfil", icone: "account-switch-outline", testID: "office-trocar-perfil", onPress: () => router.push("/perfil-inicial" as any) }
          : { texto: "Ajustes", icone: "account-cog-outline", testID: "office-ajustes", onPress: () => setTab("Conta") }} />
      {d && !faltaEspaco ? (
        <View style={styles.bar}>
          <View style={[styles.barIn, wide && { flexDirection: "row", alignItems: "center" }]}>
            {tab === "Casos" ? <View style={[styles.search, wide && { flex: 1, minWidth: 280, maxWidth: 520 }]}>
              <MaterialCommunityIcons name="magnify" size={22} color={colors.muted} />
              <TextInput testID="office-search" value={q} onChangeText={setQ} placeholder="Buscar caso" placeholderTextColor={colors.muted} style={styles.searchIn} />
            </View> : null}
            {(() => {
              const areas = (AREAS[d?.office?.kind] || AREAS.escritorio).filter(([, , ts]) => d?.role !== "apoio" || !ts.some((t) => t === "Gestão" || t === "Fiscal"));
              const atual = areas.find(([, , ts]) => ts.includes(tab));
              const abas = areas.map(([nome, icone, ts]) => {
                const on = atual?.[0] === nome;
                return (
                  <Pressable key={nome} testID={`office-tab-${ts[0]}`} onPress={() => setTab(ts[0])} accessibilityRole="tab" accessibilityState={{ selected: on }} style={[styles.tab, { flexGrow: 1, justifyContent: "center", minWidth: nome.length * 9 + 56 }, on && styles.tabOn]}>
                    <MaterialCommunityIcons name={icone as any} size={18} color={on ? colors.onBrandPrimary : colors.muted} />
                    <Text style={[styles.tabT, on && styles.tabTOn]}>{nome}</Text>
                  </Pressable>
                );
              });
              const subs = atual && atual[2].length > 1 ? atual[2] : null;
              return <View style={{ flex: 1, gap: spacing.sm }}>
                <View style={[styles.tabs, { flexWrap: "wrap" }]}>{abas}</View>
                {subs ? <View style={[styles.tabs, { flexWrap: "wrap" }]} testID="office-subabas">{subs.map((t) => (
                  <Pressable key={t} testID={`office-tab-${t}`} onPress={() => setTab(t)} accessibilityRole="tab" accessibilityState={{ selected: tab === t }}
                    style={[styles.tab, { flexGrow: 1, justifyContent: "center", minHeight: 44 }, tab === t && { borderColor: colors.brandPrimary, borderWidth: 2 }]}>
                    <Text style={[styles.tabT, tab === t && { color: colors.brandPrimary, fontWeight: "800" }]}>{SUB_LABEL[t]}</Text>
                  </Pressable>
                ))}</View> : null}
              </View>;  // web e celular: as abas dividem a linha inteira (quebram de linha, nunca a palavra)
            })()}
          </View>
        </View>
      ) : null}
      <ScrollView contentContainerStyle={{ padding: wide ? spacing.xl : spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl, width: "100%", maxWidth: 1800, alignSelf: "center" }}>
        {msg ? <Text testID="office-msg" style={[styles.t, { color: msg.ok ? colors.success : colors.error, fontWeight: "700" }]}>{msg.t}</Text> : null}
        {assento ? (
          <View style={styles.card} testID="office-assento-bloqueado">
            <Text style={[styles.t, { color: colors.error, fontWeight: "700" }]}>{assento}</Text>
            <PrimaryButton testID="office-assento-tentar" title="Tentar de novo" onPress={() => { setRk((x: number) => x + 1); load(); }} />
          </View>
        ) : null}
        {mine && mine.length && !outro && !faltaEspaco ? (
          <EspacoSeletor recarregar={rk} sujo={!!(cli.name || caseTitle || inv.email)} onTrocou={(id) => { setCli({ name: "", contact: "" }); setCaseTitle(""); setTab("Carteira"); setCur(id); }} onAbrirOutro={() => setOutro(true)} />
        ) : null}
        {encerrado ? (
          <View style={styles.card} testID="office-vinculo-encerrado">
            <Text style={styles.t}>Seu acesso a este espaço foi encerrado pelo administrador.</Text>
            <PrimaryButton testID="office-encerrado-ok" title="Entendi" onPress={() => { setEncerrado(false); setRk(rk + 1); load(); }} />
          </View>
        ) : null}
        {mine && (!mine.length || outro || faltaEspaco) ? (
          <PrimeiroAto inicial={perfilIni} reduzido={outro || faltaEspaco} onCancelar={() => { setOutro(false); if (faltaEspaco) router.back(); }} onCriado={() => {
            setOutro(false); setCur(null); setRk(rk + 1); setMsg({ ok: true, t: "Espaço criado." });
            if (servicoParam) router.replace({ pathname: "/espaco-servico/[slug]", params: { slug: String(servicoParam) } } as any);  // volta sozinho ao serviço escolhido
            else load();
          }} />
        ) : null}

        {d && !outro && !faltaEspaco ? (<>
          {tab === "Conta" ? <View style={styles.card} testID="office-team">
            <Text style={styles.h}>{d.office.name}</Text>
            <Text style={styles.small}>Seu papel: {ROLE_LABEL[d.role]}</Text>
            {d.members.map((m: any) => (
              <View key={m.email + m.status} style={styles.memberRow}>
                <View style={styles.memberInfo}>
                  <Text style={styles.t} numberOfLines={2} ellipsizeMode="middle">{m.email}</Text>
                  <Text style={styles.small}>{ROLE_LABEL[m.role]} · {m.status}</Text>
                </View>
                {owner && m.role !== "proprietario" && m.status !== "inativo" ? (
                  <Pressable testID={`office-deactivate-${m.email}`} accessibilityRole="button" accessibilityLabel={`Desativar ${m.email}`} disabled={busy}
                    style={({ pressed }) => [styles.smallBtn, { opacity: busy ? 0.5 : pressed ? 0.7 : 1 }]}
                    onPress={() => run(() => api(`/office/members/${encodeURIComponent(m.email)}/deactivate`, { method: "POST", ...oh(cur) }), "Usuário desativado.")}>
                    <Text style={styles.smallBtnText}>Desativar</Text>
                  </Pressable>
                ) : null}
              </View>
            ))}
            {owner ? (<>
              <TextInput testID="office-invite-email" style={styles.input} value={inv.email} onChangeText={(v) => setInv({ ...inv, email: v })} autoCapitalize="none" keyboardType="email-address" placeholder="E-mail do convidado" placeholderTextColor={colors.muted} />
              <View style={styles.wrap}>
                {ROLES.map((r) => (
                  <PrimaryButton key={r} testID={`office-role-${r}`} title={ROLE_LABEL[r]} variant={inv.role === r ? "primary" : "outline"} onPress={() => setInv({ ...inv, role: r })} />
                ))}
              </View>
              <PrimaryButton testID="office-invite" title="Enviar convite" loading={busy} disabled={!inv.email.includes("@")}
                onPress={() => run(() => api("/office/invites", { method: "POST", body: JSON.stringify(inv), ...oh(cur) }), "Convite enviado por e-mail.", (r) => { setLastCode(r.invite_token); setInv({ email: "", role: inv.role }); })} />
              {lastCode ? <Text style={styles.small} selectable testID="office-last-code">Código do último convite (vale 7 dias): {lastCode}</Text> : null}
            </>) : null}
          </View> : null}
          {compraNoApp() && tab === "Conta" && cur ? <Pressable testID="office-open-plans" style={styles.planLink} onPress={() => router.push({ pathname: "/planos", params: { office: cur } } as any)} accessibilityRole="button">
            <View style={{ flex: 1 }}><Text style={styles.h}>Planos</Text><Text style={styles.small}>Básico, Intermediário, Pró e Volume, com franquia mensal</Text></View>
            <MaterialCommunityIcons name="chevron-right" size={26} color={colors.muted} />
          </Pressable> : null}
          {tab === "Conta" && cur && ["proprietario", "contabil", "compliance"].includes(d.role) ? <BillingCard officeId={cur} owner={owner} /> : null}
          {tab === "Conta" && cur && owner ? <ExcluirEspaco officeId={cur} /> : null}
          {tab === "Conta" && cur && d.role !== "apoio" ? <BrandCard officeId={cur} owner={owner} onNome={load} /> : null}
          {tab === "Conta" && cur && d.role !== "apoio" ? <PaginaCard officeId={cur} owner={owner} /> : null}
          {tab === "Conta" ? <SuporteIA /> : null}
          {tab === "Conta" ? <PrimaryButton testID="office-ajuda" title="Ajuda e suporte" variant="outline" onPress={() => router.push("/help" as any)} /> : null}
          {tab === "Serviços" && servicos.length ? <ServicosEspaco servicos={servicos} wide={wide} onAbrirOutro={() => setOutro(true)} onFuncao={abrirFuncao} /> : null}
          {tab === "Serviços" && cur && d.role !== "apoio" ? (
            <View style={styles.card} testID="office-tools-links">
              <Text style={styles.h}>Ferramentas</Text>
              <PrimaryButton testID="office-open-tools" title="Ler CNIS e PPP" variant="outline" onPress={() => router.push({ pathname: "/office-tools", params: { office: cur } } as any)} />
              {d.office.kind === "escritorio" ? <PrimaryButton testID="office-open-transferencia" title="Abrir caso de cliente por código" variant="outline" onPress={() => router.push("/office-transferencia" as any)} /> : null}
              {d.office.kind === "empresa" ? <PrimaryButton testID="office-open-empresa" title="Guia de orientação da empresa" variant="outline"
                onPress={() => router.push({ pathname: "/office-empresa", params: { office: cur } } as any)} /> : null}
            </View>
          ) : null}
          {tab === "Carteira" ? <OfficialBanner testID="office-official-banner" /> : null}
          {tab === "Carteira" && d.office?.kind === "empresa" && d.role !== "apoio" ? <EmpresaVisao wide={wide} onAbrir={(aba, tipo) => { setGestIni({ aba, tipo, k: Date.now() }); setTab(aba === "nfse" || aba === "imp" ? "Fiscal" : "Gestão"); }} /> : null}
          {tab === "Carteira" && !(d.office?.kind === "empresa" && d.role !== "apoio") ? <PainelInicio nome={eu?.name} escritorio={d.office?.name} clients={clients} cases={cases} wide={wide}
            onNovoCliente={() => { setTab("Clientes"); setNovoCli(true); }} onImportarCnis={() => router.push({ pathname: "/office-tools", params: { office: cur, aba: "leitura" } } as any)}
            onNovoCaso={() => setTab("Casos")} onVerClientes={() => setTab("Clientes")} onVerCasos={() => setTab("Casos")} /> : null}
          {tab === "Gestão" && cur && d.role !== "apoio" ? <>
            {d.office?.kind === "escritorio" ? <><FiscalResumo /><NfeGuiada /><AcbrConsole /><FontesTema tema="fiscal" testID="fin-fontes" /></> : null}
            <GestaoCard key={`${cur}-${gestIni?.k || 0}`} kind={d.office?.kind || "escritorio"} abaInicial={gestIni?.aba} tipoInicial={gestIni?.tipo} />
          </> : null}
          {tab === "Fiscal" && cur && d.role !== "apoio" ? <>
            <FiscalResumo />
            <NfeGuiada />
            <GestaoCard key={`f-${cur}-${gestIni?.k || 0}`} kind={d.office?.kind || "escritorio"} abaInicial={gestIni?.aba || "nfse"} tipoInicial={gestIni?.tipo} fiscal />
            {d.office?.kind === "contabil" ? <IntegraContadorCard owner={owner} /> : null}
            <AcbrConsole />
            <FontesTema tema="fiscal" testID="fiscal-fontes" />
          </> : null}
          {tab === "CRM" ? <CrmEscritorio key={cur || ""} wide={wide} /> : null}
          {tab === "Carteira" && d.role !== "apoio" ? <CrmInicio key={`ci-${cur}`} wide={wide} /> : null}
          {tab === "Carteira" && d.role !== "apoio" && d.office?.kind === "escritorio" ? <><DjenCard /><DjenCalendario /></> : null}
          {tab === "Clientes" && novoCli ? <View style={[styles.card, { borderColor: colors.brandPrimary }]} testID="clientes-form">{formCli(true)}</View> : null}
          {tab === "Clientes" ? <ClientesServicos key={cases.length} clients={clients} onCadastrar={() => setNovoCli(true)}
            onAbrirCaso={(c) => run(() => api("/office/cases", { method: "POST", body: JSON.stringify({ title: `Atendimento de ${c.name}`, client_id: c.client_id }), ...oh(cur) }), "Caso aberto para o cliente.")} /> : null}
          {tab === "Casos" ? <View style={styles.card} testID="office-cases">
            <Text style={styles.h}>Casos (acervo com versões)</Text>
            <Text style={styles.small}>Cada análise vira uma versão nova, que não pode ser editada, com código de integridade e histórico.</Text>
            {cases.filter((c) => match(c.title)).map((c) => (
              <View key={c.case_id} style={styles.caseCard}>
                <View style={{ flexDirection: "row", alignItems: "center", gap: spacing.sm }}>
                  <View style={styles.caseIcon}><MaterialCommunityIcons name="folder-account-outline" size={22} color={colors.brandPrimary} /></View>
                  <View style={{ flex: 1, minWidth: 0 }}>
                    <Text style={[styles.t, { fontWeight: "700" }]} numberOfLines={2}>{c.title}</Text>
                    <Text style={styles.small}>{c.versions} versão(ões) da análise</Text>
                  </View>
                </View>
                <PrimaryButton testID={`office-verify-${c.case_id}`} title={check[c.case_id] === undefined ? "Verificar integridade" : check[c.case_id] ? "Íntegro ✓" : "Adulterado ✗"}
                  variant={check[c.case_id] === false ? "danger" : "outline"}
                  onPress={() => api<any>(`/office/cases/${c.case_id}/verify`, oh(cur)).then((r) => setCheck((k) => ({ ...k, [c.case_id]: r.ok })))
                    .catch(() => setMsg({ ok: false, t: "Não foi possível verificar agora. Tente de novo." }))} />
                {cur ? <ConflictPanel officeId={cur} caseId={c.case_id} /> : null}
              </View>
            ))}
            {clients.length ? (<>
              <Text style={styles.small}>Cliente do caso</Text>
              <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: spacing.xs }}>
                {clients.map((c) => (
                  <Pressable key={c.client_id} testID={`office-case-cliente-${c.client_id}`} onPress={() => setCaseCli(caseCli === c.client_id ? null : c.client_id)} accessibilityRole="button" accessibilityState={{ selected: caseCli === c.client_id }}
                    style={[styles.tab, caseCli === c.client_id && styles.tabOn]}>
                    <Text style={[styles.tabT, caseCli === c.client_id && styles.tabTOn]}>{c.name}</Text>
                  </Pressable>
                ))}
              </ScrollView>
            </>) : null}
            <TextInput testID="office-case-title" style={styles.input} value={caseTitle} onChangeText={setCaseTitle} placeholder="Título do caso" placeholderTextColor={colors.muted} />
            <PrimaryButton testID="office-case-add" title="Abrir caso" variant="outline" loading={busy} disabled={caseTitle.trim().length < 2}
              onPress={() => run(() => api("/office/cases", { method: "POST", body: JSON.stringify({ title: caseTitle, ...(caseCli ? { client_id: caseCli } : {}) }), ...oh(cur) }), "Caso aberto.", () => { setCaseTitle(""); setCaseCli(null); })} />
          </View> : null}
          {tab === "Serviços" && proto ? (
            <View style={styles.card} testID="office-protocols">
              <Text style={styles.h}>Protocolos de pontos</Text>
              {proto.protocolos.map((p: any) => <Text key={p.id} style={styles.t} testID={`proto-${p.id}`}>{p.nome}: {p.total} pontos</Text>)}
              {proto.provisorio ? <Text style={styles.small}>Enunciados provisórios: aguardam a base curada.</Text> : null}
            </View>
          ) : null}
        </>) : null}
        {!encerrado && !faltaEspaco && tab === "Carteira" ? <PainelEspaco key={rk} /> : null}
        {!encerrado && !faltaEspaco && tab === "Carteira" ? <QuizPerfil perfil={String(perfilParam || d?.office?.kind || perfilIni || "escritorio")} testID="office-quiz" noEspaco /> : null}
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surfaceSecondary },
  caseCard: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  caseIcon: { width: 44, height: 44, borderRadius: 10, backgroundColor: colors.brandTertiary, alignItems: "center", justifyContent: "center" },
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  bar: { borderBottomWidth: 1, borderBottomColor: colors.divider, backgroundColor: colors.surface },
  barIn: { width: "100%", maxWidth: 1800, alignSelf: "center", paddingHorizontal: spacing.md, paddingTop: spacing.sm, gap: spacing.sm },
  search: { flexDirection: "row", alignItems: "center", gap: spacing.xs, minHeight: 48, paddingHorizontal: spacing.sm, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceTertiary },
  searchIn: { flex: 1, minHeight: 44, fontSize: fontSize.sm, color: colors.onSurface },
  tabs: { flexDirection: "row", gap: spacing.xs, paddingBottom: spacing.sm },
  tab: { flexDirection: "row", alignItems: "center", gap: 6, minHeight: 44, paddingHorizontal: spacing.md, borderRadius: 22, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  tabOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  tabT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.muted },
  tabTOn: { color: colors.onBrandPrimary, fontWeight: "800" },
  mrow: { minHeight: 64, justifyContent: "center", paddingVertical: spacing.xs, borderBottomWidth: 1, borderBottomColor: colors.divider },
  planLink2: { minHeight: 44, justifyContent: "center", alignSelf: "flex-start" },
  linkT2: { fontSize: fontSize.sm, fontWeight: "700", color: colors.brandPrimary },
  planLink: { flexDirection: "row", alignItems: "center", gap: spacing.sm, padding: spacing.md, minHeight: 72, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 24 },
  small: { fontSize: fontSize.sm, color: colors.muted },
  memberRow: { flexDirection: "row", alignItems: "center", gap: spacing.sm, paddingVertical: spacing.xs, borderBottomWidth: 1, borderBottomColor: colors.border },
  memberInfo: { flex: 1, minWidth: 0 },
  smallBtn: { flexShrink: 0, minHeight: 44, paddingHorizontal: spacing.sm, borderRadius: radius.md, borderWidth: 2, borderColor: colors.error, alignItems: "center", justifyContent: "center" },
  smallBtnText: { fontSize: fontSize.sm, fontWeight: "700", color: colors.error },
  wrap: { flexDirection: "row", flexWrap: "wrap", gap: spacing.xs },
  input: { minHeight: 56, borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.sm, fontSize: fontSize.base, color: colors.onSurface },
});
