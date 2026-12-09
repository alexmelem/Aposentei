# Aposentei! — Guia para criação do site (Hostinger)

Versão: dezembro/2026

## 1. O que é o Aposentei!
Aplicativo de serviços previdenciários, jurídicos, contábeis e empresariais, com análise por IA de documentos do INSS (CNIS, CTPS, PPP, carta de concessão). Atende 4 perfis: Pessoa física, Escritório de advocacia, Contabilidade e Empresa.

Proposta de valor: "Descubra seu direito, saiba quando e com quanto se aposentar e faça o pedido certo no INSS — em linguagem simples."

## 2. Links para usar no site

O app é mobile (Android/iOS). O endereço https://inss-facil-1.emergentagent.host abre uma página com o QR code do app (Expo Go), e não as telas do app no navegador.

### 2.1 Botões principais (recomendado)
| Botão no site | Link |
|---|---|
| Assinar (página de planos e pagamento) | https://inss-facil-1.emergentagent.host/api/assinar |
| Usar no computador (versão web completa) | https://inss-facil-1.emergentagent.host/api/web/ |
| Entrar / Criar conta (web) | https://inss-facil-1.emergentagent.host/api/web/pin |
| Planos dentro do app (web) | https://inss-facil-1.emergentagent.host/api/web/planos |
| Pagamentos (web) | https://inss-facil-1.emergentagent.host/api/web/billing |
| Baixar o app / Começar agora | https://inss-facil-1.emergentagent.host (QR code, enquanto o app não estiver nas lojas) |
| Google Play | (link da Play Store, disponível após publicar pelo botão Publish) |
| App Store | (link da App Store, disponível após publicar pelo botão Publish) |

### 2.2 Links diretos para telas do app (deep links)
Funcionam no celular que tem o app instalado (versão das lojas). Use como botões secundários, sempre junto do botão de baixar.

| Função | Deep link |
|---|---|
| Entrar / Acessar a conta | aposentei://pin |
| Criar conta / Escolher perfil | aposentei://choose-profile |
| Planos e assinatura | aposentei://planos |
| Pagamentos e faturas | aposentei://billing |
| Serviços (início) | aposentei:// |
| Serviço específico (pessoa física) | aposentei://servico/NOME-DO-SERVICO (ex.: aposentei://servico/simulacao-beneficio) |
| Meu escritório (perfis profissionais) | aposentei://escritorio |
| Ajuda / Suporte | aposentei://help |
| Indicação (convide um amigo) | aposentei://referral |
| Contato | aposentei://contact |

Lista de serviços com o endereço de cada um: seção 5.

## 3. Identidade visual (paleta oficial)
Cores tiradas do logo. Use sempre o logo original, sem alterar.

| Uso | Cor | Hex |
|---|---|---|
| Azul-marinho (principal, botões, títulos) | Azul do logo | #24396B |
| Azul escuro (rodapé, fundos invertidos) | Marinho profundo | #1E2F55 |
| Verde-azulado (apoio, ícones secundários) | Verde do logo | #4F8C8A |
| Fundo de destaque suave (cartões, selos) | Azul-gelo | #E3EEF0 |
| Dourado (selos, realces, "mais vendido") | Dourado do logo | #E9B23C |
| Fundo da página | Branco | #FFFFFF |
| Fundo alternado de seções | Cinza-azulado claro | #F4F8F8 |
| Texto principal | Grafite | #1F1F1F |
| Texto secundário | Cinza | #56656A |
| Linhas e bordas | Cinza claro | #D9E3E6 |
| Sucesso | Verde | #1E6B47 |
| Atenção | Âmbar | #8A5A00 |
| Erro | Vermelho | #B42318 |

Degradê (só em detalhes): #24396B → #3A5F7A → #4F8C8A.

Diretrizes:
- Público com muitas pessoas idosas: letra grande (mínimo 16 px no corpo, 18 px recomendado), alto contraste, botões com no mínimo 48 px de altura.
- Linguagem simples, sem termos técnicos sem explicação; frases curtas.
- Cartões com ícone + título + subtítulo + botão "Saiba mais" (lâmpada) que abre a explicação completa.
- Bordas arredondadas (12–16 px), sombras leves, muito espaço em branco.
- Não usar laranja como cor principal.

## 4. Planos e assinatura (somente assinatura, sem venda avulsa)
Os mesmos planos para todos os perfis:

| Plano | Mensal | Créditos de IA por mês |
|---|---|---|
| Básico | R$ 49,90 | 5 |
| Intermediário | R$ 149,90 | 10 |
| Pró | R$ 229,90 | 20 |

Regras para comunicar no site:
- Recorrência: mensal; semestral com 10% de desconto; anual com 20% de desconto.
- Créditos renovam todo mês e não acumulam.
- 1 crédito por serviço que usa IA; serviços sem IA (triagem, acompanhamento, BPC, auxílio-acidente e outros) estão liberados na assinatura.
- Extras configuráveis: peças e documentos extras e usuários extras (R$ 49,90 por usuário/mês).
- A assinatura vale para a conta: dá para trocar de perfil (pessoa física, escritório, contabilidade, empresa) e usar os serviços de todos com os mesmos créditos.
- Quem cancelou mantém o histórico e pode voltar com 10% de desconto no primeiro mês.
- Pagamento dentro do app (tela Planos / Pagamentos).

## 5. Serviços por perfil

### 5.1 Pessoa física (aposentei://servico/...)
| Serviço | Endereço | O que faz |
|---|---|---|
| Descobrir o meu direito (grátis) | diagnostico-caso | Perguntas simples para saber se tem direito e o próximo passo. |
| Raio-X do CNIS e da carteira | relatorio-caso | Tempo que já conta, o que falta e as regras que servem. |
| Raio-X com tempo especial | relatorio-caso-especial | Histórico + análise do PPP (insalubridade/periculosidade). |
| Conferir o valor do benefício | revisao-beneficio | Revisão da carta de concessão e quanto deveria pagar. |
| Meu pagamento não caiu | pagamento-nao-recebido | Meses não pagos ou com desconto indevido e pedido para receber. |
| Quando e com quanto me aposento | simulacao-beneficio | Simulação por todas as regras, com data e valor. |
| Pedir o meu benefício ao INSS | requerimento-beneficio | Documentos, passo a passo no Meu INSS e valor estimado em cada regra. |
| Recorrer da negativa do INSS | recurso-negativa | Recurso guiado, pronto para enviar. |
| Preparar para a perícia médica | preparacao-pericia | Roteiro, documentos e perguntas comuns. |
| Acompanhar o pedido no INSS | acompanhamento-caso | Prazos, avisos e documentos em um só lugar. |
| Isenção de IR por doença grave | isencao-ir-doenca-grave | Pedido de isenção e restituição. |
| INSS pago acima do teto | restituicao-teto | Cálculo e pedido de devolução. |
| Contribuições atrasadas | guia-contribuicao-atraso | Guia com o valor certo. |
| Planejamento Previdenciário do Empresário | planejamento-empresario | Pró-labore e contribuição ideais. |
| BPC/LOAS | bpc-loas | Direito ao salário mínimo para idoso ou pessoa com deficiência de baixa renda. |
| Auxílio-acidente | auxilio-acidente | Indenização mensal por sequela de acidente. |

### 5.2 Escritório de advocacia (Meu escritório)
- Leitura e conferência: leitura do CNIS; CNIS + PPP; conferência da carta de concessão; conferência dos pagamentos.
- Análise e simulação: correção de vínculos do CNIS; simulação de aposentadoria; pedido de benefício do cliente; análise de revisão.
- Recurso e entrega: recurso administrativo; peça judicial a partir do recurso; petição inicial; petição de revisão; pedido dos meses não pagos; preparação para perícia.
- Imposto e contribuição: isenção de IR; restituição acima do teto; guia em atraso; planejamento do empresário; defesa de auto de infração.
- Sem custo: triagem do caso; acompanhamento dos casos.

### 5.3 Contabilidade
- Folha e contribuição: folha de pagamento completa; conferência do eSocial; retenção de 11%; desoneração da folha; compensação previdenciária.
- Risco e passivo: exposição por função (tempo especial); passivo previdenciário; mapa de aposentadorias da equipe.
- Auto de infração: leitura e minuta; escolha da tese; defesa administrativa.
- Tempo especial: mapa técnico por função.
- Serviços do trabalhador: pedido de benefício; simulação; revisão; recurso; perícia.
- Imposto e contribuição: enquadramento tributário (Simples/Presumido/Real); isenção de IR; restituição acima do teto; guia em atraso; planejamento do empresário.

### 5.4 Empresa
Folha de pagamento; exposição por função; defesa de auto de infração; defesa administrativa; conferência do eSocial; mapa de aposentadorias; passivo previdenciário; planejamento do empresário; enquadramento tributário.

## 6. Funções atuais do app (para a página "Como funciona")
1. **Leitura automática de documentos**: CNIS, CTPS, PPP e carta de concessão por foto (com moldura guiada) ou PDF; preenche os formulários sozinho e mostra campo a campo para o cliente confirmar.
2. **Comparação CNIS x carteira**: aponta vínculos que faltam ou divergem e gera o pedido de acerto pronto para o Meu INSS.
3. **Simulação por todas as regras**: regras de transição (pontos, idade progressiva, pedágios 50% e 100%), direito adquirido (antes de 2019 e proporcional da EC 20/1998), professor, rural, híbrida, especial (15/20/25 anos) e pessoa com deficiência; valor estimado com fator previdenciário quando aplicável; datas pelo dia do aniversário.
4. **Tempo especial**: identifica funções de risco, pede o PPP, explica LTCAT e converte o tempo especial até 13/11/2019.
5. **Gráficos e relatório em PDF**: comparação das regras lado a lado e cumprimento da regra mais vantajosa (carência, tempo, idade e valor), com base normativa.
6. **Ajuda em toda escolha**: lâmpada "Não sei qual escolher" com explicação de cada opção.
7. **Meu escritório**: painel com números, ações rápidas, clientes em cartões (WhatsApp/ligar), ficha do cliente com etapas, checklist de documentos com progresso, linha do tempo do CNIS com pendências por cor, salários mês a mês, pedido de acerto por vínculo, relatório de pendências em PDF e cálculos preenchidos com o CNIS da ficha.
8. **Acompanhamento**: avisos de prazos e mudanças (para assinaturas ativas).
9. **Assinatura com créditos**: planos mensal, semestral e anual; oferta de retorno para quem cancelou.

## 7. Estrutura sugerida do site
1. **Topo**: logo + menu (Como funciona · Serviços · Planos · Para profissionais · Ajuda) + botão "Baixar o app".
2. **Hero**: título "Descubra quando e com quanto você se aposenta"; subtítulo curto; botões "Começar grátis" e "Ver planos"; imagem do celular com o app.
3. **Como funciona (3 passos)**: Envie o CNIS por foto → O app confere e calcula → Faça o pedido certo no INSS.
4. **Serviços para você**: cartões com ícone (seção 5.1), destaque para BPC/LOAS e Auxílio-acidente.
5. **Para profissionais**: três colunas — Escritórios, Contabilidades, Empresas — com os principais serviços e o botão "Conhecer o Meu escritório".
6. **Planos**: três cartões (Básico, Intermediário, Pró), seletor Mensal/Semestral/Anual, selo dourado no plano recomendado.
7. **Confiança**: base normativa (IN PRES/INSS 128/2022, Portarias DIRBEN 990 a 999/2022, EC 103/2019), segurança dos dados (LGPD), depoimentos.
8. **Perguntas frequentes**: créditos, cancelamento, documentos necessários, diferença entre os planos.
9. **Rodapé**: links de Ajuda, Contato, Termos e Privacidade, lojas de aplicativos, redes sociais.

## 8. Textos curtos prontos
- "Seu CNIS conferido em minutos, em linguagem simples."
- "Todas as regras de aposentadoria comparadas — inclusive as antigas."
- "Pedido de benefício pronto, com o valor estimado em cada regra."
- "Para escritórios: do CNIS ao pedido de acerto, tudo na ficha do cliente."
