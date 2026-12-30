# Rotas HTTP e API

## Corte local na edição 1.3.0

Todas as rotas abaixo são relativas a `/api/projects/<project_id>`. Prepare o vídeo com o mesmo cookie de sessão usado na prévia e na exportação. O identificador do arquivo deve pertencer ao inventário do projeto. A interface prioriza as associações da cena.

| Rota | Operação |
|---|---|
| `POST /scenes/<scene_id>/cuts/<file_id>/prepare` | Lê duração e presença de áudio. Retorna duration_ms, has_audio e revision. Autoriza a prévia dessa origem na sessão |
| `GET /scenes/<scene_id>/cuts/<file_id>/preview` | Transmissão do vídeo preparado. Suporta Range e resposta 206 |
| `POST /scenes/<scene_id>/cuts/<file_id>` | Envie revision, mode (keep ou remove), start_ms e end_ms inteiros relativos ao arquivo. Retorna 202 e job |
| `GET /cuts/status` | Última operação de corte. Ao concluir, job.result inclui scene_id, file_id, rel_path e duration_seconds |
| `POST /cuts/cancel` | Recebe job_id e solicita cancelamento antes da publicação da cópia. Verifique o estado final pelo status |

A sessão só prepara um vídeo por vez. Origem trocada requer nova preparação. Escritas exigem o token CSRF e um projeto ativo. A API não aceita comandos, nomes de saída ou caminhos arbitrários para o corte.

## Extensões da edição desktop 1.2.0

O contrato continua na versão 1. Verifique a origem, use a porta do serviço e envie o token de sessão nas duas escritas.

| Método e rota | Entrada e resposta |
|---|---|
| `PATCH /api/preferences` | Objeto não vazio com um ou mais campos. `motion` aceita full, balanced, economy ou reduced. `density` aceita normal ou compact. `rail` aceita open ou folded. `project` é um inteiro positivo de 64 bits com sinal. Responde 200 com as preferências e 400 se inválido |
| `POST /api/projects/<project_id>/inventory/cancel` | Enviar `job_id` textual. Retorna 202 com job. Consultar `GET /api/projects/<project_id>/inventory/status` até a conclusão. `can_cancel` indica se a solicitação ainda é aceita. `cancelled` confirma o descarte |

As respostas dinâmicas usam no-store. A configuração padrão permite 2 MiB por corpo e 512 KiB por arquivo de roteiro. A visão geral inclui contexto do último registro disponível.

As rotas estão registradas em `app/routes/` como blueprints Flask. Páginas entregam HTML; rotas `/api/*` entregam JSON (exceto `GET /api/projects/<id>/reports/export`, que baixa um arquivo).

## Convenções

- **CSRF**: todo `POST`, `PUT`, `PATCH` e `DELETE` em `/api/*` exige o cabeçalho `X-CSRF-Token` com o token de sessão. Obtenha em `GET /api/csrf` ou no `<meta name="csrf-token">` das páginas. Sem token válido: `403 { "erro": "...", "codigo": "csrf_invalido" }`.
- **Sessão**: cookie de sessão `HttpOnly`, `SameSite=Lax`, guarda o projeto ativo (`active_project_id`) e o token CSRF. A API aninhada em `/api/projects/<project_id>/...` sempre opera no projeto da URL; visitar uma página de projeto ou chamar `POST /api/active-project` define o projeto ativo da sessão.
- **Corpo JSON**: use `Content-Type: application/json`; exceção: importação de roteiro usa `multipart/form-data` com campo `file`.
- **Erros**: `{ "erro": "mensagem legível", "codigo": "codigo_curto" }` com status 400 (validação), 403 (CSRF/segurança), 404 (não encontrado), 409 (conflito), 413 (arquivo grande) ou 500 (erro interno). Páginas HTML de erro usam `erro.html`.
- **Cache**: respostas de `/api/*` têm `Cache-Control: no-store`.
- **Jobs**: inventário e hash retornam `202` com `{ "job": {...} }`; consulte o andamento em `GET .../inventory/status`.

## Páginas HTML

| Método | Rota | Página | Observação |
| --- | --- | --- | --- |
| GET | `/` | Visão geral | Dashboard do projeto ativo (ou estado vazio). Define projeto ativo se ainda não houver. |
| GET | `/projetos` | Projetos | Lista, criação, edição, arquivamento e demonstração. |
| GET | `/projetos/<project_id>` | — | Redireciona para `/projetos/<project_id>/cenas`. |
| GET | `/projetos/<project_id>/cenas` | Cenas | Cenas, filtros, estados, sequências e importação por link. |
| GET | `/projetos/<project_id>/roteiros` | Roteiros e legendas | Importação SRT/TXT/MD e blocos de referência. |
| GET | `/projetos/<project_id>/arquivos` | Arquivos | Pasta autorizada, inventário, filtros, hashes e inspeção. |
| GET | `/projetos/<project_id>/versoes` | Versões | Versões registradas e seus arquivos/hashes. |
| GET | `/projetos/<project_id>/checkpoints` | Checkpoints | Registro, manifesto, verificação e detalhes. |
| GET | `/projetos/<project_id>/renderizacoes` | Renderizações | Registro manual, estados e inspeção FFprobe. |
| GET | `/projetos/<project_id>/validacao` | Validação | Execução, verificações, ocorrências e histórico. |
| GET | `/projetos/<project_id>/relatorios` | Relatórios e IA | Prévia, cópia e download de Markdown/JSON/contexto. |

Páginas de projeto arquivado abrem em modo de consulta/leitura (botões de escrita desabilitados). O projeto ativo nunca é definido como arquivado.

## API comum

| Método | Rota | Descrição | Sucesso |
| --- | --- | --- | --- |
| GET | `/api/health` | Estado da aplicação, identidade (`identificador: "jh-studio"`), `api: 1`, versão (`1.0.0`), schema (`1`) e disponibilidade do FFprobe. | 200 |
| GET | `/api/csrf` | Devolve `{ "csrf_token": "..." }` e garante o cookie de sessão. | 200 |
| POST | `/api/active-project` | Define o projeto ativo da sessão. Corpo `{ "project_id": 1 }`. Rejeita arquivado. | 200 |
| GET | `/api/dashboard` | Indicadores, gráficos, alertas e atividades do projeto ativo. | 200 |
| GET | `/api/demo` | `{ loaded, project_id, project_name, demo_key, files_available }`. | 200 |
| POST | `/api/demo/load` | Carrega o projeto demonstrativo e o define como ativo. | 201 |
| DELETE | `/api/demo` | Remove somente os registros do projeto demonstrativo; preserva `demo/`. | 200 |

Exemplo de `/api/health` na versão 1.0.0 (o launcher usa `identificador`, `aplicacao`, `api` e `status` para confirmar que uma porta ocupada pertence ao JH Studio antes de reutilizar a instância):

```json
{
  "status": "ok",
  "aplicacao": "JH Studio",
  "identificador": "jh-studio",
  "api": 1,
  "versao": "1.0.0",
  "schema": 1,
  "ffprobe_disponivel": false
}
```

O valor de `ffprobe_disponivel` depende do ambiente (o exemplo mostra `false`, como no pacote sem FFprobe). Respostas antigas (sem `identificador`/`api`) não são aceitas como instância compatível pelo launcher.

## Projetos

| Método | Rota | Corpo / descrição | Sucesso |
| --- | --- | --- | --- |
| GET | `/api/projects?include_archived=0\|1` | Lista projetos com contagens e progresso. | 200 |
| POST | `/api/projects` | `{ name, folder_path?, description?, objectives?, status?, fps?, planned_duration_seconds? }`. | 201 |
| GET | `/api/projects/<project_id>` | Detalhe do projeto com progresso, contagens e pasta. | 200 |
| PUT, PATCH | `/api/projects/<project_id>` | Atualiza total ou parcialmente os mesmos campos. `folder_path` é validado. | 200 |
| POST | `/api/projects/<project_id>/archive` | Arquiva logicamente (não apaga arquivos nem filhos). | 200 |
| POST | `/api/projects/<project_id>/restore` | Restaura projeto arquivado. | 200 |

Validações relevantes: nome obrigatório (até 120), `fps` inteiro de 1 a 240 ou nulo, duração planejada ≥ 0, pasta absoluta existente que não seja raiz de unidade, pasta pessoal inteira ou pasta protegida do sistema.

## Cenas e sequências

| Método | Rota | Corpo / query | Sucesso |
| --- | --- | --- | --- |
| GET | `/api/projects/<project_id>/scenes` | Query opcional: `q`, `status`, `chapter`, `sort` (`start`, `code`, `title`, `chapter`, `end`, `status`, `updated`), `order` (`asc`, `desc`). | 200 |
| POST | `/api/projects/<project_id>/scenes` | `{ code, title, status?, chapter?, technique?, start_seconds, end_seconds, description?, narrative_excerpt?, notes?, file_ids? }`. | 201 |
| GET | `/api/projects/<project_id>/scenes/<scene_id>` | Detalhe com `file_ids` e arquivos associados. | 200 |
| PUT, PATCH | `/api/projects/<project_id>/scenes/<scene_id>` | Atualização total/parcial (inclui `file_ids`). | 200 |
| PATCH | `/api/projects/<project_id>/scenes/<scene_id>/status` | `{ "status": "planejada\|em_producao\|em_revisao\|concluida\|bloqueada" }`. | 200 |
| DELETE | `/api/projects/<project_id>/scenes/<scene_id>` | Remove a cena e associações; não apaga arquivos do inventário. | 200 |
| GET | `/api/projects/<project_id>/sequences` | Lista sequências com contagem de cenas. | 200 |
| PUT | `/api/projects/<project_id>/sequences` | `{ "sequences": [ { "name", "continuous": bool, "allow_overlaps": bool } ] }`. Salvar `allow_overlaps=true` exige `continuous=true`. | 200 |

Regras: `code` único no projeto (até 20, `[A-Z0-9][A-Z0-9_-]{0,19}` após normalização para maiúsculas), `end_seconds > start_seconds ≥ 0`, `file_ids` precisam pertencer ao projeto, sequência nova nasce sem cobertura contínua.

## Roteiros e legendas

| Método | Rota | Corpo | Sucesso |
| --- | --- | --- | --- |
| GET | `/api/projects/<project_id>/scripts` | Lista materiais importados (metadados e contagem de blocos). | 200 |
| POST | `/api/projects/<project_id>/scripts/import` | `multipart/form-data` com `file` (`.srt`, `.txt`, `.md`, `.markdown`, até 512 KB). | 201 |
| GET | `/api/projects/<project_id>/scripts/<import_id>` | Detalhe com `content` e `blocks` (índice, tempos, título, texto). | 200 |
| DELETE | `/api/projects/<project_id>/scripts/<import_id>` | Remove o material importado; cenas existentes não mudam. | 200 |

A importação **não cria cenas**. SRT extrai blocos com tempos `HH:MM:SS,mmm --> HH:MM:SS,mmm` (até 2.000 blocos); TXT/MD separam parágrafos por linha em branco (até 500 blocos). O front-end guarda o trecho escolhido em `sessionStorage` e abre o diálogo de nova cena preenchido para revisão manual.

## Arquivos, inventário e hashes

| Método | Rota | Corpo / query | Sucesso |
| --- | --- | --- | --- |
| GET | `/api/projects/<project_id>/files` | Query opcional: `q`, `category`, `availability` (`available` ou `missing`). Resposta inclui `files`, `total` e `ffprobe_disponivel`. | 200 |
| POST | `/api/projects/<project_id>/inventory/scan` | `{ "folder_path"?: string, "calculate_hashes"?: bool }` (padrão `false`). Inicia job em background. | 202 |
| POST | `/api/projects/<project_id>/inventory/hash` | `{ "file_ids"?: [int], "only_missing"?: bool }`. Sem `file_ids`, processa todos (ou pendentes se `only_missing`). Inicia job. | 202 |
| GET | `/api/projects/<project_id>/inventory/status` | Devolve `{ "job": ... }` do job mais recente de inventário/hash do projeto, ou `null`. | 200 |
| POST | `/api/projects/<project_id>/files/<file_id>/probe` | Reinspeciona um arquivo com FFprobe e atualiza metadados/disponibilidade. | 200 |

Objeto de job: `{ id, project_id, kind ("inventory_scan"|"inventory_hash"), scope ("inventory"), state ("queued"|"running"|"done"|"error"), processed, total, percent, message, result, error, created_at, started_at, finished_at }`. Um segundo job no mesmo projeto/escopo enquanto houver um ativo retorna `409`.

## Versões

| Método | Rota | Corpo | Sucesso |
| --- | --- | --- | --- |
| GET | `/api/projects/<project_id>/versions` | Lista versões com arquivos/hashes. | 200 |
| POST | `/api/projects/<project_id>/versions` | `{ name, version_date, description?, changes?, status?, notes?, file_ids? }`. | 201 |
| GET | `/api/projects/<project_id>/versions/<version_id>` | Detalhe. | 200 |
| PUT, PATCH | `/api/projects/<project_id>/versions/<version_id>` | Atualiza apenas metadados descritivos/estado (`description`, `changes`, `status`, `notes`). Tentar mudar `name` retorna 409; `version_date` e `file_ids` não são sobrescritos. | 200 |

Os arquivos da versão são um snapshot: guardam `rel_path`, `sha256` existente no momento e tamanho. Arquivo sem hash entra com aviso e hash vazio.

## Checkpoints

| Método | Rota | Corpo | Sucesso |
| --- | --- | --- | --- |
| GET | `/api/projects/<project_id>/checkpoints` | Lista checkpoints com progresso, contagem de arquivos e última verificação. | 200 |
| POST | `/api/projects/<project_id>/checkpoints` | `{ name, version_id, notes?, file_ids? }`. Sem `file_ids`, usa os arquivos da versão; com lista, usa a seleção explícita. | 201 |
| GET | `/api/projects/<project_id>/checkpoints/<checkpoint_id>` | Detalhe com snapshot das cenas, pendências, manifesto e última verificação. | 200 |
| POST | `/api/projects/<project_id>/checkpoints/<checkpoint_id>/verify` | Compara o disco atual com o manifesto e grava o resultado. Não restaura nem altera arquivos. | 200 |

Níveis de verificação: `integro`, `parcial` (arquivos sem hash), `falha` (ausente, alterado, caminho inválido ou sem pasta), `sem_arquivos`. A resposta inclui `{ "checkpoint": ..., "verification": { overall, overall_label, verified_at, files, counts, scope_note } }`.

## Renderizações

| Método | Rota | Corpo | Sucesso |
| --- | --- | --- | --- |
| GET | `/api/projects/<project_id>/renders` | Lista renderizações com cena, estado e inspeção. | 200 |
| POST | `/api/projects/<project_id>/renders` | `{ scene_id?, output_rel_path?, tool?, status?, started_at?, finished_at?, reported_duration_seconds?, notes? }`. | 201 |
| GET | `/api/projects/<project_id>/renders/<render_id>` | Detalhe. | 200 |
| PUT, PATCH | `/api/projects/<project_id>/renders/<render_id>` | Atualiza o registro; reaplica a inspeção. | 200 |
| PATCH | `/api/projects/<project_id>/renders/<render_id>/status` | `{ "status": "planejada\|em_andamento\|concluida\|falhou\|cancelada" }`. | 200 |
| POST | `/api/projects/<project_id>/renders/<render_id>/inspect` | Reinspeciona o arquivo de saída com FFprobe. | 200 |
| DELETE | `/api/projects/<project_id>/renders/<render_id>` | Remove o registro; não apaga o arquivo. | 200 |

`output_rel_path` é validado como caminho relativo dentro da pasta do projeto. Estados são informados manualmente; o sistema não comprova que Blender/FFmpeg estão renderizando.

## Validação

| Método | Rota | Descrição | Sucesso |
| --- | --- | --- | --- |
| POST | `/api/projects/<project_id>/validations/run` | Executa o motor determinístico de forma síncrona e grava uma nova validação. | 201 |
| GET | `/api/projects/<project_id>/validations` | Histórico resumido (mais recentes primeiro). | 200 |
| GET | `/api/projects/<project_id>/validations/latest` | Última validação completa ou `{ "validation": null }`. | 200 |
| GET | `/api/projects/<project_id>/validations/<validation_id>` | Detalhe de uma execução do histórico. | 200 |

Cada validação contém `status`, `summary` (erros, avisos, totais, verificações executadas), `checks` (9 verificações com estado e observação) e `issues` (ocorrências com regra, gravidade, descrição, evidência, entidade e ação sugerida).

Regras: `project_folder_unavailable`, `missing_file`, `file_hash_mismatch`, `duplicate_files`, `invalid_scene_interval`, `scene_overlap`, `sequence_gap`, `scene_beyond_planned`, `completed_scene_without_files`, `checkpoint_missing_file`, `media_fps_mismatch`.

## Relatórios e contexto para IA

| Método | Rota | Query | Resposta |
| --- | --- | --- | --- |
| GET | `/api/projects/<project_id>/reports/preview` | `format=md\|markdown\|json\|context` (padrão `md`), `include_paths=0\|1` (padrão `0`). | JSON `{ format, content, filename, include_paths }`. |
| GET | `/api/projects/<project_id>/reports/export` | Os mesmos parâmetros. | Download do arquivo com `Content-Disposition: attachment`. |

Formatos: Markdown (`relatorio_<slug>.md`, mimetype `text/markdown`), JSON (`relatorio_<slug>.json`, `application/json`) e contexto (`contexto_ia_<slug>.txt`, `text/plain`). O recurso “GERAR CONTEXTO PARA IA” usa `format=context`. Nenhum conteúdo é enviado a serviços externos; `include_paths=0` omite o caminho absoluto da pasta do projeto também das evidências exportadas.

## Exemplo de uso da API com `curl`

```bash
# 1. Sessão e token CSRF
curl -c cookies.txt http://127.0.0.1:5000/api/csrf

# 2. Criar um projeto (use o token retornado no passo 1)
curl -b cookies.txt -H "Content-Type: application/json" \
  -H "X-CSRF-Token: <TOKEN>" \
  -d '{"name":"Projeto Exemplo","status":"planejamento","fps":24,"planned_duration_seconds":120}' \
  http://127.0.0.1:5000/api/projects

# 3. Consultar saúde
curl http://127.0.0.1:5000/api/health
```

No Git Bash para Windows, `curl` está disponível; no PowerShell use `curl.exe` ou `Invoke-RestMethod`. A interface web já faz esse fluxo automaticamente.
