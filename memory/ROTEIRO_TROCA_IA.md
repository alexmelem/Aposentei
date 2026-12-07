# Roteiro para trocar a IA sem perder qualidade (dez/2026)

## Onde a IA está configurada
- `backend/server.py`: `PLATFORM_MODEL` (modelo padrão de todas as análises, leituras, roteiros e peças) e `GEMINI_OWN_MODEL` (só com a chave própria da equipe).
- Prompts centrais (não alterar na troca de modelo): `SYSTEM_PROMPT`, `PETITION_SYSTEM`, `LEGAL_PETITION_SYSTEM`, `LAUDO_AI_SYSTEM`, `SUPPORT_PROMPT`, `CONFERENCE_PROMPT`, `LEITURA_SYSTEM`, `QUIZ_PROMPT` e os de `pecas.py` (`SYSTEM`, `SYSTEM_GUIADO`, `SYSTEM_QUEST`).
- Toda chamada passa por `_llm_send` (texto) ou pelos pontos de leitura/visão que usam `PLATFORM_MODEL`.

## O que NÃO depende da IA (fica igual em qualquer troca)
- Cálculos: tempo de contribuição, simulações, folha (INSS, IRRF, FGTS, férias, 13º, rescisão), DCTFWeb, informe de rendimentos, cobrança.
- Regras, bases curadas (`backend/data/*`), catálogo, prazos e travas por perfil.
- A IA só lê documentos, redige textos e sugere; o resultado final é recalculado e validado no servidor.

## Passo a passo da troca
1. Trocar só `PLATFORM_MODEL` (um lugar). Não mudar prompts no mesmo passo.
2. Rodar os testes automáticos: `cd backend && python -m pytest -q tests/` (as falhas antigas de `test_etapa7_cobranca.py` são do modelo de créditos e não contam).
3. Conjunto de referência (comparar antes × depois com os MESMOS arquivos):
   - 3 CNIS reais anonimizados (simples, com vínculos pendentes, com período especial) → leitura e relatório.
   - 2 PPP (formal ok e com agente nocivo) → leitura e conferência.
   - Triagem do consumidor e do advogado com 3 casos-tipo → perguntas e roteiro.
   - 2 peças (recurso e petição inicial) → estrutura, fatos e fundamentos citados.
4. Critérios de aprovação: mesmos vínculos e períodos lidos; nenhuma data, valor ou fundamento inventado; JSON das leituras válido em 100% dos casos; roteiro com os mesmos passos; linguagem simples mantida; sem códigos internos de tese.
5. Conferir custo e tempo em Admin > Custo de IA por serviço (o mesmo volume não pode passar do limite dos planos).
6. Se algum critério falhar: voltar `PLATFORM_MODEL` ao anterior (a troca é de uma linha) e ajustar o prompt em passo separado, repetindo o roteiro.
7. Registrar no `PRD.md`: data, modelo antigo → novo, resultado do conjunto de referência.
