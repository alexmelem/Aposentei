Aposentei — Especificação Completa do Módulo Fiscal e de Serviços
Crédito por custo, catálogo com motores ativos, ciclo de vida da nota, perfil empresa e layouts de referência
Versão 6.0 — Dezembro de 2026. Documento único. Substitui as versões 1.0 a 5.0.
1. Registro de mudanças e decisões acumuladas
1.1 O que foi decidido e não muda
Esta versão consolida três ciclos anteriores. Quatro decisões são definitivas e não devem ser reabertas na implementação.
1. O padrão de crédito é coerente com custo. Todo crédito corresponde a R$ 9,60 de custo real, e o crédito é vendido a R$ 9,98.
2. A regra “1 crédito por emissão” está REJEITADA. Ela foi proposta na versão 1.0 e recusada na 2.0.
3. chSubstda recebe a chave de acesso da NFS-e substituída, não da DPS. A versão 3.0 dizia DPS e estava errada.
4. Não se cancela o que demanda substituição. A decisão de qual operação cabe é do servidor, não do usuário.
1.2 Correções que esta versão 6.0 traz
A leitura da documentação oficial da ACBr corrigiu um erro da versão 5.0. Eu havia escrito que baixar PDF ou XML consome 1 uso como qualquer chamada. A documentação é explícita: o consumo é contabilizado por documento fiscal, e não por chamada, e a primeira requisição de download de XML é isenta. A seção 3 traz a tabela correta endpoint por endpoint.
Também foi descoberto que falta um campo obrigatório na emissão: o campo provedor, que decide entre o provedor próprio da prefeitura e o Ambiente de Dados Nacional. Sem ele, a nota não sai em município migrado para o Padrão Nacional. Isso está na seção 20.
1.3 O que esta versão acrescenta
1. Os quatro grupos do perfil empresa, com numeração contínua, no formato do catalogo.py (seção 18).
2. O catálogo completo com o motor responsável de cada serviço e o estado de cada um (seção 19).
3. O ConsultarMetadados como pré-requisito obrigatório do cadastro de emitente (seção 20).
4. A aba Serviços redesenhada, com numeração em dois níveis e três pesos de custo (seção 8).
5. Os layouts de referência em wireframe (seção 25).
2. Sumário
1. Registro de mudanças e decisões acumuladas
2. Sumário
3. Modelo de crédito fiscal unificado
4. Catálogo fiscal individualizado
5. Fluxo de emissão em cinco passos
6. Correções em NfeGuiada.tsx
7. Correções em AcbrConsole.tsx
8. Aba Serviços redesenhada: numeração e pesos de custo
9. Autopreenchimento contextual
10. Certificado digital
11. Operações expostas pelo ACBr e as duas trilhas fiscais
12. As quatro operações do ciclo de vida da nota
13. O bloco subst na função dps()
14. Tela de cancelamento
15. Tela de substituição da NFS-e
16. Rotas FastAPI de cancelamento e substituição
17. Prazos e tabela de motivos do manual da NFS-e
18. Perfil empresa: os quatro grupos numerados
19. Catálogo completo com motores ativos
20. ConsultarMetadados: pré-requisito obrigatório do emitente
21. Lacunas do Integra Contador e do ACBr
22. As seis rotas ausentes
23. Cadastro de emitente e certificado do ACBr
24. Acompanhamento, agendamento e publicações
25. Layouts de referência
26. Divergências identificadas no repositório
27. Resumo executivo e ordem de execução
O sumário é texto estático. Cada capítulo traz as tabelas, os blocos de código e os layouts que o desenvolvedor precisa copiar.
3. Modelo de crédito fiscal unificado
3.1 A regra
Todo crédito corresponde a R$ 9,60 de custo real, independentemente da operação. O crédito é vendido a R$ 9,98. O comentário no arquivo nfse_acbr.py registra a intenção: “20 usos por crédito (só o custo, sem margem)”. Um uso custa R$ 0,48, e 20 usos fecham R$ 9,60.
3.2 Tabela de custo por operação
Tabela 1 — Custo real por operação
Operação | Custo por unidade | Unidades por crédito | Custo de 1 crédito
ACBr — emissão de documento | R$ 0,48 | 20 | R$ 9,60
ACBr — cancelamento | R$ 0,48 | 20 | R$ 9,60
Integra Contador — Consultar | R$ 0,48 | 20 | R$ 9,60
Integra Contador — Emitir | R$ 0,64 | 15 | R$ 9,60
Integra Contador — Declarar | R$ 0,80 | 12 | R$ 9,60
Integra Contador — Apoiar e Monitorar | R$ 0,00 | livre | sem cobrança
3.3 A correção sobre download de XML
A versão 5.0 deste documento afirmou que baixar PDF ou XML consome 1 uso como qualquer chamada. A documentação oficial da ACBr corrige isso: o consumo é contabilizado por documento fiscal, não por chamada à API, e a primeira requisição de download de XML é isenta. A tabela abaixo é a referência correta, transcrita dos endpoints.
Tabela 2 — Consumo por endpoint da ACBr
Endpoint | Operação | Consumo
POST /nfse/dps | Emitir NFS-e | 1 unidade por requisição
POST /nfse/dps/lotes | Emitir lote de NFS-e | 1 unidade por NFS-e
POST /nfse/{id}/cancelamento | Cancelar NFS-e autorizada | 1 unidade por requisição
POST /nfse/{id}/cancelamento/analise-fiscal | Análise fiscal fora do prazo | 1 unidade por requisição
GET /nfse/{id}/xml | Baixar XML da NFS-e | Primeira isenta, posteriores 1 unidade
GET /nfse/{id}/xml/dps | Baixar XML da DPS | Primeira isenta, posteriores 1 unidade
GET /nfse/{id}/cancelamento/xml | Baixar XML do evento | Primeira isenta, posteriores 1 unidade
GET /nfse/{id}/eventos | Listar eventos | 1 unidade por requisição
POST /nfse/{id}/sincronizar | Sincronizar com a prefeitura | 1 unidade por evento ou requisição
POST /nfse/{id}/email | Enviar e-mail | 1 unidade por requisição
Consequência para o produto: guardar o XML no primeiro download é obrigatório, porque a segunda vez custa. Isso reforça a persistência descrita na seção 13.4. E a promessa do cabeçalho do console, que dizia que “PDF, XML, cancelamento e eventos não usam crédito”, está errada em três dos quatro itens.
3.4 A unidade de consumo
O saldo é mantido em centésimos de UC, porque operações de R$ 0,64 e R$ 0,80 não fecham em unidade inteira. Um crédito adiciona 2.000 centésimos ao saldo, e cada operação debita o seu custo.
Tabela 3 — Consumo por operação
Operação | Custo real | UC consumidas | Operações com o plano de 5 créditos
ACBr — qualquer documento | R$ 0,48 | 1,00 | 100
Integra — Consultar | R$ 0,48 | 1,00 | 100
Integra — Emitir | R$ 0,64 | 1,33 | 75
Integra — Declarar | R$ 0,80 | 1,67 | 60
Integra — Apoiar e Monitorar | R$ 0,00 | 0 | ilimitado
3.5 O que a interface diz hoje, e está errado
Tabela 4 — Frases a substituir
Onde | Frase atual
NfeGuiada.tsx e AcbrConsole.tsx | “Esta emissão usa 1 crédito de nota”
AcbrConsole, cabeçalho | “Cada emissão usa 1 crédito de nota. Consultas, PDF, XML, cancelamento e eventos não usam crédito”
FiscalResumo | “5 créditos liberam 5 emissões de NFS-e”
As três passam a falar em uso. Uma emissão consome 1 uso, que equivale a cinco por cento de um crédito. O download de PDF e XML não consome na primeira vez e consome 1 uso nas seguintes.
3.6 Implementação
Bloco de código — credito_fiscal.py
# credito_fiscal.pyCUSTO_UC_CENT = 48PRECO_CREDITO_CENT = 998UC_POR_CREDITO = PRECO_CREDITO_CENT // CUSTO_UC_CENT   # 20CUSTO = {    "acbr":               100,   # R$ 0,48 por documento ou requisição cobrada    "integra:Consultar":  100,    "integra:Emitir":     133,    "integra:Declarar":   167,    "integra:Apoiar":       0,    "integra:Monitorar":    0,}def debitar(saldo_uc_cent: int, operacao: str, qtd: int = 1) -> tuple[int, bool]:    custo = CUSTO[operacao] * qtd    if custo == 0:        return saldo_uc_cent, True    if saldo_uc_cent < custo:        return saldo_uc_cent, False    return saldo_uc_cent - custo, True
3.7 Consequência comercial
Com margem zero por chamada, a receita vem do saldo não consumido. O plano de 5 créditos custa R$ 49,90 e representa R$ 48,00 de custo se as 100 operações forem usadas. O número de créditos do plano é a variável real de receita, não a quantidade de documentos.
4. Catálogo fiscal individualizado
Cada operação é item próprio de catálogo. Hoje Integra Contador e ACBr existem cada um como um único botão, o que esconde 19 operações do Serpro e 12 famílias do ACBr.
Tabela 5 — Integra Contador
Nº | Nome comercial | Grupo | Tipo | Público | UC
1 | Procurações: consultar | Procurações | Consultar | Escritório | 1,00
2 | Caixa Postal: mensagens | e-CAC | Consultar | Escritório | 1,00
3 | Caixa Postal: há mensagens novas? | e-CAC | Monitorar | Escritório | 0
4 | PGDAS-D: declarações do ano | Simples Nacional | Consultar | Ambos | 1,00
5 | PGDAS-D: última declaração | Simples Nacional | Consultar | Ambos | 1,00
6 | PGDAS-D: gerar DAS | Simples Nacional | Emitir | Cliente | 1,33
7 | PGDAS-D: extrato do DAS | Simples Nacional | Consultar | Ambos | 1,00
8 | PGMEI: gerar DAS | MEI | Emitir | Cliente | 1,33
9 | PGMEI: dívida ativa | MEI | Consultar | Ambos | 1,00
10 | CCMEI: dados do certificado | MEI | Consultar | Escritório | 1,00
11 | CCMEI: emitir certificado | MEI | Emitir | Cliente | 1,33
12 | DCTFWeb: emitir guia | DCTFWeb | Emitir | Cliente | 1,33
13 | DCTFWeb: recibo de transmissão | DCTFWeb | Consultar | Ambos | 1,00
14 | DCTFWeb: declaração completa | DCTFWeb | Consultar | Ambos | 1,00
15 | Situação fiscal: pedir relatório | Situação fiscal | Apoiar | Escritório | 0
16 | Situação fiscal: baixar relatório | Situação fiscal | Emitir | Cliente | 1,33
17 | Pagamentos: consultar | Pagamentos | Consultar | Ambos | 1,00
18 | Pagamentos: comprovante | Pagamentos | Emitir | Cliente | 1,33
19 | SICALC: gerar DARF | DARF | Emitir | Cliente | 1,33
Tabela 6 — ACBr
Família | Tipo | Público | UC
NF-e | Emissão | Ambos | 1,00
NFC-e | Emissão | Ambos | 1,00
NFS-e | Emissão | Ambos | 1,00
CT-e | Emissão | Ambos | 1,00
CT-e OS | Emissão | Ambos | 1,00
MDF-e | Emissão | Ambos | 1,00
NFCom | Emissão | Ambos | 1,00
DC-e | Emissão | Ambos | 1,00
Distribuição de NF-e | Consulta | Escritório | 1,00
Empresa e configurações | Consulta | Escritório | 1,00
Consulta CNPJ | Consulta | Escritório | 1,00
CEP | Consulta | Escritório | 1,00
Download de XML (a partir do segundo) | Consulta | Ambos | 1,00
Cancelamento e eventos | Emissão | Ambos | 1,00
Regra que separa os públicos: documento com valor probatório para o cliente — guia, comprovante, relatório, nota, certificado — é entrega. Ferramenta de conferência, cadastro e monitoramento é uso interno.
5. Fluxo de emissão em cinco passos
Hoje o usuário abre a aba Fiscal e cai num formulário de nota de produto, com NCM e CFOP, sem uma pergunta antes. A correção inverte a ordem.
Passo 1, escolha do documento. Cinco cartões: NFS-e, NF-e, NFC-e, CT-e e MDF-e. O padrão vem do perfil do espaço, e contábil e escritório abrem em NFS-e.
Passo 2, pré-requisitos com botão de resolução em cada item: emitente cadastrado, certificado A1 válido, código de serviço municipal, inscrição municipal, regime tributário, município de incidência e provedor da cidade. Nenhum formulário aparece antes dos obrigatórios.
Passo 3, formulário do documento escolhido. NFS-e pede tomador, descrição, código de serviço, valor, alíquota e ISS retido. NF-e pede destinatário e itens com NCM e CFOP.
Passo 4, conferência com avisos que informam e não bloqueiam. O botão de emitir fica sempre visível, e cada aviso aparece ao lado do campo que o gerou, com ação de correção.
Passo 5, emissão, consumo e destino. O usuário vê quantos usos vai consumir e escolhe entre o escritório e a pasta do cliente. O resultado traz situação, número, chave, botões de XML e PDF e o saldo atualizado.
6. Correções em NfeGuiada.tsx
6.1 O beco sem saída, que é crítico
O botão de confirmar existe apenas quando não há aviso. Se a conferência devolver um aviso que o usuário não consegue resolver, ele fica preso sem poder emitir.
Bloco de código — atual
{conf.avisos?.length ? (  <><Text>Antes de emitir, vale ajustar:</Text>    {conf.avisos.map((a: string) => <Text key={a}>• {a}</Text>)}</>) : <BotaoAcao testID="nfeg-confirmar" title="Confirmar emissão" onPress={emitir} />}
Bloco de código — corrigido
{conf.avisos?.length ? (  <View style={{ gap: spacing.xs }}>    <Text style={[cs.label, { color: colors.warning }]}>Vale conferir antes de emitir:</Text>    {conf.avisos.map((a: string) => (      <Pressable key={a} onPress={() => irParaCampo(a)} style={cs.row}>        <MaterialCommunityIcons name="alert-circle-outline" size={20} color={colors.warning} />        <Text style={[cs.p, { flex: 1 }]}>{a}</Text>        <Text style={[cs.label, { color: colors.brandPrimary }]}>Corrigir</Text>      </Pressable>    ))}  </View>) : null}<BotaoAcao testID="nfeg-confirmar" title="Confirmar emissão" onPress={emitir} />
6.2 Consumo escrito em crédito
Bloco de código — atual
<Text style={cs.p}>Esta emissão usa 1 crédito de nota.</Text>
Bloco de código — corrigido
<Text style={cs.p}>Esta emissão consome 1 uso do seu plano.</Text><Text style={cs.small}>{saldoUsos} usos restantes neste mês.</Text>
6.3 Emitente ausente sem saída
Bloco de código — atual
{!emits.length ? <Text style={cs.p}>Sugestão: cadastre a empresa emitente (com endereço e inscrição estadual) em Notas fiscais para começar.</Text> : null}
Bloco de código — corrigido
{!emits.length ? (  <View style={cs.card}>    <Text style={cs.nome}>Falta a empresa emitente</Text>    <Text style={cs.p}>A nota precisa de uma empresa com CNPJ, endereço e inscrição municipal.</Text>    <BotaoAcao title="Cadastrar emitente" icon="domain-plus"      onPress={() => router.push("/notas/emitente")} />  </View>) : null}
6.4 Padrão de produto numa base de serviço
Bloco de código — atual
const [modelo, setModelo] = useState<55 | 65>(55);const VAZIO: Item = { descricao: "", ncm: "", cfop: "5102", unidade: "UN", quantidade: "1", valor_unitario: "" };
Bloco de código — corrigido
const VAZIO_PRODUTO: Item = { descricao: "", ncm: "", cfop: "5102", unidade: "UN", quantidade: "1", valor_unitario: "" };const VAZIO_SERVICO = { descricao: "", codigo_servico: "", valor: "", aliquota: "", iss_retido: false };
6.5 Município em código IBGE
O campo pede “Código IBGE da cidade (7 números)”. Substituir por CEP com preenchimento automático de município, UF e código, e guardar o código para o ConsultarMetadados da seção 20.
6.6 Mobile sem caminho
Bloco de código — atual
if (Platform.OS !== "web") { setMsg({ ok: false, t: "Para importar o XML, cole o conteúdo do arquivo no campo abaixo." }); return; }
Corrigir com DocumentPicker no nativo e Sharing.shareAsync no download. As duas funções já existem em src/utils/upload.ts.
7. Correções em AcbrConsole.tsx
7.1 Console vazio em erro
Bloco de código — atual
.catch((e) => { setOps([]); setErr(msgErro(e)); })
Bloco de código — corrigido
.catch((e) => { setOps(null); setErr(msgErro(e)); })
7.2 Cabeçalho com promessa falsa
Bloco de código — atual
<Text style={cs.p}>NF-e, NFC-e, CT-e, MDF-e, NFCom, DC-e, NFS-e, notas recebidas, configurações, CEP e CNPJ. Cada emissão usa 1 crédito de nota. Consultas, PDF, XML, cancelamento e eventos não usam crédito.</Text>
Bloco de código — corrigido
<Text style={cs.p}>NF-e, NFC-e, CT-e, MDF-e, NFCom, DC-e, NFS-e, notas recebidas, configurações, CEP e CNPJ. O consumo é por documento: 1 uso por emissão ou cancelamento, e o primeiro download de XML de cada nota é isento. Seu plano tem {saldoUsos} usos neste mês, e 20 usos equivalem a um crédito.</Text>
7.3 Campo obrigatório escondido
Bloco de código — atual
const campos = (op?.params || []).filter((p) => p.nome !== "cpf_cnpj");
7.4 Frequentes apontam para o documento errado
Bloco de código — atual
frequentes={["post:/nfe", "get:/nfe/cadastro-contribuinte", "get:/nfe"]}
O primeiro item deve ser post:/nfse, porque é o documento do público do produto.
7.5 Sem vínculo com o cliente
Bloco de código — corrigido
body: JSON.stringify({ op: op.id, cnpj: cnpj || null, client_id: cid || null,                       params: vals, corpo: ..., confirmar: op.metodo !== "GET" })
7.6 Roteamento quebrado em escritorio.tsx
A navegação leva à aba Fiscal, mas o IntegraContadorCard só renderiza quando o espaço é contábil. Um escritório de advocacia clica e chega a uma tela sem o componente. Alinhar os dois: ou o card passa a renderizar em escritório e empresa, ou o atalho só aparece nesses perfis.
8. Aba Serviços redesenhada: numeração e pesos de custo
8.1 Os três defeitos atuais
O componente ServicosEspaco.tsx tem três decisões que se somam mal. Primeiro, o serviço indisponível recebe fundo cinza terciário (cardOff) e a pílula de estado recebe texto em cinza muted, o que produz dois níveis de apagamento no mesmo item. Segundo, a pílula usa o mesmo peso visual para “1 crédito”, “4 créditos” e “sem crédito”. Terceiro, não existe numeração em nenhum nível, e o grupo aberto é apenas o primeiro.
Some-se a isso o defeito de dados: o dicionário GRUPOS em catalogo.py não tem entrada para o perfil empresa, e por isso prateleira() não atribui grupo a nenhum item. O frontend faz o fallback x.grupo || "Serviços", e todos os serviços da empresa caem num único bloco sem hierarquia. A seção 18 corrige isso.
8.2 Numeração em dois níveis
O grupo recebe numeral romano. O item recebe dois dígitos, com contagem contínua entre grupos, para que o usuário não recomece a contagem ao abrir o grupo seguinte. O número do item é o que dá posição ao serviço, e é isso que falta hoje.
Bloco de código — estrutura do retorno
[  { "ordem": "I",  "nome": "Exposição e risco", "total": 4,    "itens": [      { "numero": "01", "nome": "Auditoria de exposição…", "creditos": 3 },      { "numero": "02", "nome": "Diagnóstico de passivo…", "creditos": 4 },      ...    ] },  { "ordem": "II", "nome": "Auto de infração e defesa", "total": 3,    "itens": [ { "numero": "05", "nome": "Mapa do auto…", "creditos": 2 } ] }]
8.3 Os três pesos de custo
Três pesos visuais distintos, e nenhum deles é o cinza do indisponível. O peso zero é o mais discreto, porque não cobra nada e não precisa competir por atenção. O peso alto é o único que usa cor de alerta, porque consome mais da metade da cota mensal.
Bloco de código — tomDe e TOM
type Tom = "zero" | "leve" | "alto" | "off";function tomDe(x: Serv): Tom {  if (!x.pode) return "off";  if (x.funcao === "emissao-nfse" || x.funcao === "integra-contador") return "zero";  const c = x.creditos ?? 0;  return c === 0 ? "zero" : c <= 2 ? "leve" : "alto";}const TOM: Record<Tom, { fundo: string; texto: string; borda: string; rotulo: (x: Serv) => string }> = {  zero: { fundo: colors.brandTertiary, texto: colors.brandPrimary, borda: "transparent",          rotulo: (x) => x.funcao === "emissao-nfse" ? "Franquia de notas"                        : x.funcao === "integra-contador" ? "Franquia de declarações"                        : "Sem consumir crédito" },  leve: { fundo: colors.surfaceSecondary, texto: colors.onSurface, borda: colors.border,          rotulo: (x) => `${x.creditos} crédito${(x.creditos ?? 0) > 1 ? "s" : ""}` },  alto: { fundo: colors.warningContainer, texto: colors.onSurface, borda: colors.warning,          rotulo: (x) => `${x.creditos} créditos` },  off:  { fundo: colors.surfaceTertiary, texto: colors.onSurface, borda: colors.border,          rotulo: (x) => (x as any).travado ? "Travado" : "Indisponível" },};
8.4 Retirar o duplo apagamento
O item indisponível mantém o fundo distinto, mas o texto volta ao contraste normal. A leitura de “indisponível” passa a vir da pílula e do texto explicativo, não do apagamento de tudo.
Bloco de código — atual
cardOff: { backgroundColor: colors.surfaceTertiary }pillOff: { color: colors.muted, backgroundColor: colors.surface }
Bloco de código — corrigido
cardOff: { backgroundColor: colors.surfaceTertiary, opacity: 1 }pillOff: { color: colors.onSurface, backgroundColor: colors.surface,           borderWidth: 1, borderColor: colors.border }
8.5 Cabeçalho do grupo com numeral e total
Bloco de código
<Pressable onPress={() => alternar(g.nome)} style={s.grupoCab}  accessibilityState={{ expanded: aberta }} testID={`servicos-grupo-${gi}`}>  <Text style={s.grupoOrdem}>{g.ordem}</Text>  <Text style={s.grupoNome} numberOfLines={2}>{g.nome}</Text>  <Text style={s.grupoTotal}>{g.total}</Text>  <MaterialCommunityIcons name={aberta ? "chevron-up" : "chevron-down"} size={24} color={colors.muted} /></Pressable>
8.6 Cartão com número à esquerda
Bloco de código
<View style={[s.card, !x.pode && s.cardOff]}>  <View style={s.topo}>    <Text style={[s.numero, !x.pode && { color: colors.muted }]}>{x.numero}</Text>    <View style={s.icone}><MaterialCommunityIcons name={iconeDe(x)} size={22} color={colors.brandPrimary} /></View>    <View style={{ flex: 1, minWidth: 0 }}>      <Text style={s.titulo} numberOfLines={2}>{titulo}</Text>      {sub ? <Text style={s.sub} numberOfLines={2}>{sub}</Text> : null}    </View>  </View>  <View style={s.meta}>    <View style={[s.pill, { backgroundColor: t.fundo, borderColor: t.borda, borderWidth: 1 }]}>      <Text style={[s.pillT, { color: t.texto }]}>{t.rotulo(x)}</Text>    </View>  </View>  ...</View>
8.7 Abrir dois grupos em vez de um
Com quatro ou cinco grupos, abrir apenas o primeiro deixa quatro cabeçalhos fechados e parece pouco conteúdo. Abrir o primeiro e o segundo mostra hierarquia sem exigir rolagem excessiva.
Bloco de código
const [fechados, setFechados] = useState<string[]>([]);const aberta = (nome: string, i: number) =>  !!q.trim() || (i < 2 ? !fechados.includes(nome) : fechados.includes(nome));
8.8 Filtro por público
Dois chips resolvem a poluição de vez, e são o complemento da numeração. O contador que vai emitir para um cliente liga o segundo e enxerga metade do catálogo.
Bloco de código
const [publico, setPublico] = useState<"todos" | "interno" | "entrega">("todos");const visivel = (x: Serv) =>  publico === "todos" ||  (publico === "interno" && x.publico !== "cliente") ||  (publico === "entrega" && x.publico !== "escritorio");
9. Autopreenchimento contextual
O botão de autopreenchimento deve morar dentro do bloco que ele preenche. Hoje os quatro botões ficam num cartão no topo, antes dos campos que preenchem, e o usuário toca em “Dados do cliente” sem ver os dez campos que mudaram abaixo.
Tabela 7 — Posicionamento dos botões
Botão | Fica em | Preenche
Dados do cliente | Cabeçalho do bloco “Quem compra” | Nome, documento, endereço
Produtos do estoque | Cabeçalho do bloco “Itens” | A lista de itens
Repetir a última nota | Passo 2, junto dos pré-requisitos | O documento inteiro
Importar de XML | Passo 2, junto dos pré-requisitos | O documento inteiro
Depois de aplicar, o formulário rola até o primeiro campo alterado e o destaca por dois segundos. Sem isso, o usuário não sabe o que aconteceu.
10. Certificado digital
10.1 O seletor de arquivo
Arquivos .pfx e .p12 não têm MIME confiável no Android. O sistema entrega application/octet-stream, application/x-pkcs12 ou nada, e o filtro por tipo esconde o arquivo, obrigando o usuário a marcar “mostrar todos os arquivos”.
Bloco de código
const CERT_MIME = [  "application/x-pkcs12", "application/pkcs12",  "application/x-pkcs12-compressed", "application/octet-stream",];const r = await DocumentPicker.getDocumentAsync({  type: [...CERT_MIME, "*/*"],  copyToCacheDirectory: true,  multiple: false,});if (!r.canceled && r.assets?.[0]) {  const nome = (r.assets[0].name || "").toLowerCase();  if (!nome.endsWith(".pfx") && !nome.endsWith(".p12")) {    setMsg({ ok: false, t: "Escolha o arquivo do certificado A1 (.pfx ou .p12)." });    return;  }  setCertFile(r.assets[0]);}
10.2 Segurança da senha
Não enviar a senha no mesmo objeto do arquivo e nunca registrá-la em log. Receber, usar e descartar na mesma requisição.
10.3 Identificação do cliente após a leitura
Bloco de código
const cert = await api("/office/certificado/ler", {  method: "POST", body: JSON.stringify({ pfx: b64, senha }),});const emit = emits.find(m => soDigitos(m.cnpj) === cert.documento);if (emit) setCnpj(emit.cnpj);const cli = clientes.find(c => soDigitos(c.documento) === cert.documento);if (cli) {  setCid(cli.client_id);  setDest(o => ({ ...o, documento: formata(cert.documento), nome: cli.name }));}if (!emit && !cli) setNovoCliente({ nome: cert.nome, documento: cert.documento, origem: "certificado" });
O cadastro de cliente precisa de um campo documento, que hoje não existe em formCli, que tem apenas nome e contato. Sem ele o casamento é impossível.
11. Operações expostas pelo ACBr e as duas trilhas fiscais
A rota /office/acbr/operacoes não foi localizada em duas leituras do server.py, embora AcbrConsole.tsx a chame. A extração do arquivo é parcial. Um grep por “acbr” no repositório é o primeiro passo prático.
Tabela 8 — Duas trilhas fiscais
Trilha | Emissor | Tomador | Situação
Nota do consumidor | A plataforma Aposentei | O próprio usuário | Desligada, com nf_enabled = False
Nota do escritório | O escritório do usuário | O cliente do escritório | Ativa, via ACBr
A primeira aparece no server.py com o comentário “Nota Fiscal (NFS-e pelo Asaas): ligar quando o cadastro fiscal estiver pronto no Asaas”. Os termos de uso informam que os pagamentos são processados pelo Asaas, “que também emite a nota fiscal do serviço”. São produtos diferentes, com emitentes diferentes, e o crédito de uma não deve ser confundido com o da outra.
No fim do arquivo está app.include_router(api), com o comentário “rota declarada depois do include não é registrada”. Rotas novas declaradas abaixo dessa linha respondem 404 sem erro de importação.
12. As quatro operações do ciclo de vida da nota
Tabela 9 — As quatro operações
Nome | Grupo | Origem | Público | Entrega | Consumo | Pré-requisitos
Cancelar NFS-e | Notas fiscais | ACBr | Cliente | Comprovante em PDF | 1 uso | emitente, certificado, nota autorizada, prazo, justificativa
Substituir NFS-e | Notas fiscais | ACBr | Cliente | XML e PDF da nova | 1 uso | emitente, certificado, nota autorizada, motivo
Cancelar NF-e, NFC-e, CT-e e MDF-e | Notas fiscais | ACBr | Cliente | Comprovante em PDF | 1 uso | emitente, certificado, nota autorizada, prazo, justificativa
Carta de correção da NF-e | Notas fiscais | ACBr | Cliente | PDF da CC-e com XML do evento | 1 uso | emitente, certificado, nota autorizada, campos corrigíveis
Tabela 10 — Qual correção cabe
Documento | Defeito | Correção
NF-e | Erro que não altera valor, base, destinatário, data ou natureza | Carta de correção
NF-e | Erro que altera valor, base, destinatário, data ou natureza | Cancelar e emitir de novo
NFC-e | Qualquer erro | Cancelar, dentro do prazo do ente
NFS-e | Qualquer erro no documento emitido | Substituir; não existe carta de correção
CT-e e MDF-e | Erro no documento | Cancelar; no MDF-e também o encerramento
O manual municipal registra que não se autoriza cancelamento quando a situação demandar substituição. Quando o app oferece as duas operações para o mesmo caso, ele convida o escritório a levar uma recusa da prefeitura.
13. O bloco subst na função dps()
13.1 A definição do manual
Tabela 11 — Grupo subst conforme o padrão nacional
TAG | Campo | Ocorrência | Tipo | Descrição
B-13 | subst | 0-1 | grupo | Identificação da NFS-e a ser substituída
B-14 | chSubstda | 1-1 | TSChaveNFS / 50 | Chave de Acesso da NFS-e a ser substituída
B-15 | cMotivo | 1-1 | TSCodJustSubst / 1 | Código de justificativa
B-16 | xMotivo | 0-1 | 15 a 255 | Descrição, obrigatória quando cMotivo = 99
A versão 3.0 afirmou que chSubstda recebe a chave da DPS. Está errado. O padrão referencia a NFS-e já autorizada, que é o documento que o tomador conhece.
13.2 O bloco corrigido
Bloco de código
def dps(emit: dict, nota: dict, numero: int, agora_iso: str, subst: dict | None = None) -> dict:    # ... montagem inalterada de prest, toma, serv e valores ...    if subst:        d["subst"] = {            "chSubstda": "".join(ch for ch in subst["chave_nfse"] if ch.isdigit()),            "cMotivo": str(subst["motivo"]),        }        if str(subst["motivo"]) == "99":            texto = (subst.get("x_motivo") or "").strip()            if len(texto) < 15:                raise ValueError("x_motivo_curto")            d["subst"]["xMotivo"] = texto[:255]    return d
13.3 A persistência que a substituição exige
Bloco de código — documento da nota
{  "nota_id": "nf_8f2c1a", "office_id": "of_...", "client_id": "cli_...",  "documento": "nfse", "numero_dps": 412, "serie": "1",  "chave_nfse": "3550308...50 dígitos",  "chave_dps": "3550308...50 dígitos",  "protocolo": "123456789012345",  "autorizada_em": "2026-12-15T10:32:00-03:00",  "valor": 1500.00, "status": "autorizada",  "substituida_por": null, "substitui": null}
chave_nfse é obrigatória para a substituição. O campo substituida_por impede a substituição dupla. A nota substituída passa ao estado substituida, nunca a cancelada. Guardar o XML no primeiro download também é obrigatório, porque o segundo custa 1 uso.
14. Tela de cancelamento
Tabela 12 — Elegibilidade
Estado | Quando ocorre | O que a tela mostra
Prazo aberto | Nota autorizada e dentro do prazo | Formulário completo, com o prazo restante
Prazo encerrado | Nota autorizada e fora do prazo | Nenhum formulário; explica e oferece a alternativa
Não autorizada | Em processamento, rejeitada ou cancelada | Estado atual e último retorno
Sem certificado | Ausente ou vencido | Botão para resolver, sem formulário
Sem permissão | Papel não permite | Aviso e saída
Passo 1, elegibilidade em uma linha. Passo 2, motivo da lista fechada, mostrando o texto e guardando o código. Passo 3, justificativa com contador e mínimo validado enquanto se digita. Passo 4, confirmação com número, chave, tomador, valor e data, mais o aviso de que é definitivo e o consumo declarado. Passo 5, comprovante com protocolo e PDF, indo para a pasta do cliente.
A elegibilidade e o prazo são verificados no servidor, não só na tela. O prazo é recalculado no envio, porque uma tela aberta às 23h50 pode ser confirmada às 00h05.
Quando o prazo venceu, oferecer o endpoint de análise fiscal, que a ACBr expõe como POST /nfse/{id}/cancelamento/analise-fiscal, evento 101103. É a saída legítima para o caso, e existe na API.
15. Tela de substituição da NFS-e
Cancelar desfaz; substituir corrige. Por isso o elemento central da tela de substituição não é o motivo, é a comparação entre a nota original e a nova.
Há uma particularidade que define o formulário. A tabela de motivos de substituição é quase toda sobre Simples Nacional: desenquadramento, enquadramento, inclusão e exclusão retroativa de imunidade, rejeição pelo tomador. Para o erro comum — valor errado, descrição errada, tomador errado — o único código aplicável é 99, Outros. E 99 é justamente o que exige xMotivo com 15 a 255 caracteres. Na prática a tela vai usar 99 na maioria das substituições, então o campo de texto não pode ser exceção escondida: é o caminho principal e deve abrir já visível.
Passo 1, elegibilidade, com bloqueio quando já existe substituição registrada. Passo 2, motivo com seis códigos, abrindo o campo de descrição ao escolher 99. Passo 3, o que muda, com o formulário da NFS-e preenchido e apenas os campos editáveis ativos; número, série, competência e município ficam travados e visíveis. Passo 4, comparação campo por campo, com o valor antigo riscado e o novo em destaque, incluindo o efeito no ISS. Passo 5, confirmação com os três avisos. Passo 6, resultado com as duas notas lado a lado.
Se nenhum campo mudou, a tela bloqueia: substituir sem alteração é rejeitado. O servidor refaz a comparação e recusa com código próprio, mesmo que a tela deixe passar.
16. Rotas FastAPI de cancelamento e substituição
Todas as rotas devem ser declaradas acima de app.include_router(api). O padrão de erro do projeto usa detail como dicionário com codigo e texto, como no MA-01 que já existe.
Tabela 13 — Códigos NF
Código | HTTP | Situação | Mensagem ao usuário
NF-01 | 404 | Nota não encontrada ou de outro escritório | Não encontramos esta nota no seu espaço
NF-02 | 409 | Nota não autorizada | Esta nota ainda não foi autorizada
NF-03 | 409 | Nota já cancelada | Esta nota já está cancelada
NF-04 | 409 | Nota já substituída | Esta nota já foi substituída
NF-05 | 409 | Prazo encerrado | O prazo de cancelamento terminou
NF-06 | 409 | Prazo encerrou com a tela aberta | O prazo terminou enquanto a tela estava aberta
NF-07 | 422 | Justificativa curta | A justificativa precisa de pelo menos 15 caracteres
NF-08 | 422 | Motivo fora da tabela | Escolha um dos motivos da lista
NF-09 | 422 | Descrição do 99 curta | Descreva o motivo com pelo menos 15 caracteres
NF-10 | 412 | Certificado ausente ou vencido | O certificado precisa ser enviado ou renovado
NF-11 | 402 | Sem saldo de usos | Você não tem usos disponíveis neste mês
NF-12 | 409 | Chave da NFS-e não guardada | Esta nota foi emitida antes do registro da chave
NF-13 | 422 | Substituição sem alteração | Nenhum campo mudou
NF-14 | 502 | ACBr recusou | A prefeitura recusou a operação
NF-15 | 403 | Papel sem permissão | Seu papel não permite esta operação
NF-16 | 409 | Requisição repetida | Esta operação já foi enviada
Bloco de código — rota de cancelamento, com a ordem obrigatória
@api.post("/office/nfse/notas/{nota_id}/cancelar")async def nfse_cancelar(nota_id: str, body: CancelarNfseIn, ctx=Depends(office_ctx)):    _no_apoio(ctx)                                        # NF-15    n = await _nota_do_escritorio(nota_id, ctx)           # NF-01    ja = await db.nfse_eventos.find_one({"nota_id": nota_id,                                        "requisicao_id": body.requisicao_id})    if ja: return _evento_para_tela(ja)                  # idempotência    if body.motivo not in _codigos_cancelamento():        raise HTTPException(422, detail=_erro("NF-08"))    if len(body.justificativa.strip()) < 15:        raise HTTPException(422, detail=_erro("NF-07"))    prazo = _prazo_cancelamento(n)                       # recalculado AGORA    if not prazo["aberto"]:        cod = "NF-06" if prazo["encerrou_durante"] else "NF-05"        raise HTTPException(409, detail=_erro(cod))    reserva = await _cob.reservar(ctx["office_id"], "acbr", 1)    try:        r = await _acbr.cancelar_nfse(cnpj=n["emitente_cnpj"], chave=n["chave_nfse"],                                      motivo=body.motivo,                                      justificativa=body.justificativa.strip())    except _acbr.AcbrErro as e:        await _cob.devolver(reserva)        raise HTTPException(502, detail={**_erro("NF-14"), "mensagens": e.mensagens[:5]})    ev = await _registrar_evento(n, "e101101", "cancelada", r, ctx,                                 body.requisicao_id, body.justificativa)    await _cob.confirmar(reserva)    if body.client_id:        await _entregar_ao_cliente(body.client_id, nota_id, "cancelamento", r)    return _evento_para_tela(ev)
A ordem não é arbitrária. Idempotência antes de tudo, para repetição não gerar dois cancelamentos. Motivo e justificativa antes do prazo, para erro de formulário não consumir a janela. Prazo recalculado no servidor. Crédito reservado antes e devolvido em falha. Estado alterado só após sucesso, sem apagar o documento.
17. Prazos e tabela de motivos do manual da NFS-e
Tabela 14 — Modelo de prazo documentado
Situação | Prazo | Condição
Cancelamento sem anuência do Fisco | Até 5 dias da emissão | Quando o valor não exceder R$ 5.000,00
Cancelamento por autoridade fiscal | 10 dias da solicitação | Pedido feito dentro do prazo anterior
Documentos comprobatórios | 5 dias | Quando requisitados, sob pena de indeferimento
Serviço já prestado | Não autorizado | Vedação expressa
Situação que demande substituição | Não autorizado | Vedação expressa
Esse modelo vem de um decreto municipal e serve como estrutura, não como regra universal. Por isso o arquivo de prazos nasce com dias nulo no caso geral, e a tela diz “prazo conforme o ente” enquanto o município não estiver preenchido.
A tabela de motivos tem uma assimetria que derruba transmissão. O cancelamento usa códigos de um dígito: 1 Erro na Emissão, 2 Serviço não Prestado, 9 Outros. A substituição usa dois dígitos: 01 a 05 e 99. Gravar “01” onde se espera “1” faz a prefeitura rejeitar.
Bloco de código — motivos_nfse.json
{  "cancelamento": {    "formato": "um dígito",    "motivos": [      { "codigo": "1", "texto": "Erro na Emissão" },      { "codigo": "2", "texto": "Serviço não Prestado" },      { "codigo": "9", "texto": "Outros" }    ],    "x_motivo": { "max": 255, "minimo_app": 15 }  },  "substituicao": {    "formato": "dois dígitos",    "motivos": [      { "codigo": "01", "texto": "Desenquadramento de NFS-e do Simples Nacional" },      { "codigo": "02", "texto": "Enquadramento de NFS-e no Simples Nacional" },      { "codigo": "03", "texto": "Inclusão Retroativa de Imunidade/Isenção para NFS-e" },      { "codigo": "04", "texto": "Exclusão Retroativa de Imunidade/Isenção para NFS-e" },      { "codigo": "05", "texto": "Rejeição de NFS-e pelo tomador ou pelo intermediário" },      { "codigo": "99", "texto": "Outros", "exige_x_motivo": true }    ],    "x_motivo": { "obrigatorio_se": "cMotivo = 99", "min": 15, "max": 255 }  }}
18. Perfil empresa: os quatro grupos numerados
18.1 O defeito que explica a tela apagada
O dicionário GRUPOS em catalogo.py tem apenas as chaves escritorio e contabil. Não existe entrada para empresa. A consequência em cascata é direta: prateleira(itens, "empresa") não atribui o campo grupo a nenhum item, e grupos(itens, "empresa") devolve a lista vazia de GRUPOS.get("empresa", []). No frontend, ServicosEspaco faz o fallback x.grupo || "Serviços", e os oito serviços caem num único bloco sem hierarquia. Não é problema visual, é ausência de dados.
18.2 Os quatro grupos
Tabela 15 — Perfil empresa: quatro grupos, treze serviços
Grupo | Nº | Serviço | Créditos | Motor
I Exposição e risco | 01 | Auditoria de exposição ao risco por função | 3 | exposicao
I | 02 | Diagnóstico de passivo previdenciário | 4 | passivo
I | 03 | Mapa de envelhecimento do quadro | 2 | envelhecimento
I | 04 | Mapa de tempo especial por função | 2 | tempo_especial
II Auto de infração e defesa | 05 | Mapa do auto de infração | 2 | auto
II | 06 | Escolha da tese de defesa do auto | 3 | teses
II | 07 | Defesa administrativa pronta para protocolar | 3 | cobertura
III Folha e contribuição | 08 | Folha de pagamento completa | adicional mensal | folha
III | 09 | Conferência entre evento declarado e folha | 2 | folha_esocial
III | 10 | Conferência da retenção de 11% | 1 | retencao
III | 11 | Simulação da desoneração da folha | 2 | desoneracao
IV Crédito e planejamento | 12 | Conferência de compensação previdenciária | 2 | compensacao
IV | 13 | Planejamento previdenciário do sócio | 2 | simulacao
18.3 O código exato para catalogo.py
Bloco de código
GRUPOS = {    "escritorio": [ ... ],   # inalterado    "contabil":   [ ... ],   # inalterado    "empresa": [        ("Exposição e risco", ["auditoria-exposicao", "diagnostico-passivo",                               "mapa-envelhecimento", "mapa-tecnico-tempo-especial"]),        ("Auto de infração e defesa", ["mapa-auto-infracao", "tese-defensiva-auto",                                       "guia-orientacao-defesa"]),        ("Folha e contribuição", ["folha-pagamento", "conferencia-evento-folha",                                  "conferencia-retencao", "simulacao-desoneracao"]),        ("Crédito e planejamento", ["conferencia-compensacao", "planejamento-empresario"]),    ],}CONTAGEM = {"consumidor": 16, "escritorio": 21, "empresa": 13, "contabil": 22}
18.4 A função que numera
A numeração é contínua entre grupos, para que o usuário não recomece a contagem ao abrir o grupo seguinte. O numeral do grupo é romano e o número do item tem dois dígitos.
Bloco de código
ROMANO = ("I", "II", "III", "IV", "V", "VI")def numerados(itens: dict, perfil: str) -> list:    """Serviços do perfil com numeral de grupo e numeração contínua de item."""    pr = prateleira(itens, perfil)    por_slug = {it["slug"]: it for it in pr}    out, n = [], 0    for i, (nome, slugs) in enumerate(GRUPOS.get(perfil, [])):        grupo = {"ordem": ROMANO[i], "nome": nome, "itens": []}        for slug in slugs:            it = por_slug.get(slug)            if not it:                continue                      # slug do grupo que não existe no perfil            n += 1            grupo["itens"].append({**it, "numero": f"{n:02d}"})        grupo["total"] = len(grupo["itens"])        out.append(grupo)    return out
18.5 Por que os seis serviços foram acrescentados
Comparando empresa com contábil, a empresa tinha o diagnóstico do risco e não tinha a defesa. Chegava ao serviço que orienta, mas não ao que entrega a peça. Um produto vendido à empresa não pode parar na orientação.
Tabela 16 — Serviços acrescentados ao perfil empresa
Serviço | Por que faltava | Situação anterior
Escolha da tese de defesa do auto | A empresa tinha o mapa, mas não escolhia a tese | Existia só no contábil
Defesa administrativa pronta | A empresa recebia orientação, não a peça | Existia como guia-orientacao-defesa
Conferência da retenção de 11% | A empresa é a fonte pagadora; é ela que retém | Existia só no contábil
Simulação da desoneração | Decide regime, não acompanha | Existia só no contábil
Conferência de compensação | Crédito que se perde por não conferir | Existia só no contábil
Mapa de tempo especial por função | É a base do PPP e do LTCAT da empresa | Existia só no contábil
19. Catálogo completo com motores ativos
19.1 Os motores que existem no backend
O arquivo assistente_contabil.py enumera os motores em suas regras de revisão, e essa é a lista confiável do que está implementado. São onze motores: folha_esocial, retencao, restituicao_teto, desoneracao, compensacao, auto, guia_atraso, passivo, exposicao, enquadramento e isencao_ir. Além deles, empresa.py implementa auditoria por protocolos.avaliar("exposicao"), teses_citaveis, conflitos, cobertura e desfecho.
Tabela 17 — Motores e responsáveis
Motor | Módulo | O que entrega
exposicao | protocolos.avaliar / empresa.auditoria | Enquadramento por função, EPI, GFIP, LTCAT
passivo | assistente_contabil._regras | Passivo por competência, com adicional de GILRAT
auto | assistente_contabil._regras | Prazo de impugnação, decadência, multa
folha_esocial | assistente_contabil._regras | Divergência entre folha e evento declarado
retencao | assistente_contabil._regras | Retenção de 11% contra a tabela do INSS
desoneracao | assistente_contabil._regras | CPRB contra folha, com reoneração gradual
compensacao | assistente_contabil._regras | Prescrição de cinco anos, compensado acima do indevido
guia_atraso | assistente_contabil._regras | Salário mínimo, teto, indenização
enquadramento | enquadramento.cbs_ibs_esperado | Destaque de CBS e IBS na transição
isencao_ir | assistente_contabil._regras | Cinco anos, IR retido sobre rendimento
envelhecimento | dados de folha | Quem se aposenta e quando
tempo_especial | tempo_especial / tempo_tabela | Agentes, períodos, PPP
teses | empresa.teses_citaveis e conflitos | Tese vigente com dispositivo, sem resolução automática
cobertura | empresa.cobertura | Ponto da notificação contra item de defesa
19.2 O estado de cada serviço
Tabela 18 — Estado por serviço do perfil empresa
Nº | Serviço | Motor | Estado
01 | Auditoria de exposição ao risco | exposicao | Ativo
02 | Diagnóstico de passivo | passivo | Ativo
03 | Mapa de envelhecimento | envelhecimento | Ativo, com ressalva
04 | Mapa de tempo especial | tempo_especial | Ativo
05 | Mapa do auto de infração | auto | Ativo
06 | Escolha da tese de defesa | teses | Ativo
07 | Defesa administrativa pronta | cobertura | Ativo
08 | Folha de pagamento | folha | Ativo, adicional mensal
09 | Conferência evento e folha | folha_esocial | Ativo
10 | Conferência da retenção | retencao | Ativo
11 | Simulação da desoneração | desoneracao | Ativo
12 | Conferência de compensação | compensacao | Ativo
13 | Planejamento do sócio | simulacao | Ativo, com ressalva
Duas ressalvas honestas. O mapa de envelhecimento depende de dados de folha que hoje vêm do cadastro, e não há motor próprio de projeção; a entrega é a listagem ordenada por idade e tempo de contribuição. O planejamento do sócio usa o motor de simulação do consumidor, com pró-labore como entrada, e não tem motor específico de empresário.
19.3 As funções prontas que nunca viraram serviço
empresa.py tem código funcionando que não aparece no catálogo. O caso mais relevante é guia_telas(), com seis blocos e doze perguntas, uma por tela, sempre com a opção “não sei”, e com o campo provisorio marcado como True até a base curada. É um serviço inteiro pronto no backend e invisível para o usuário.
Tabela 19 — Funções prontas fora do catálogo
Função | O que faz | Recomendação
guia_telas() | Guia de seis blocos com doze perguntas | Transformar em serviço do perfil empresa
cobertura() | Mapa ponto a ponto da notificação | Já é o motor do item 07
conflitos() | Detecta tese principal contra subsidiária | Expor na tela do item 06
desfecho() | Seis desfechos, sem percentual | Expor no resultado do item 07
teses_citaveis() | Filtra tese vigente com dispositivo | Já é o motor do item 06
20. ConsultarMetadados: pré-requisito obrigatório do emitente
20.1 O campo que falta e o erro que ele causa
O payload de emissão precisa do campo provedor, com dois valores. padrao usa o provedor próprio da prefeitura, como Fiorilli, Betha, Ginfes, ISSNet ou SpeedGov, e é o default. nacional usa o Ambiente de Dados Nacional do Sistema Nacional NFS-e. O código atual monta a DPS sem esse campo. Funciona em cidade de provedor próprio, por causa do default, e falha em município migrado, com o erro que a ACBr documenta: “Esta cidade utiliza o provedor PadraoNacional. Utilize o provedor = nacional para a NFS-e Nacional.”
A migração não é exceção. A cada versão da ACBr há municípios migrando, e os releases citam Carazinho/RS, Jales/SP e Maringá/PR.
20.2 O endpoint que responde
Bloco de código — GET /nfse/metadados
GET /nfse/metadados?codigo_ibge=4115200{  "codigo_ibge": "4115200",  "uf": "PR",  "municipio": "Maringa",  "provedor": "PadraoNacional",  "ambientes": ["producao", "homologacao"],  "credenciais": ["certificado"]}
Tabela 20 — O que devolve e o que decide
Campo | Valores possíveis | O que decide no produto
provedor | PadraoNacional, ou nome do provedor (Fiorilli, Betha, Ginfes, ISSNet, SpeedGov) | O valor do campo provedor na emissão: nacional ou padrao
credenciais | ["certificado"] ou ["certificado", "login_senha"] | Se o cadastro precisa de usuário e senha do provedor municipal, além do certificado
ambientes | producao, homologacao | Se o teste de homologação do passo 5 é possível naquele município
A segunda linha é a que mais dói. Municípios com provedor próprio frequentemente exigem login e senha do provedor municipal, e o cadastro de emitente atual não tem campo para isso. O sintoma é o erro que aparece no fórum da ACBr: “O provedor que atende a este município requer credenciais de acesso (login e senha). Verifique se as informou”.
20.3 A rota que consulta e guarda
Bloco de código
@api.get("/office/acbr/metadados")async def acbr_metadados(codigo_ibge: str, ctx=Depends(office_ctx)):    """Consulta a cidade na ACBr. É o primeiro passo do cadastro de emitente."""    if not _acbr.ativo():        raise HTTPException(503, detail=_erro("AC-01"))    m = await _acbr.chamar("GET", f"/nfse/metadados?codigo_ibge={codigo_ibge}")    guardado = {        "codigo_ibge": m["codigo_ibge"],        "municipio": m.get("municipio"), "uf": m.get("uf"),        "provedor": m["provedor"],        "provedor_emissao": "nacional" if m["provedor"] == "PadraoNacional" else "padrao",        "exige_login": "login_senha" in (m.get("credenciais") or []),        "ambientes": m.get("ambientes") or [],        "consultado_em": now_utc(),    }    await db.acbr_metadados.update_one(        {"office_id": ctx["office_id"], "codigo_ibge": codigo_ibge},        {"$set": guardado}, upsert=True)    return guardado
20.4 A regra que bloqueia o cadastro
O cadastro de emitente não começa pelo CNPJ, começa pelo município. Sem metadados, o app não sabe qual provedor usar, não sabe se precisa de login e senha e não sabe se pode testar em homologação. As três decisões vêm de uma consulta só.
Tabela 21 — Bloqueios do cadastro
Situação | Código | O que a tela faz
Metadados não consultados | AC-09 | Não avança; mostra o botão “Consultar a cidade”
Provedor nacional detectado | — | Marca provedor nacional e não pede login
Exige login e senha | AC-10 | Abre os dois campos, obrigatórios
Sem homologação | AC-11 | Oculta o teste de homologação e avisa que a primeira emissão é em produção
Cidade não atendida | AC-12 | Bloqueia com a lista de cidades atendidas
20.5 O PUT de configuração que hoje não existe
Antes de emitir, a ACBr exige configurar o serviço por empresa. O código atual passa serie direto na DPS, sem nunca configurar lote, número inicial e ambiente na conta.
Bloco de código
@api.put("/office/acbr/emitentes/{cnpj}/configuracao-nfse")async def acbr_config_nfse(cnpj: str, body: ConfigNfseIn, ctx=Depends(office_ctx)):    _office_owner(ctx)    meta = await db.acbr_metadados.find_one(        {"office_id": ctx["office_id"], "codigo_ibge": body.codigo_ibge}, {"_id": 0})    if not meta:        raise HTTPException(412, detail=_erro("AC-09"))    corpo = {        "rps": {"lote": body.lote, "serie": body.serie, "numero": body.numero},        "ambiente": body.ambiente or "producao",    }    if meta["exige_login"]:        corpo["credenciais"] = {"login": body.provedor_login,                                "senha": body.provedor_senha}    await _acbr.chamar("PUT", f"/empresas/{so_digitos(cnpj)}/nfse", corpo)    await db.nfse_emitentes.update_one(        {"office_id": ctx["office_id"], "cnpj": so_digitos(cnpj)},        {"$set": {"rps_lote": body.lote, "serie": body.serie,                  "proximo_numero": body.numero,                  "provedor": meta["provedor_emissao"],                  "ambiente": corpo["ambiente"],                  "configurado_em": now_utc()}})    return {"ok": True, "provedor": meta["provedor_emissao"]}
20.6 A DPS com o campo provedor
Bloco de código
d = {    "provedor": emit.get("provedor") or "padrao",    "ambiente": emit.get("ambiente") or "producao",    "infDPS": { "tpAmb": 1 if producao() else 2, "dhEmi": agora_iso, "...": "..." },}
O campo provedor vem do emitente, que o recebeu dos metadados. Não vem de configuração manual nem de constante no código, porque a cidade muda de provedor sem avisar.
21. Lacunas do Integra Contador e do ACBr
21.1 O tipo Declarar sem serviço
O módulo declara cinco tipos e cobra por eles, e a tabela do Serpro tem faixa própria para Declarar. Entre os dezenove serviços mapeados, nenhum é do tipo Declarar: todos são Consultar, Emitir, Apoiar ou Monitorar. Os Emitir existentes geram documento, o que é emitir, não declarar. Consequência: o app lê e gera guia, mas não transmite declaração. Ressalva: _completar() carrega integra_catalogo_serpro.json, não aberto, e pode haver Declarar ali.
21.2 Obrigação declarada e nunca conferida
CONFERE_SERPRO cobre três obrigações: pgdasd, das e dctfweb. Nove obrigações apontam serviço de conferência no campo ic, e seis nunca são conferidas: das_mei, darf_prev, pis_cofins, irpj_csll, carne_leao e caixa_postal. Elas ficam como pendência perpétua na tela, mesmo quando o cliente pagou.
21.3 Nada é persistido
chamar() devolve status_http e resposta, e resumo() condensa em situação, mensagens e tem_dados. Nada é gravado. Nenhuma das onze operações classificadas como público cliente na tabela 5 pode ser entrega, porque não há onde guardar o documento.
21.4 Chamada síncrona em rota assíncrona
chamar() usa requests.post, e o docstring manda rodar em threadpool, mas nada obriga. Chamada direta de rota async def bloqueia o event loop por até 60 segundos. Usar run_in_threadpool, que o repositório já emprega.
21.5 O ACBr promete quatro funções e entrega uma
O docstring diz “cadastro do emitente, certificado A1, configuração e emissão”. O arquivo tem apenas _token, chamar, cota, dps e _msgs_doc. Das quatro, só a emissão tem base, e só a montagem da DPS, não o envio. E ativo() verifica credencial de API, não certificado: um escritório com certificado vencido passa por ativo() == True.
21.6 Conta única, pré-paga e sem alerta
cota() lê os créditos pré-pagos de uma conta única da plataforma. Não há alerta de saldo baixo, isolamento por escritório nem registro de qual escritório consumiu o quê. Se a cota zerar, todos param ao mesmo tempo.
21.7 Operações fiscais ausentes
Tabela 22 — Operações ausentes
Operação | Documento | Situação
Inutilização de numeração | NF-e, NFC-e | Ausente; obrigatória quando há salto de número
Status do serviço da SEFAZ | Todos | Ausente; deveria ser o primeiro passo
Manifestação do destinatário | NF-e recebida | Ausente
Carta de correção | NF-e | No console, sem função no módulo
Cancelamento | Todos | No console, sem função no módulo
22. As seis rotas ausentes
As rotas usam o formato das NF, mas com séries novas: AC para ACBr e IC para Integra. NF-16 já está em uso, e reutilizar número criaria ambiguidade na tradução do erro pela tela.
Tabela 23 — Códigos ACBr
Código | HTTP | Situação | Mensagem
AC-01 | 503 | Credencial da ACBr ausente | A integração fiscal está indisponível
AC-02 | 412 | Certificado do escritório ausente | Envie o certificado A1 do escritório
AC-03 | 412 | Certificado vencido | O certificado venceu
AC-04 | 422 | CNPJ do certificado não confere | O certificado é de outro CNPJ
AC-05 | 409 | Emitente já cadastrado | Esta empresa já está cadastrada
AC-06 | 409 | Emitente com nota não pode ser excluído | Esta empresa já emitiu notas
AC-07 | 402 | Cota da conta ACBr esgotada | A cota fiscal da plataforma acabou
AC-08 | 502 | ACBr recusou a consulta | Não foi possível consultar agora
Tabela 24 — Códigos Integra
Código | HTTP | Situação | Mensagem
IC-01 | 503 | Integra desligado | O Integra Contador não está disponível
IC-02 | 412 | Certificado do contratante ausente | A plataforma precisa do certificado
IC-03 | 403 | CNPJ do e-CNPJ divergente | Configuração fiscal inconsistente
IC-04 | 403 | Sem procuração do cliente | O cliente não autorizou o escritório
IC-05 | 409 | Procuração vencida | A procuração venceu
IC-06 | 422 | Cliente sem documento válido | O cadastro precisa de CPF ou CNPJ
IC-07 | 429 | Limite do Serpro | Muitas consultas em pouco tempo
IC-08 | 502 | Serpro recusou | O Serpro recusou a consulta
Bloco de código — rota de status
@api.get("/office/acbr/status")async def acbr_status(ctx=Depends(office_ctx)):    if not _acbr.ativo():        return {"pronto": False, "bloqueio": _erro("AC-01")}    cert = await _certificado_do_escritorio(ctx["office_id"])    if not cert:        return {"pronto": False, "bloqueio": _erro("AC-02")}    if not _cert_valido(cert):        return {"pronto": False, "bloqueio": _erro("AC-03"), "vence_em": cert["valido_ate"]}    cota = await _acbr.cota()    if (cota.get("saldo") or 0) <= 0:        return {"pronto": False, "bloqueio": _erro("AC-07")}    emitentes = await db.nfse_emitentes.find(        {"office_id": ctx["office_id"]}, {"_id": 0, "cert_senha": 0}).to_list(50)    return {"pronto": bool(emitentes), "emitentes": emitentes,            "certificado": {k: cert[k] for k in ("nome", "documento", "valido_ate")},            "cota": cota.get("saldo"), "producao": _acbr.producao()}
As seis rotas são status, cadastro de emitente, listagem de notas, procurações do Integra, certificado do cliente e execuções do Integra. Todas verificam a conexão antes de tudo, o certificado antes de qualquer chamada externa, reservam o uso antes e devolvem em falha, gravam a execução e devolvem erro com codigo e texto.
23. Cadastro de emitente e certificado do ACBr
Sem emitente cadastrado e certificado válido, nenhuma operação funciona. O NfeGuiada trata isso hoje com um texto sem ação e um botão Emitir desabilitado.
Passo 1, município. O usuário informa o CEP ou o código IBGE, e o app chama o ConsultarMetadados. É o passo que define provedor, credenciais e ambientes, e nada avança sem ele.
Passo 2, identificação. O CNPJ é consultado para trazer razão social e situação cadastral.
Passo 3, dados fiscais. Regime em lista fechada, inscrição municipal e estadual quando exigidas, série e lote inicial da DPS. Se os metadados indicaram login, os campos de usuário e senha do provedor aparecem aqui, obrigatórios.
Passo 4, certificado. Upload do .pfx ou .p12 com o seletor que aceita qualquer tipo e valida pela extensão. A senha é usada e descartada. O app mostra titular, CNPJ e validade, e não avança se o CNPJ divergir.
Passo 5, envio e configuração. O certificado é transmitido, o emitente é criado e o PUT de configuração da NFS-e é aplicado com lote, série, número inicial, ambiente e provedor.
Passo 6, teste em homologação, quando o município oferecer. Emite uma NFS-e com valor simbólico e confirma a configuração. Quando o município não tiver homologação, o passo é oculto e a tela avisa que a primeira emissão é em produção.
Bloco de código — registro do emitente
{  "office_id": "of_...", "cnpj": "12345678000199",  "nome": "Empresa Exemplo LTDA", "regime": "simples",  "codigo_municipio": "1501402", "municipio": "Belém", "uf": "PA",  "provedor": "padrao", "provedor_nome": "Fiorilli",  "exige_login": false, "ambientes": ["producao", "homologacao"],  "serie": "1", "rps_lote": 1, "proximo_numero": 1,  "inscricao_municipal": "123456", "inscricao_estadual": null,  "cert_nome": "EMPRESA EXEMPLO LTDA", "cert_documento": "12345678000199",  "cert_valido_ate": "2027-08-14",  "cert_storage_path": "inss-facil/acbr_certs/of_.../abcd1234",  "status": "pronto", "homologada_em": "2026-12-15T09:20:00-03:00"}
24. Acompanhamento, agendamento e publicações
24.1 Publicações: construído
As publicações não são cadastradas à mão, são capturadas pela API pública do DJEN do CNJ, por OAB monitorada. O DjenCard permite incluir OAB com número, UF e apelido, respeitando o limite do plano. O DjenCalendario mostra os prazos do mês em calendário colorido por urgência, com responsável e registro de quem concluiu.
Tabela 25 — Rotas do DJEN confirmadas
Rota | Função
GET /office/djen | Situação do monitoramento, OABs ativas, limite e última falha
GET /office/djen/publicacoes | Publicações capturadas
POST /office/djen/oabs | Incluir OAB
DELETE /office/djen/oabs/{numero}/{uf} | Retirar OAB
POST /office/djen/prazo | Criar prazo com vencimento confirmado
GET /office/djen/prazos?mes= | Prazos do mês
POST /office/djen/prazos/{tarefa_id}/feito | Marcar ou desfazer conclusão
Cada publicação traz tipo, tribunal, data de disponibilização, processo, órgão, texto e link da certidão oficial. O prazo nasce de sugestão de 15 dias úteis e só é criado depois que o advogado confirma a data, decisão correta, porque prazo é ato privativo. Há busca diária em segundo plano no celular, com limitação honesta na web: no navegador só roda ao tocar no botão.
24.2 Acompanhamento: parcial
Existe o destino “CRM > Acompanhamento”, com título, urgência calculada, responsável e autor da conclusão. O server.py tem /office/processos e uma listagem de prazos que ordena abertos primeiro, do mais urgente, com vencidos no fim. Falta o ciclo administrativo: não há vínculo entre prazo do DJEN e caso, nem entre caso e pedido no INSS, e a exigência existe como rota isolada, sem prazo próprio.
24.3 Agendamento: existe e está desligado
Há um sistema extenso: appointments com cancelamento, remarcação, RSVP por link assinado, lembretes em três janelas e sincronização com Google Agenda; legal_meetings com compra, proposta e escolha; e a consulta médica sincronizada na agenda da equipe. Mas o arquivo registra que o marketplace foi desligado em 03/12/2026 e que essas rotas “respondem 410”. E não existe agenda no espaço do escritório: o DjenCalendario é calendário de prazos, não de compromissos.
24.4 APB: sigla não encontrada
Não há ocorrência de “apb” ou “APB” no backend lido. O equivalente funcional é o DJEN, descrito em 24.1. Se a sigla nomeia um módulo planejado, ele não existe no código.
25. Layouts de referência
Os layouts abaixo são wireframes técnicos em texto, com a estrutura, os rótulos e a ordem dos elementos. Servem para o desenvolvedor montar a tela sem ambiguidade. As telas geradas como imagem nesta conversa seguem a mesma estrutura e podem ser usadas como referência visual. Os ícones são indicados pela posição no wireframe, sem glifos.
25.1 Aba Serviços no desktop
Numeral do grupo à esquerda, nome do grupo, total à direita e chevron. Cada cartão traz o número do item antes do ícone. O peso de custo aparece num selo com borda, e não como texto solto.
Layout 25.1 — Aba Serviços no desktop
┌──────────────────────────────────────────────────────────────────────┐│  [    Buscar serviço ou documento                                 ]  ││                                                                      ││  Ações frequentes                                                    ││  [   Emitir NFS-e · Nota de serviço                            → ]  ││                                                                      ││  Filtrar   ( Todos )   ( Uso interno )   ( Entrega ao cliente )      ││                                                                      ││  ┌────────────────────────────────────────────────────────────────┐  ││  │ I   Exposição e risco                                     4  ▾ │  ││  └────────────────────────────────────────────────────────────────┘  ││   ┌───────────────────────────────┐  ┌───────────────────────────────┐││   │ 01     Auditoria de exposição │  │ 02      Diagnóstico de passivo│││   │         ao risco por função   │  │         previdenciário        │││   │                               │  │                               │││   │ [ 3 créditos ]                │  │ [ 4 créditos ]   ! borda      │││   │    Saiba mais                 │  │    Saiba mais                 │││   │ [ Usar o serviço            →]│  │ [ Usar o serviço            →]│││   └───────────────────────────────┘  └───────────────────────────────┘││   ┌───────────────────────────────┐  ┌───────────────────────────────┐││   │ 03     Mapa de envelhecimento │  │ 04      Mapa de tempo especial│││   │         do quadro             │  │         por função            │││   │ [ 2 créditos ]                │  │ [ 2 créditos ]                │││   │ [ Usar o serviço            →]│  │ [ Usar o serviço            →]│││   └───────────────────────────────┘  └───────────────────────────────┘││                                                                      ││  ┌────────────────────────────────────────────────────────────────┐  ││  │ II  Auto de infração e defesa                             3  ▴ │  ││  └────────────────────────────────────────────────────────────────┘  ││   ┌───────────────────────────────┐  ┌───────────────────────────────┐││   │ 05      Mapa do auto de       │  │ 06      Escolha da tese de    │││   │         infração              │  │         defesa do auto        │││   │ [ 2 créditos ]                │  │ [ 3 créditos ]                │││   └───────────────────────────────┘  └───────────────────────────────┘│└──────────────────────────────────────────────────────────────────────┘
25.2 Aba Serviços no celular
Layout 25.2 — Aba Serviços no celular
┌─────────────────────────────┐│ ←   Serviços                │├─────────────────────────────┤│ [   Buscar serviço       ]  ││                             ││ (Todos) (Interno) (Entrega) ││                             ││ ┌─────────────────────────┐ ││ │ I  Exposição e risco 4 ▾│ ││ └─────────────────────────┘ ││ ┌─────────────────────────┐ ││ │ 01      Auditoria de    │ ││ │         exposição ao    │ ││ │         risco por função│ ││ │ [ 3 créditos ]          │ ││ │    Saiba mais           │ ││ │ [ Usar o serviço     → ]│ ││ └─────────────────────────┘ ││ ┌─────────────────────────┐ ││ │ 02      Diagnóstico de  │ ││ │         passivo         │ ││ │ [ 4 créditos ]          │ ││ │ [ Usar o serviço     → ]│ ││ └─────────────────────────┘ │└─────────────────────────────┘
25.3 Os três pesos de custo
Layout 25.3 — Os três pesos de custo
  ZERO — não consome crédito  ┌─────────────────────────────────┐  │ Sem consumir crédito            │  fundo terciário, texto na cor da marca  └─────────────────────────────────┘  FRANQUIA — usa cota fiscal própria  ┌─────────────────────────────────┐  │ Franquia de notas               │  mesmo peso do zero, rótulo distinto  └─────────────────────────────────┘  LEVE — até 2 créditos  ┌─────────────────────────────────┐  │ 2 créditos                      │  fundo neutro, borda fina  └─────────────────────────────────┘  ALTO — 3 créditos ou mais  ┌─────────────────────────────────┐  │ 4 créditos                      │  fundo de aviso, borda de aviso  └─────────────────────────────────┘  OFF — indisponível  ┌─────────────────────────────────┐  │ Indisponível                    │  fundo distinto, texto legível  └─────────────────────────────────┘
25.4 Cadastro de emitente, passo 1, com metadados
Layout 25.4 — Cadastro de emitente, passo 1
┌────────────────────────────────────────────────────────┐│ ←  Cadastrar emitente                     1 de 6       │├────────────────────────────────────────────────────────┤│ Onde a empresa emite?                                  ││ A cidade define o provedor usado na nota.              ││                                                        ││ CEP ou código IBGE                                     ││ [ 66010-000                      ]  [ Consultar ]      ││                                                        ││ ┌────────────────────────────────────────────────────┐ ││ │ Cidade       Belém / PA                            │ ││ │ Provedor     Fiorilli (provedor da prefeitura)     │ ││ │ Envio        provedor = padrao                     │ ││ │ Credenciais  certificado + login e senha !         │ ││ │ Ambientes    produção e homologação                 │ ││ └────────────────────────────────────────────────────┘ ││                                                        ││         [ Continuar ]        (desabilitado sem metadados)│└────────────────────────────────────────────────────────┘
25.5 Fluxo de emissão, passo 1
Layout 25.5 — Fluxo de emissão, passo 1
┌────────────────────────────────────────────────────────┐│ ←  Emitir nota                                         │├────────────────────────────────────────────────────────┤│ O que você vai emitir?                                 ││                                                        ││ ┌────────────────────────────────────────────────────┐ ││ │ NFS-e — nota de serviço                         ▸  │ ││ │ Para honorários e serviços prestados               │ ││ └────────────────────────────────────────────────────┘ ││ ┌────────────────────────────────────────────────────┐ ││ │ NF-e — nota de produto                          ▸  │ ││ │ Para venda de mercadoria                           │ ││ └────────────────────────────────────────────────────┘ ││ ┌────────────────────────────────────────────────────┐ ││ │ NFC-e — cupom ao consumidor                     ▸  │ ││ └────────────────────────────────────────────────────┘ ││ ┌────────────────────────────────────────────────────┐ ││ │ CT-e — transporte                               ▸  │ ││ └────────────────────────────────────────────────────┘ ││ ┌────────────────────────────────────────────────────┐ ││ │ MDF-e — manifesto de carga                      ▸  │ ││ └────────────────────────────────────────────────────┘ │└────────────────────────────────────────────────────────┘
25.6 Tela de cancelamento
Layout 25.6 — Tela de cancelamento
┌────────────────────────────────────────────────────────┐│ ←  Cancelar NFS-e                           1 de 4     │├────────────────────────────────────────────────────────┤│ Nota 412 · autorizada em 15/12/2026                    ││ ● Pode ser cancelada · prazo conforme o município      ││                                                        ││ Por que cancelar                                       ││ ( ) 1  Erro na Emissão                                 ││ ( ) 2  Serviço não Prestado                            ││ ( ) 9  Outros                                          ││                                                        ││                    [ Continuar ]                       │├────────────────────────────────────────────────────────┤│ Justificativa                                          ││ [                                                    ] ││ [                                                    ] ││ 12 de 15 caracteres mínimos                            ││ [ Voltar ]                       [ Continuar ]         │├────────────────────────────────────────────────────────┤│ Confirme o cancelamento                                ││ Nota      412                                          ││ Chave     ...50 dígitos...                             ││ Tomador   Empresa Exemplo LTDA                         ││ Valor     R$ 1.500,00                                  ││                                                        ││ O cancelamento é definitivo.                           ││ A numeração não é reaproveitada.                       ││ Esta operação consome 1 uso do seu plano.              ││                                                        ││ [ Cancelar a nota 412 ]                                │├────────────────────────────────────────────────────────┤│ Nota cancelada                                         ││ Situação   Evento registrado                           ││ Protocolo  123456789012345                             ││ [ Baixar comprovante em PDF ]                          ││ [ Enviar para a pasta do cliente ]                     │└────────────────────────────────────────────────────────┘
25.7 Tela de substituição da NFS-e
Layout 25.7 — Tela de substituição da NFS-e
┌────────────────────────────────────────────────────────┐│ ←  Substituir NFS-e                         1 de 5     │├────────────────────────────────────────────────────────┤│ Nota 412 · R$ 1.500,00 · autorizada em 15/12/2026      ││                                                        ││ Por que substituir                                     ││ ( ) 01  Desenquadramento do Simples Nacional           ││ ( ) 02  Enquadramento no Simples Nacional              ││ ( ) 03  Inclusão retroativa de imunidade/isenção       ││ ( ) 04  Exclusão retroativa de imunidade/isenção       ││ ( ) 05  Rejeição pelo tomador ou intermediário         ││ (•) 99  Outros                                         ││                                                        ││ Descreva o motivo            (obrigatório em Outros)   ││ [                                                    ] ││ 38 de 255 caracteres · mínimo 15                        ││                                                        ││                    [ Continuar ]                       │├────────────────────────────────────────────────────────┤│ O que muda                                             ││ Descrição do serviço                                   ││   antes  Consultoria previdenciária                    ││   agora  Consultoria previdenciária e revisão          ││ Valor do serviço                                       ││   antes  R$ 1.500,00                                   ││   agora  R$ 1.800,00                                   ││ ISS (alíquota 5%)                                      ││   antes  R$ 75,00                                      ││   agora  R$ 90,00                                      ││ Não mudam: número, série, competência, município       ││                                                        ││ [ Voltar ]                       [ Continuar ]         │├────────────────────────────────────────────────────────┤│ Confirme a substituição                                ││ A nota 412 não é apagada: passa a "substituída".       ││ A nova nota recebe número novo, e a chave da 412 vai   ││ no grupo de substituição.                              ││ Esta operação consome 1 uso do seu plano.              ││                                                        ││ [ Substituir a nota 412 ]                              │├────────────────────────────────────────────────────────┤│ Pronto                                                 ││ Nova nota  418 · chave ...50 dígitos...                ││ Nota 412   substituída                                 ││ [ PDF da nova ]  [ PDF da substituída ]  [ XML ]       ││ [ Enviar para a pasta do cliente ]                     │└────────────────────────────────────────────────────────┘
25.8 CRM e acompanhamento
Layout 25.8 — CRM e acompanhamento
┌──────────────────────────────────────────────────────────────────────┐│  CRM  ›  Acompanhamento                                              │├──────────────────────────────────────────────────────────────────────┤│  Cliente          Caso            Etapa      Prazo        Crédito     ││  ─────────────────────────────────────────────────────────────────  ││  Empresa A LTDA   Documental      Leitura    3 dias          3      ›││  Empresa B LTDA   Auto nº 1234    Defesa     Hoje  !         3      ›││  Empresa C LTDA   Folha 11/2026   Conferir   Vencido !       2      ›││  Empresa D LTDA   Passivo         Análise    12 dias         4      ›│└──────────────────────────────────────────────────────────────────────┘
25.9 Prazos do DJEN
Layout 25.9 — Prazos do DJEN
┌────────────────────────────────────────────────────────┐│ ‹   Prazos do DJEN · dezembro de 2026              ›   │├────────────────────────────────────────────────────────┤│  D    S    T    Q    Q    S    S                        ││                   1    2    3    4                     ││  5    6    7    8    9   10   11                       ││ 12   13   14  [15]  16   17   18                       ││ 19   20   21   22   23   24   25                       ││ 26   27   28   29   30   31                            ││                                                        ││  ● Vencido   ● Até 3 dias   ● Até 7 dias               ││  ● Mais de 7 dias   ● Feito                            │├────────────────────────────────────────────────────────┤│ Prazo · Contestação                                    ││ Faltam 3 dias · veja em CRM › Acompanhamento           ││ Responsável: Alex Melem                                ││ [ Marcar como feito ]                                  │└────────────────────────────────────────────────────────┘
26. Divergências identificadas no repositório
1. A interface promete uma emissão por crédito em três pontos, e a chamada custa R$ 0,48 para um crédito de R$ 9,98. Corrigir conforme a seção 3.5.
2. A interface promete que PDF, XML, cancelamento e eventos não consomem crédito. A documentação da ACBr mostra que cancelamento e eventos consomem, e que o download só é isento na primeira vez.
3. A constante CONTAGEM em catalogo.py espera 13 no consumidor, 20 no escritório, 8 na empresa e 22 no contábil, somando 63. O CSV tem 16, 21, 7 mais a folha, e 22. Como validar() compara com a constante, ela falha silenciosamente. A seção 18.3 traz o valor correto.
4. GRUPOS não tem entrada para o perfil empresa. É a causa direta do bloco único na aba Serviços.
5. Os preços de plano não estão no repositório; vêm da API /office/billing.
6. O semestral em planos.tsx traz “Semestral −10%” e o anual “Anual −20%”. Material que diga 15% está errado.
7. Os adicionais em planos.tsx são marca própria, IA por conversa, folha de pagamento e peças judiciais, todos a R$ 49,90 por mês.
8. peca-judicial-recurso está bloqueado para o contábil, com o motivo no código: ato privativo de advogado, Lei 8.906/1994, art. 1º.
9. A chave da NFS-e não é persistida na emissão. Sem ela, a substituição não funciona.
27. Resumo executivo e ordem de execução
27.1 Resumo
1. O padrão é coerente com custo: 1 crédito equivale a 20 usos de R$ 0,48. A regra de 1 crédito por emissão está rejeitada.
2. Uma emissão consome 1 uso, ou cinco por cento de um crédito. O consumo da ACBr é por documento, e o primeiro download de XML é isento.
3. Falta o campo provedor na emissão. Sem ele, a nota não sai em município do Padrão Nacional.
4. O ConsultarMetadados é pré-requisito do cadastro: define provedor, credenciais e ambientes.
5. O perfil empresa tem quatro grupos e treze serviços, com numeração contínua e motor definido para cada um.
6. A aba Serviços passa a ter numeral de grupo, número de item e três pesos de custo, e deixa de apagar o item indisponível.
7. O ciclo de vida da nota tem quatro operações, com chSubstda apontando para a NFS-e.
8. Cancelamento e substituição usam tabelas de motivo de formatos diferentes, um e dois dígitos.
9. A elegibilidade, o prazo e a comparação de campos são verificados no servidor.
10. Publicações já está construído, acompanhamento é parcial e o escritório não tem agenda.
27.2 Ordem de execução
1. Acrescentar a entrada empresa em GRUPOS e corrigir CONTAGEM.
2. Criar credito_fiscal.py e corrigir as três frases de consumo.
3. Implementar o ConsultarMetadados e o PUT de configuração da NFS-e.
4. Persistir chave_nfse e guardar o XML no primeiro download.
5. Redesenhar a aba Serviços com numeração e pesos.
6. Declarar as rotas das seções 16 e 22 acima do include_router.
7. Corrigir o beco sem saída do botão de confirmar e os demais pontos da seção 6.
8. Construir as telas de cancelamento e substituição com os layouts da seção 25.
Fechamento
Seis verificações antes de codar.
1. Buscar “acbr” no repositório para localizar /office/acbr/operacoes, ainda não encontrada.
2. Abrir integra_catalogo_serpro.json e verificar se há serviços Declarar.
3. Completar CONFERE_SERPRO para as seis obrigações que nunca são conferidas.
4. Confirmar se há entrada para “empresa” no dicionário GRUPOS do ambiente em execução.
5. Verificar se o mapa de envelhecimento e o planejamento do sócio têm motor próprio ou usam motor emprestado.
6. Decidir se o agendamento do escritório será construído ou se o marketplace volta.