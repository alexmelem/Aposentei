# Registro de pendências e decisões — roteiro 16 etapas (MongoDB)

## PD-001 — Terceira camada de imutabilidade (usuário de banco restrito)
- Requisito afetado: **RQ-108 — NÃO IMPLEMENTADO** (limitação de ambiente). Nunca marcar como aceito enquanto a camada não existir.
- Situação verificada em 03/12/2026 no ambiente de testes: MongoDB 7.0, **instância única** (sem conjunto de réplicas), sem usuários separados.
- Camadas em vigor (duas): (1) nenhuma rota de atualização/exclusão para versão (teste T-MDB-08); (2) validação de esquema `$jsonSchema` na coleção `artifact_versions` (recusa sem hash, sem versão normativa, sem artefato e com campo não previsto).
- Mitigações: verificação de cadeia (`verificar_artefato`, T-MDB-09 a 09e), rotina agendada com alerta (T-AGD-01 a 09), código HMAC-SHA256 com chave do servidor, ancoragem do código nos metadados de entrega (`/api/office/versions/{id}/entrega`).
- Regra de parada: a aceitação do risco (documento "Aceitação Formal de Risco PD-001 v1") vale **só com dado fictício** nas coleções do acervo. Antes do primeiro dado real de escritório: terceira camada OU aceitação assinada com nome, data e as três perguntas respondidas por escrito.
- Status da assinatura: **pendente** (campos [nome] em aberto no documento).

## PD-002 — Perguntas ao suporte sobre o ambiente publicado (registrar resposta com data, nome e canal)
1. Instância única ou conjunto de réplicas? Há transação multidocumento?
2. É possível criar usuário de banco com leitura e inserção, sem atualização/exclusão, por coleção? A aplicação pode usar credencial diferente da administrativa?
3. Existe auditoria de operações de banco, backup automático (frequência/retenção) e restauração em ambiente separado?
4. Região dos dados (Lei 13.709/2018), limites de índices, conexões, tempo por consulta.
5. O processo publicado fica contínuo ou hiberna? Existe tarefa agendada gerida pela plataforma? Limite de tempo por requisição e por processo em segundo plano?
6. Exportação integral e prazo de retenção na saída do contrato.

## Parâmetros da rotina agendada (configuração auditável — `INTEGRITY_CFG` em server.py)
Intervalo 24 h · lote 20 escritórios · limite 120 s por rodada · trava 30 min · envio imediato a partir de severidade alta (crítica sempre) · destino: e-mail da equipe (admin) + coleção `integrity_alerts`. Gatilho: laço interno do servidor a cada 5 min (depende da resposta da pergunta 5).
