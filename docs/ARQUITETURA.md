# Arquitetura do JH Studio

## Edição de cenas 1.3.0

O painel de corte usa vídeo HTML e duas marcas sobre o arquivo do inventário. O navegador simula a seleção na prévia. O serviço `cut_service.py` relê o vídeo pelo FFprobe na preparação e verifica a revisão da origem antes de iniciar e concluir. O FFmpeg recebe descritores de entrada e saída já abertos, sem shell. O codificador trabalha em segundo plano e permite cancelamento. O inventário não roda ao mesmo tempo que um corte no mesmo projeto.

O Studio verifica a duração da cópia temporária, registra arquivos, vínculos e atividade em uma transação e publica o MP4 sem substituir um destino. Erros normais revertem o registro e acionam a limpeza. A gravação no disco e a transação SQLite não formam uma operação atômica conjunta em caso de queda de energia. O esquema SQLite e a API continuam na versão 1.

A [arquitetura da edição 1.2.0](EXP-002/ARQUITETURA.md) atualiza o desenho abaixo. O desktop usa WebView2. Preferências ficam em um JSON adjacente ao banco. O inventário aceita cancelamento cooperativo. A inspeção opcional usa somente o descritor do arquivo aberto. As seções anteriores sobre navegador externo ou janela de controle têm valor histórico.

## 1. Visão geral

O JH Studio é uma aplicação web local monolítica, organizada em camadas, com servidor Flask e interface HTML/CSS/JavaScript servida pela mesma aplicação. O navegador conversa com o back-end por rotas de página (HTML renderizado por Jinja2) e por uma API JSON em `/api/*`. A persistência é feita em SQLite com `sqlite3` puro, sem ORM.

```text
Navegador (HTML/CSS/JS sem frameworks)
        │  fetch /api/* (JSON ou multipart, X-CSRF-Token nas escritas)
        ▼
app/routes/         Blueprints das páginas e da API
        │  valida entrada, chama serviços, devolve JSON/HTML
        ▼
app/services/       Regras de negócio, inventário, validação, relatórios, jobs
        │
        ├── app/models/        Validação de payloads e rótulos
        ├── app/security.py    CSRF, CSP, caminhos autorizados
        └── app/repositories/  SQL parametrizado por entidade
                    │
                    ▼
             SQLite (instance/jh_studio.sqlite3)
             + arquivos na pasta autorizada do projeto (somente leitura)
```

O sistema é **local e monousuário**. Não há login, multiusuário, fila externa, servidor de tarefas separado ou integração com serviços de terceiros.

## 2. Responsabilidades por pasta

| Caminho | Responsabilidade |
| --- | --- |
| `run.py` | Inicia o servidor em `127.0.0.1`, `debug=False`, sem recarregador, com threads. |
| `app/__init__.py` | Fábrica `create_app`, configuração, segredo de sessão local, inicialização do banco e registro de blueprints/handlers de erro. |
| `app/database.py` | Conexão SQLite (`foreign_keys=ON`, `busy_timeout`, WAL), esquema versionado (`schema_migrations`, versão 1) e `init_db` idempotente. |
| `app/security.py` | Token CSRF de sessão, verificação em métodos de escrita, cabeçalhos de segurança, CSP e funções de caminho seguro (`safe_rel_path`, `resolve_under_root`, `validate_project_folder`). |
| `app/errors.py` | Hierarquia de erros (`AppError`, `ValidationError`, `NotFoundError`, `ConflictError`, `SecurityError`) com status HTTP. |
| `app/models/__init__.py` | Rótulos em português, listas de valores permitidos e validadores de payload para cada entidade. |
| `app/repositories/` | Acesso ao SQLite com consultas parametrizadas, uma unidade por entidade (projetos, cenas, sequências, arquivos, scripts, versões, checkpoints, renderizações, validações, atividades). |
| `app/services/` | Regras de negócio e orquestração transacional. |
| `app/routes/` | Blueprints HTTP. `pages.py` entrega HTML; os demais entregam JSON. `helpers.py` centraliza leitura de JSON/query. |
| `app/templates/` | Layout base com sidebar/topbar (`base.html`) e uma página por módulo; `erro.html` para erros em HTML. |
| `app/static/js/` | `app.js` (helpers de API, DOM, diálogos, toasts, CSRF) e um script por página. Sem frameworks, sem bundler. |
| `app/static/css/style.css` | Identidade visual, componentes, responsividade e barras de progresso nativas. |
| `app/static/favicon.svg` | Ícone local. |
| `scripts/` | `init_db.py`, `seed_demo.py`, `gerar_assets_demo.py` e `capturar_telas.py`. |
| `tests/` | Testes Pytest com fixtures isoladas, banco temporário e servidor local para UI. |

## 3. Fluxo de uma requisição

Exemplo: `POST /api/projects/3/scenes` para cadastrar uma cena.

1. O navegador envia JSON com os cabeçalhos `Content-Type: application/json` e `X-CSRF-Token`. O token vem de `GET /api/csrf` ou do meta tag `csrf-token` da página.
2. `before_request` em `app/security.py` compara o token enviado com o da sessão usando `hmac.compare_digest`. Sem token válido, responde 403 com JSON `{ "erro": ..., "codigo": "csrf_invalido" }`.
3. `after_request` adiciona cabeçalhos CSP e demais cabeçalhos de segurança; respostas de `/api/*` recebem `Cache-Control: no-store`.
4. O blueprint `api_scenes` valida o corpo JSON e chama `scene_service.create_scene`.
5. O serviço verifica se o projeto existe e não está arquivado, valida o payload em `models`, cria a sequência do capítulo se necessário, grava a cena e as associações, registra atividade e faz `commit`.
6. Em sucesso, a rota devolve JSON com status 201. Em erro de validação, `AppError` é convertido em JSON com status 4xx. Erros internos retornam 500 sem expor stack trace ao navegador.
7. No navegador, `scenes.js` fecha o diálogo, mostra um toast, recarrega sequências e a lista de cenas.

Consultas usam `db.execute(..., (parametros,))`; não há concatenação de SQL com dados do usuário.

## 4. Camada de serviços

| Serviço | Papel |
| --- | --- |
| `project_service.py` | CRUD de projetos, arquivamento lógico/restauração, pasta autorizada, detalhe com progresso e contagens. |
| `scene_service.py` | CRUD de cenas, filtros/ordenação, estado, associação com arquivos e configuração das sequências (cobertura contínua/sobreposições). |
| `script_service.py` | Importação de SRT/TXT/MD como referência, com extração de blocos e tempos; não cria cenas. |
| `inventory_service.py` | Varredura da pasta autorizada, categorias, FFprobe, hash SHA-256 em blocos, comparação com hash registrado sem atalho por data/tamanho. |
| `version_service.py` | Registro de versões com snapshot dos hashes existentes; nome/data não podem ser sobrescritos. |
| `checkpoint_service.py` | Snapshot de cenas/progresso/pendências, manifesto de arquivos/hashes e verificação posterior contra o disco. |
| `render_service.py` | Registro manual de renderizações e inspeção do arquivo de saída com FFprobe (existência, duração, compatibilidade). |
| `validation_engine.py` | Regras determinísticas, verificações com estado `verificado`/`sem_dados`/`nao_verificado` e persistência do histórico de validações. |
| `dashboard_service.py` | Indicadores reais do projeto ativo, gráficos, alertas e atividades recentes. |
| `report_service.py` | Montagem dos dados, relatórios Markdown/JSON, contexto para IA, remoção do caminho local por padrão e próxima ação sugerida. |
| `demo_service.py` | Carga e remoção isoladas do projeto demonstrativo; nunca apaga arquivos do disco. |
| `progress.py` | Progresso por cenas e cobertura temporal pela união de intervalos válidos. |
| `jobs.py` | `JobManager` em memória para inventário/hash em threads, com progresso, resultado/erro e bloqueio de job concorrente no mesmo projeto/escopo. |
| `media.py` | Chamada segura ao FFprobe com lista de argumentos, timeout e leitura de metadados. |
| `utils.py` | Utilidades de datas ISO UTC, duração, bytes, slug e normalização. |

### Transações

Serviços que alteram dados chamam `db.commit()` ao final; em erros de integridade fazem `rollback` antes de converter para `ConflictError`. A carga da demonstração remove o projeto parcial se a população falhar (`try/except` com rollback e exclusão). O histórico de validações é gravado em transação com as ocorrências. `activities` registra eventos relevantes para o dashboard.

## 5. Inventário e mídia

1. A pasta do projeto precisa ser um caminho absoluto existente, informado explicitamente. A validação rejeita raiz de unidade, a pasta pessoal inteira e pastas do sistema (Windows).
2. O escaneamento percorre a pasta com `os.scandir` sem seguir links simbólicos nem junções. Diretórios ignorados: `.git`, `.venv`, `venv`, `node_modules`, `__pycache__`, `.freebuff`, `.idea`, `.vscode` e nomes iniciados por `.`. Limites: 20.000 arquivos e profundidade 16.
3. Cada arquivo é classificado por extensão em vídeo, áudio, imagem, documento, legenda, roteiro, Blender, script/código ou outro.
4. Categorias de mídia (vídeo, áudio, imagem) passam pelo FFprobe quando disponível. Falha no FFprobe não invalida o inventário básico.
5. Arquivos novos são inseridos; alterações de tamanho/data atualizam o registro; ausentes ficam com `available = 0` e o registro é preservado para histórico. Se um arquivo ausente reaparece com os mesmos metadados, ele volta a disponível sem contar como modificado.
6. Hashes **não** são calculados por padrão no escaneamento. As rotas de hash iniciam um job em background: todos os arquivos, apenas pendentes ou IDs selecionados. O cálculo lê o arquivo em blocos de 1 MiB com `hashlib.sha256`.
7. A verificação de hash registrado sempre relê o conteúdo real do arquivo (sem atalho por tamanho/data), então uma alteração com mesma data e tamanho é detectada.

O `JobManager` roda a tarefa em uma thread com contexto Flask próprio. O estado (`queued`, `running`, `done`, `error`, progresso, mensagem, resultado) fica em memória e é consultado por polling em `GET /api/projects/<id>/inventory/status`. Ao reiniciar o servidor, o progresso em memória se perde, mas inventário e hashes já gravados no SQLite permanecem.

## 6. Validação determinística

O motor em `validation_engine.py` não usa modelo de linguagem. Ele lê o estado atual do banco e, quando aplicável, a pasta autorizada, e executa 9 verificações. Cada verificação tem estado:

- `verificado`: havia dados/ferramenta suficientes para avaliar;
- `sem_dados`: faltam dados (ex.: projeto sem cenas, sem vídeos associados, FPS não informado);
- `nao_verificado`: ferramenta necessária ausente (ex.: FFprobe indisponível).

Cada ocorrência registra regra, categoria, gravidade (`erro` ou `aviso`), título, descrição, evidência, entidade afetada e ação sugerida. O resultado geral é:

- **Erro** se houver ao menos uma ocorrência de erro;
- **Aviso** se houver apenas avisos;
- **Não verificado** se nada foi verificado;
- **Aprovado** caso contrário.

Sequências só avaliam lacunas/sobreposições quando `continuous = 1`; `allow_overlaps = 1` desativa sobreposições intencionais. Capítulos novos criados por cenas nascem com cobertura contínua desligada. O motor não altera nem corrige arquivos.

## 7. Checkpoints, versões e renderizações

- **Versão**: nome único no projeto, data, descrição, alterações, estado, observações e arquivos do inventário com o hash existente no momento. Não é possível renomear/sobrescrever uma versão registrada; apenas atualizar metadados descritivos/estado.
- **Checkpoint**: nome único no projeto, versão obrigatória, snapshot das cenas, progresso, pendências, manifesto de arquivos (da versão por padrão, ou seleção explícita) e hashes disponíveis. A verificação calcula o estado atual de cada arquivo do manifesto: `integro`, `alterado`, `ausente`, `sem_hash`, além de caminho inválido/pasta ausente. O resultado é gravado no checkpoint. Não copia nem restaura arquivos.
- **Renderização**: registro manual com estado informado pelo usuário. A inspeção verifica se a pasta existe, se o caminho relativo está dentro dela, se o arquivo de saída existe e, com FFprobe, se há mídia válida e se a duração medida é compatível com a informada (tolerância de `max(0,5 s, 2%)`). O JH Studio não inicia nem controla renders.

## 8. Relatórios e contexto para IA

`report_service.build_report_data` reúne projeto, progresso, sequências, cenas, arquivos, versões, checkpoints, renderizações, validação, alertas e pendências. A partir desses dados são gerados:

- Markdown (`md`/`markdown`);
- JSON (`json`);
- Contexto para IA (`context`), texto estruturado com projeto, estado, cenas concluídas, pendências, problemas, última versão, arquivos pertinentes e próxima ação sugerida.

O caminho absoluto da pasta do projeto é omitido por padrão. A omissão também remove esse caminho de evidências de validação, descrições e ações sugeridas. Caminhos relativos dos arquivos permanecem. Quando o usuário marca “Incluir o caminho local absoluto da pasta do projeto”, o campo `pasta_local` (JSON) e o caminho em Markdown/contexto são incluídos.

Nenhum dado é enviado a serviços externos: copiar ou baixar é uma ação explícita do usuário. A “próxima ação sugerida” é determinística, derivada das regras atuais.

## 9. Interface e front-end

- Tema escuro em grafite, cor principal azul discreta (`#5b8def`), verde/amarelo/vermelho para estados semânticos.
- Sidebar fixa no desktop; menu deslizante com backdrop e fechamento por `Escape` em telas pequenas. Layout verificado em 390×844.
- Componentes: cards de indicadores, gráficos leves, tabelas com rolagem interna, filtros, badges, `<dialog>` nativo para formulários/confirmação, toasts, estados de carregamento/erro/vazio/sucesso.
- Barras de progresso usam o elemento nativo `<progress>`; não há estilos inline, mantendo a CSP `style-src 'self'` sem `unsafe-inline`.
- O helper `h(tag, props, ...)` cria elementos com `textContent` e atributos; dados da API nunca são inseridos com `innerHTML`. O único uso de HTML em relatórios é texto dentro de `<pre>` via `textContent`.
- `app.js` centraliza `fetch` com token CSRF, tratamento de erro JSON, downloads via link, cópia para área de transferência, confirmação assíncrona e foco de diálogo síncrono após `showModal()`.

## 10. Segurança e limites de confiança

- O servidor é loopback. Não há autenticação; qualquer processo local com acesso à porta poderia usar a API. Não exponha a aplicação em rede.
- A API considera todos os dados do usuário não confiáveis: valida tipos, tamanhos, enums, datas, caminhos e IDs pertencentes ao projeto da URL.
- Os serviços verificam o projeto da URL em todas as operações aninhadas, evitando mistura de dados entre projetos.
- A CSP não permite scripts/estilos inline nem `eval`; por isso o front-end usa CSS externo, `<progress>` e texto via DOM.
- A importação de roteiro aceita apenas nome de arquivo sem separadores, extensões `.srt`, `.txt`, `.md`/`.markdown`, até 512 KB, com limites de blocos (2.000 para SRT; 500 para texto).
- O FFprobe é chamado com `subprocess.run([...], shell=False, timeout=...)`; nenhum arquivo do inventário é executado.
- O banco e o segredo de sessão ficam em `instance/`, ignorados pelo Git.

## 11. Decisões técnicas e motivos

| Decisão | Motivo |
| --- | --- |
| `sqlite3` puro em vez de ORM | Simplicidade, transparência educacional e controle das consultas. |
| Schema versionado em `schema_migrations` | Evolução segura do banco sem recriar dados. |
| Flask + Jinja2 + JS sem frameworks | Leveza, funciona em computador modesto, sem build de front-end. |
| Jobs em thread + polling | Operações de inventário/hash não bloqueiam a interface e não exigem fila externa. |
| Hash sob demanda | Evita leitura pesada de vídeos grandes no carregamento inicial. |
| Verificação de conteúdo real para hash | Detecta alteração mesmo quando data e tamanho são preservados. |
| `<progress>` e classes utilitárias | Atende à CSP restritiva sem estilos inline. |
| Snapshot JSON em checkpoints/validações | Preserva o estado histórico sem tabelas excessivamente normalizadas. |
| Pasta autorizada validada | Impede varredura acidental de unidades, pasta pessoal ou pastas do sistema. |
| Projeto demonstrativo com `demo_key` | Carga/remoção isoladas e identificáveis. |

## 12. Empacotamento e execução desktop (Missão 002)

A arquitetura interna da aplicação (Flask, serviços, repositórios, SQLite, templates) não mudou na distribuição. O que foi acrescentado ao redor dela:

- **`packaging/jh_studio_launcher.py`:** entrypoint do `JH-Studio.exe`. Inicia o servidor Waitress (4 threads, `127.0.0.1`), mostra a janela de controle Tkinter e coordena o encerramento seguro. O PyInstaller usa `packaging/JH-Studio.spec` (one-folder, sem console, `Recursos internos/`).
- **`app/desktop_support.py`:** resolve a pasta de dados (`%LOCALAPPDATA%\JHStudio` ou `JH_STUDIO_DATA_DIR`), consulta `/api/health`, confirma identidade, registra a instância, sonda portas 5000–5020, mantém trava de arquivo e abre o navegador padrão.
- **Dados externos:** `JH_STUDIO_DATA_DIR` aponta o banco/config/logs; `JH_STUDIO_DEMO_DIR` aponta os arquivos da demo; `JH_STUDIO_NO_BROWSER=1` desativa a abertura do navegador. O banco continua no mesmo esquema versão 1.
- **Fronteira de confiança:** nenhuma porta é considerada “JH Studio” apenas por responder; é obrigatório o `/api/health` novo. Processos de terceiros nunca são encerrados. O executável não tem assinatura Authenticode (`NotSigned`) e o pacote não inclui FFmpeg/FFprobe.
- **Desenvolvimento x produção:** `run.py`, `setup.bat` e `iniciar.bat` continuam para desenvolvimento e usam `instance/`; o executável portátil usa `%LOCALAPPDATA%\JHStudio` e não depende do `.venv`.
- Documentação operacional: `docs/BUILD_E_DISTRIBUICAO.md` e os relatórios em `DISTRIBUICAO/`.


## Revisão desktop

O executável abre em janela própria com pywebview e o runtime WebView2 do Windows. Esta edição substitui a antiga janela Tk e a abertura automática do navegador. O serviço e os dados continuam locais. O runtime do Windows deve estar presente. Ctrl+K abre a busca de seções. As medições e hashes da versão anterior permanecem históricos. Confira os valores atuais em DISTRIBUICAO/SHA256SUMS.txt.
