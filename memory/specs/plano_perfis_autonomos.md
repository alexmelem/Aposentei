# Plano — Perfis autônomos com assinatura própria (dez/2026)

## Como está hoje
- Cada espaço (Escritório/Advocacia, Contabilidade, Empresa) já tem a sua assinatura (Básico, Intermediário, Pró) e o seu catálogo de serviços (matriz serviço × perfil).
- Ponto de NÃO autonomia: `_office_cobranca` e `_sub_espaco_da_conta` — num espaço sem assinatura, os créditos saem de outro espaço da mesma pessoa que tem assinatura. Ou seja, uma assinatura paga os dois perfis.
- Serviços hoje: 13 só advocacia, 11 só contabilidade, 1 só empresa, 9 comuns aos três, 6 contabilidade+empresa, 3 advocacia+contabilidade (+consumidor), 1 comum a todos.

## Proposta
1. Assinatura por perfil: cada espaço só usa a assinatura dele. Fim do empréstimo de créditos entre espaços da mesma pessoa.
2. Catálogo por profissão (matriz única, editável pela equipe interna em Gestão do app):
   - Advocacia: peças judiciais, procurações, OAB, processos, petições, audiências, honorários.
   - Contabilidade: folha, eSocial, enquadramento, NFS-e/NF-e de clientes, obrigações acessórias, carteira de empresas.
   - Empresa: PDV, caixa, estoque/Kardex, OS, NFC-e, folha própria, ponto, VA/PLR, financeiro.
   - Comuns (liberados a todos que precisam): agenda, financeiro, documentos/pastas de clientes, WhatsApp, assinatura eletrônica, peças administrativas previdenciárias, pareceres, análise de CNIS/PPP.
   - Compartilhadas por dois: folha e ponto (contabilidade+empresa), notas fiscais (contabilidade+empresa), benefício do trabalhador (advocacia+contabilidade).
3. Trava no servidor: cada rota de módulo confere o perfil do espaço (mesma recusa padrão); o menu e o Início só mostram o que o perfil tem.
4. Funcionário e cliente seguem gratuitos, ligados ao espaço que os cadastrou.
5. Transição: quem hoje usa dois perfis com uma assinatura ganha prazo (proposta: 30 dias) e aviso no app e e-mail para assinar o segundo perfil; durante o prazo segue funcionando.
6. Pagamento: mantém o Asaas atual (Pix/cartão/boleto) no site; no app instalado, os perfis profissionais continuam sendo assinados pelo site (o app só libera PDV e OS).
7. Testes: matriz completa por perfil, rotas recusadas fora do perfil, cobrança sem empréstimo, transição.
