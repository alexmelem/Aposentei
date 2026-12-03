# Auditoria de layout — Prompt de Adaptação de Layout v1 (03/12/2026)

Escala: COMPATÍVEL, ADAPTÁVEL, INCOMPATÍVEL, AUSENTE (contra o mapa da seção 3).

## Consumidor (app) — mapa: Início, Meu caso, Documentos, Conta
| Aba antes | Objetivo | Classificação | Ação feita |
|---|---|---|---|
| Início | o que fazer agora | COMPATÍVEL (conferir densidade: 3 cartões, zero número) | retida |
| PPP e CNIS | análise de PPP/CNIS | EXCEDENTE (fora do mapa; e os pontos não devem aparecer ao cliente) | desligada da barra (rota mantida até o substituto aprovar) |
| Perfil | conta | ADAPTÁVEL | renomeada para "Conta" |
| — | acompanhar andamento | AUSENTE → construída | "Meu caso" (tela do pedido) |
| — | enviados e lidos | AUSENTE → construída | "Documentos" (tela de documentos) |
Aba ativa: peso (negrito), cor e rótulo de acessibilidade.

## Escritório — mapa: Carteira, Casos, Serviços, Equipe, Conta
Hoje: uma tela "Meu escritório" (membros, cobrança, marca, ferramentas, casos) + Ferramentas. Classificação: INCOMPATÍVEL (vários objetivos numa tela).
Feito nesta etapa: grupos da prateleira (15 itens em 4 grupos) na API `/catalogo?perfil=escritorio` (campo `grupos`).
Pendente: dividir em 5 abas (Carteira 12 linhas, Casos, Serviços, Equipe, Conta).

## Contábil — mapa: Painel, Clientes, Serviços, Entregas, Conta
Feito: catálogo v2 com 11 de 17 visíveis em 4 grupos; os 6 bloqueados não aparecem e o consumo recusa no servidor (403).
Pendente: as 5 abas.

## Empresa — mapa: Painel, Funções, Auto de infração, Conta
Hoje: Guia de orientação + ferramentas. Pendente: as 4 abas (auto de infração depende da calibração da aba 07, A_PREECHER).

## Administração — mapa: Escritórios, Catálogo, Base normativa, Carga, Operação
Hoje: painel da equipe com Normas (base normativa + feriados), Integridade (operação), Configurações e telas antigas.
Feito: API `/admin/bases/verificacao` (Carga: esperado × encontrado e lista do que falta).
Pendente: barra de 5 abas e desligar as excedentes.

## Renomeação (glossário anexo B)
Feito: "Não verificável" → "Não encontrado no documento"; "Documento impedido" → "Documento interrompido"; "mapa técnico" → "mapa" na saída do catálogo contábil.
