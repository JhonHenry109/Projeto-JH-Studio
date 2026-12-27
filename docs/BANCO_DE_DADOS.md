# Banco de dados e diagrama de entidades

O JH Studio usa SQLite com persistência real em `instance/jh_studio.sqlite3` (ou no caminho definido por `JH_STUDIO_DATABASE`). O esquema é criado e versionado por `app/database.py`; a versão atual é **1**, registrada na tabela `schema_migrations`.

Configuração da conexão (`app/database.py`):

- `PRAGMA foreign_keys = ON` — integridade referencial ativa;
- `PRAGMA busy_timeout = 8000` e `timeout=15` — espera por bloqueios de escrita;
- `PRAGMA journal_mode = WAL` — leituras concorrentes durante escritas (exceto em `:memory:`);
- `row_factory = sqlite3.Row`;
- uma conexão por contexto de aplicação/requisição (`g.db`), fechada no teardown;
- consultas sempre parametrizadas nos repositories.

O banco guarda **referências e metadados**. Vídeos, áudios e imagens não são armazenados no SQLite.

## Diagrama de entidades

```mermaid
erDiagram
    SCHEMA_MIGRATIONS {
        INTEGER version PK
        TEXT applied_at
    }

    PROJECTS {
        INTEGER id PK
        TEXT name
        TEXT folder_path
        TEXT description
        TEXT objectives
        TEXT status
        INTEGER fps
        REAL planned_duration_seconds
        TEXT demo_key UK
        TEXT archived_at
        TEXT created_at
        TEXT updated_at
    }

    SEQUENCES {
        INTEGER id PK
        INTEGER project_id FK
        TEXT name
        INTEGER continuous
        INTEGER allow_overlaps
        TEXT created_at
    }

    SCENES {
        INTEGER id PK
        INTEGER project_id FK
        TEXT code
        TEXT title
        TEXT description
        TEXT chapter
        REAL start_seconds
        REAL end_seconds
        TEXT technique
        TEXT narrative_excerpt
        TEXT status
        TEXT notes
        TEXT created_at
        TEXT updated_at
    }

    FILES {
        INTEGER id PK
        INTEGER project_id FK
        TEXT rel_path
        TEXT name
        TEXT extension
        TEXT category
        INTEGER size_bytes
        TEXT modified_at
        INTEGER available
        TEXT sha256
        INTEGER hash_size_bytes
        REAL hash_mtime
        TEXT hash_recorded_at
        REAL duration_seconds
        INTEGER width
        INTEGER height
        REAL fps
        TEXT video_codec
        TEXT audio_codec
        INTEGER has_audio
        TEXT media_checked_at
        TEXT first_seen_at
        TEXT updated_at
    }

    SCENE_FILES {
        INTEGER scene_id PK,FK
        INTEGER file_id PK,FK
        TEXT created_at
    }

    SCRIPT_IMPORTS {
        INTEGER id PK
        INTEGER project_id FK
        TEXT filename
        TEXT kind
        INTEGER size_bytes
        TEXT content
        TEXT blocks_json
        TEXT created_at
    }

    VERSIONS {
        INTEGER id PK
        INTEGER project_id FK
        TEXT name
        TEXT version_date
        TEXT description
        TEXT changes
        TEXT status
        TEXT notes
        TEXT created_at
        TEXT updated_at
    }

    VERSION_FILES {
        INTEGER version_id PK,FK
        INTEGER file_id FK
        TEXT rel_path PK
        TEXT sha256
        INTEGER size_bytes
    }

    CHECKPOINTS {
        INTEGER id PK
        INTEGER project_id FK
        INTEGER version_id FK
        TEXT name
        TEXT notes
        TEXT scene_snapshot_json
        TEXT progress_json
        TEXT pending_json
        TEXT last_verification_json
        TEXT last_verified_at
        TEXT created_at
    }

    CHECKPOINT_FILES {
        INTEGER id PK
        INTEGER checkpoint_id FK
        INTEGER file_id FK
        TEXT rel_path
        TEXT sha256
        INTEGER size_bytes
        TEXT created_at
    }

    RENDERS {
        INTEGER id PK
        INTEGER project_id FK
        INTEGER scene_id FK
        TEXT output_rel_path
        TEXT tool
        TEXT started_at
        TEXT finished_at
        TEXT status
        REAL reported_duration_seconds
        TEXT notes
        TEXT inspection_status
        TEXT inspection_json
        TEXT inspected_at
        TEXT created_at
        TEXT updated_at
    }

    VALIDATIONS {
        INTEGER id PK
        INTEGER project_id FK
        TEXT ran_at
        TEXT status
        TEXT summary_json
        TEXT checks_json
    }

    VALIDATION_ISSUES {
        INTEGER id PK
        INTEGER validation_id FK
        TEXT rule_code
        TEXT category
        TEXT severity
        TEXT title
        TEXT description
        TEXT evidence
        TEXT entity_type
        INTEGER entity_id
        TEXT entity_label
        TEXT suggested_action
    }

    ACTIVITIES {
        INTEGER id PK
        INTEGER project_id FK
        TEXT kind
        TEXT message
        TEXT metadata_json
        TEXT created_at
    }

    PROJECTS ||--o{ SEQUENCES : "possui"
    PROJECTS ||--o{ SCENES : "possui"
    PROJECTS ||--o{ FILES : "inventaria"
    PROJECTS ||--o{ SCRIPT_IMPORTS : "importa"
    PROJECTS ||--o{ VERSIONS : "registra"
    PROJECTS ||--o{ CHECKPOINTS : "registra"
    PROJECTS ||--o{ RENDERS : "registra"
    PROJECTS ||--o{ VALIDATIONS : "executa"
    PROJECTS |o--o{ ACTIVITIES : "registra"

    SCENES ||--o{ SCENE_FILES : "associa"
    FILES ||--o{ SCENE_FILES : "associado"
    SCENES |o--o{ RENDERS : "referencia"

    VERSIONS ||--o{ VERSION_FILES : "contem"
    FILES |o--o{ VERSION_FILES : "snapshot"

    VERSIONS ||--o{ CHECKPOINTS : "origem"
    CHECKPOINTS ||--o{ CHECKPOINT_FILES : "manifesto"
    FILES |o--o{ CHECKPOINT_FILES : "referencia"

    VALIDATIONS ||--o{ VALIDATION_ISSUES : "gera"
```

## Tabelas

### `projects`

Projeto audiovisual. `status` aceita `planejamento`, `pre_producao`, `producao`, `pos_producao`, `concluido`, `pausado`. `fps` é inteiro entre 1 e 240 ou nulo. `planned_duration_seconds` é real não negativo ou nulo. `archived_at` implementa arquivamento lógico: o registro e os arquivos permanecem. `demo_key` é único e identifica o projeto demonstrativo (`documental-a-ultima-sessao`).

### `sequences`

Capítulos/sequências do projeto. `name` é único por projeto (`UNIQUE(project_id, name)`). `continuous` liga a avaliação de cobertura contínua; `allow_overlaps` só tem efeito quando `continuous` está ligado e permite sobreposições intencionais. Cenas com capítulo novo criam automaticamente uma sequência com `continuous = 0` e `allow_overlaps = 0`; a configuração é alterável na página Cenas.

### `scenes`

Cena do projeto. `code` é único por projeto, normalizado em maiúsculas, com letras, números, hífen ou sublinhado (até 20 caracteres). Intervalo em segundos (`start_seconds`, `end_seconds`); `duration_seconds` não é armazenado, é calculado como fim menos início. `status` aceita `planejada`, `em_producao`, `em_revisao`, `concluida`, `bloqueada`. `chapter` é texto e relaciona a cena à sequência de mesmo nome.

### `files`

Registro de inventário de um arquivo relativo à pasta autorizada. `rel_path` é único por projeto e usa barras POSIX. Categorias permitidas: `video`, `audio`, `image`, `document`, `subtitle`, `script`, `blender`, `code`, `other`. `available = 0` indica ausente no último inventário; o histórico não é apagado. Metadados de mídia são preenchidos pelo FFprobe quando disponível. Hashes SHA-256 são opcionais e registrados sob demanda (`sha256`, `hash_size_bytes`, `hash_mtime`, `hash_recorded_at`).

### `scene_files`

Tabela de associação N:N entre cenas e arquivos do inventário, com chave primária composta (`scene_id`, `file_id`). Apagar cena ou arquivo remove a associação.

### `script_imports`

Materiais de referência importados (`.srt`, `.txt`, `.md`). Guarda nome, tipo, tamanho, conteúdo original (texto) e blocos extraídos em JSON (`blocks_json`) com índices, tempos e trechos. Não cria cenas.

### `versions`

Versão/marco do projeto. `name` é único por projeto. `status` aceita `rascunho`, `em_revisao`, `aprovada`, `publicada`. `version_date` é a data informada para a versão; `created_at`/`updated_at` registram o momento no banco. Nome e data não podem ser sobrescritos após o registro.

### `version_files`

Snapshot dos arquivos e hashes de uma versão. A chave primária é (`version_id`, `rel_path`). `file_id` pode ficar nulo se o registro de inventário for removido; `rel_path` e `sha256` preservam a referência histórica. `ON DELETE CASCADE` em `version_id`.

### `checkpoints`

Checkpoint vinculado a uma versão (`version_id` com `ON DELETE RESTRICT`). `name` é único por projeto. Guarda snapshot JSON das cenas, progresso, pendências, última verificação e data da verificação. Não copia arquivos.

### `checkpoint_files`

Manifesto do checkpoint: caminho relativo, hash registrado, tamanho e referência opcional ao arquivo de inventário. `UNIQUE(checkpoint_id, rel_path)`. `file_id` usa `ON DELETE SET NULL`; `checkpoint_id` usa `CASCADE`.

### `renders`

Registro manual de renderização. `scene_id` é opcional (`ON DELETE SET NULL`). `status` aceita `planejada`, `em_andamento`, `concluida`, `falhou`, `cancelada`. `inspection_status` aceita `nao_verificado`, `aprovado`, `divergente`, `ausente`; `inspection_json` guarda a mensagem e os metadados medidos. O estado é sempre informado pelo usuário; o JH Studio não inicia renders.

### `validations` e `validation_issues`

Cada execução do motor de validação gera um registro em `validations` com data, resultado (`aprovado`, `aviso`, `erro`, `nao_verificado`), resumo e verificações em JSON. As ocorrências ficam normalizadas em `validation_issues` (regra, categoria, gravidade, título, descrição, evidência, entidade, ação sugerida) e são removidas em cascata com a validação.

### `activities`

Registro de atividades recentes do projeto (ou global, com `project_id` nulo). `metadata_json` é opcional. Usado no dashboard e removido em cascata quando o projeto é excluído.

### `schema_migrations`

Controle de versões aplicadas do esquema (`version`, `applied_at`). `init_db` aplica apenas migrações ainda não registradas, dentro de transação.

## Restrições e integridade

- Chaves estrangeiras ativas em todas as conexões; `ON DELETE CASCADE` para dados dependentes do projeto (cenas, arquivos, versões, checkpoints, renderizações, validações, scripts, sequências, atividades e suas tabelas filhas).
- `renders.scene_id`, `version_files.file_id`, `checkpoint_files.file_id` e `activities.project_id` usam `SET NULL`/opcional para preservar histórico.
- `checkpoints.version_id` usa `RESTRICT`: uma versão referenciada por checkpoint não pode ser removida enquanto existir.
- Restrições `CHECK` validam enums, limites de nome, FPS, durações, tamanhos e flags booleanas.
- Unicidades impedem código de cena duplicado, caminho duplicado no inventário, nome duplicado de sequência/versão/checkpoint e associação repetida cena-arquivo.
- Exclusão de projeto (remoção da demonstração) apaga os registros em cascata, mas nunca arquivos do disco.

## Índices

| Índice | Tabela | Colunas |
| --- | --- | --- |
| `idx_scenes_project_status` | `scenes` | `project_id, status` |
| `idx_scenes_project_chapter` | `scenes` | `project_id, chapter` |
| `idx_files_project_category` | `files` | `project_id, category` |
| `idx_files_project_sha` | `files` | `project_id, sha256` |
| `idx_scene_files_file` | `scene_files` | `file_id` |
| `idx_scripts_project` | `script_imports` | `project_id, created_at` |
| `idx_checkpoints_project` | `checkpoints` | `project_id, created_at` |
| `idx_renders_project` | `renders` | `project_id, status` |
| `idx_validations_project` | `validations` | `project_id, ran_at` |
| `idx_issues_validation` | `validation_issues` | `validation_id, severity` |
| `idx_activities_created` | `activities` | `created_at DESC` |
| `idx_activities_project` | `activities` | `project_id, created_at DESC` |

## Versionamento e evolução

Para adicionar uma migração no futuro:

1. acrescente o novo SQL em `app/database.py` como uma nova entrada em `MIGRATIONS`, por exemplo `(2, MIGRATION_002)`;
2. não edite o SQL já aplicado da versão 1; a migração nova deve ser incremental;
3. registre a versão em `schema_migrations` (feito automaticamente por `init_db`);
4. rode `scripts/init_db.py` ou reinicie a aplicação — `create_app` chama `init_db` de forma idempotente;
5. crie testes que abram um banco novo e, quando aplicável, um banco na versão anterior.

`GET /api/health` informa a versão atual do esquema em `schema`.
