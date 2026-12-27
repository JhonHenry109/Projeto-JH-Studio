# Guia de aprendizado — JH Studio

Este guia explica como o JH Studio funciona por dentro, em português, para apoiar os estudos de programação e engenharia de software. Ele não substitui a leitura do código: cada seção aponta os arquivos principais e propõe exercícios práticos.

> **Transparência:** a implementação inicial do MVP 001 foi escrita pela IA no Freebuff a partir da especificação de João Victor. João ainda não alterou manualmente o código. Os exercícios abaixo são sugestões para a próxima etapa de aprendizado; nenhum deles foi marcado como feito por João.

## 1. Como o back-end funciona

O JH Studio usa **Flask**, um microframework web em Python. A fábrica `create_app()` em `app/__init__.py` monta a aplicação:

1. define pastas de templates e arquivos estáticos (`app/templates` e `app/static`);
2. carrega configurações (banco, limites, FFprobe, timeout);
3. gera ou lê uma chave de sessão local em `instance/secret_key`, que fica fora do Git;
4. inicializa o SQLite com `init_db(app)`;
5. registra as proteções de segurança (`register_security`);
6. cria o `JobManager` em `app.extensions["job_manager"]`;
7. registra os blueprints de páginas e API;
8. registra tratadores de erro que devolvem JSON em `/api/*` e HTML nas páginas comuns.

O arquivo `run.py` só chama `create_app()` e sobe `app.run(host="127.0.0.1", debug=False, use_reloader=False, threaded=True)`.

As camadas são:

- **Rotas** (`app/routes`): recebem a requisição HTTP e devolvem resposta. Não contêm regras de negócio complexas.
- **Serviços** (`app/services`): validam regras, orquestram operações, transações e chamadas a repositórios.
- **Repositórios** (`app/repositories`): executam SQL parametrizado no SQLite.
- **Modelos/validadores** (`app/models/__init__.py`): verificam tipos, limites e valores aceitos.
- **Banco** (`app/database.py`): conecta, ativa chaves estrangeiras, cria o esquema versionado.
- **Segurança** (`app/security.py`): CSRF, cabeçalhos HTTP e caminhos autorizados.

Separar essas responsabilidades facilita testar e entender cada parte. Por exemplo, `create_scene` pode ser testado sem navegador e sem HTTP.

## 2. Como as rotas recebem requisições

Uma rota Flask é uma função decorada:

```python
@bp.post("")
def create_scene(project_id: int):
    return jsonify(scene_service.create_scene(get_db(), project_id, json_body())), 201
```

Em `app/routes/api_scenes.py`:

- o prefixo do blueprint é `/api/projects/<int:project_id>/scenes`;
- `project_id` chega convertido em inteiro pelo Flask;
- em `POST`/`PUT`/`PATCH`, `json_body()` lê e valida o corpo JSON;
- em `GET`, filtros chegam por `request.args` (`?status=concluida&q=...`);
- a resposta é um dicionário Python convertido em JSON por `jsonify`, com status HTTP 201 para criação.

Antes de qualquer rota de escrita em `/api/*`, o `before_request` em `app/security.py` valida o cabeçalho `X-CSRF-Token`. Isso impede que outro site ou script envie alterações usando a sessão do usuário. Nas páginas HTML, o token vai para uma meta tag e o JavaScript o envia automaticamente.

Erros de aplicação são exceções (`ValidationError`, `NotFoundError`, `ConflictError`, `SecurityError`). O tratador global em `app/__init__.py` converte cada uma em:

```json
{ "erro": "Mensagem legível.", "codigo": "codigo_curto" }
```

com o status HTTP adequado (400, 404, 409, 403).

## 3. Como a API retorna informações

A API sempre devolve JSON. Alguns exemplos de formatos:

- `GET /api/projects/1/scenes` → `{ "scenes": [ ... ] }`;
- `GET /api/projects/1/inventory/status` → `{ "job": { ... } ou null }`;
- `POST /api/projects/1/validations/run` → validação completa com `status`, `summary`, `checks` e `issues`;
- `GET /api/projects/1/reports/preview?format=md` → `{ "format": "markdown", "content": "...", "filename": "...", "include_paths": false }`.

Os serviços montam os objetos e adicionam rótulos em português (por exemplo, `status_label`), evitando que o front-end precise conhecer todos os códigos internos. A rota de exportação é uma exceção: devolve o arquivo como download (`Content-Disposition: attachment`).

## 4. Como o JavaScript se comunica com a API

O navegador não usa frameworks nem bundler. Cada página HTML carrega `app.js` e um script específico (por exemplo, `scenes.js`) com `defer`.

O helper central em `app/static/js/app.js` é `JH.api(url, options)`:

1. pega o método (`GET`, `POST`, `PUT`, `PATCH`, `DELETE`);
2. converte `options.body` em JSON, exceto quando já é `FormData` (importação de arquivo);
3. adiciona `X-CSRF-Token` nas operações de escrita;
4. faz `fetch` com `credentials: "same-origin"`;
5. lê a resposta como JSON e lança um erro com a mensagem do servidor quando o status não é 2xx.

Fluxo típico em `scenes.js`:

```javascript
const saved = await JH.api(projectUrl('/scenes'), { method: 'POST', body: payload });
closeDialog(dialog);
toast('Cena ' + saved.code + ' criada.', 'success');
await loadSequences();
await loadScenes();
```

Para montar a interface, `h(tag, props, ...filhos)` cria elementos do DOM e usa `textContent` para texto. Isso evita injeção de HTML: dados vindos da API são tratados como texto, nunca como marcação.

Estados de tela seguem o mesmo padrão: `hidden` em blocos de carregamento/erro/vazio, renderização da tabela com `replaceChildren` e mensagens temporárias com `toast`. Inventário e hash usam polling: o `POST` devolve `202` com um job, e `files.js` consulta `/inventory/status` a cada 600 ms até `done` ou `error`.

## 5. Como o banco de dados está organizado

O banco é um arquivo SQLite em `instance/jh_studio.sqlite3`. O esquema fica em `app/database.py` (`MIGRATION_001`, versão 1). As tabelas principais são:

- `projects`: projeto e pasta autorizada;
- `sequences`: capítulos com cobertura contínua/sobreposições;
- `scenes`: cenas e intervalos;
- `files`: inventário de arquivos e metadados;
- `scene_files`: associação N:N entre cenas e arquivos;
- `script_imports`: SRT/TXT/MD importados como referência;
- `versions` e `version_files`: versões e snapshot de arquivos/hashes;
- `checkpoints` e `checkpoint_files`: estado, progresso, pendências e manifesto;
- `renders`: renderizações registradas manualmente;
- `validations` e `validation_issues`: histórico e ocorrências da validação;
- `activities`: linha do tempo do projeto;
- `schema_migrations`: versões aplicadas do esquema.

Regras de integridade ficam no próprio banco: chaves estrangeiras com `ON DELETE CASCADE` (ou `SET NULL`/`RESTRICT` onde o histórico precisa sobreviver), `CHECK` para enums e limites, `UNIQUE` para códigos e nomes. `get_db()` abre uma conexão por requisição e a fecha no fim. Toda consulta usa parâmetros (`?`), nunca concatenação de texto do usuário.

## 6. Como os arquivos são analisados

O inventário começa em `app/routes/api_inventory.py`, que inicia um job chamando `inventory_service.scan_project`.

Passos de `scan_project`:

1. confirma que o projeto existe e não está arquivado;
2. valida a pasta autorizada (caminho absoluto existente, que não seja raiz de unidade, pasta pessoal inteira ou pasta do sistema);
3. percorre a pasta com `os.scandir` sem seguir links simbólicos ou junções; ignora pastas como `.git`, `.venv`, `node_modules`, `__pycache__`, `.freebuff`, `.idea`, `.vscode` e nomes que começam com ponto;
4. classifica cada arquivo pela extensão (vídeo, áudio, imagem, documento, legenda, roteiro, Blender, código, outro);
5. para vídeo, áudio e imagem, chama o FFprobe quando disponível, com lista de argumentos, sem shell, e timeout de 15 segundos;
6. compara com os registros já existentes: novo, modificado (tamanho/data), inalterado ou ausente; ausente vira `available = 0`, sem apagar o histórico;
7. grava o resumo e registra atividade.

O scan **não calcula hash por padrão**. O FFprobe nunca executa o arquivo; apenas lê metadados. Se o FFprobe não estiver disponível, o inventário básico (nome, categoria, tamanho, data) continua funcionando; os metadados de mídia ficam pendentes e a verificação de FPS fica como Não verificado.

A pasta do projeto só é lida depois de escolhida explicitamente pelo usuário. O sistema não varre o Projeto 45 nem pastas pessoais automaticamente.

## 7. Como funcionam os hashes

O hash usado é **SHA-256**, calculado em `inventory_service.sha256_file`:

```python
digest = hashlib.sha256()
with open(path, "rb") as handle:
    while True:
        chunk = handle.read(1024 * 1024)
        if not chunk:
            break
        digest.update(chunk)
return digest.hexdigest()
```

O arquivo é lido em blocos de 1 MiB, sem carregar tudo na memória. O hash é registrado no banco (`files.sha256`) junto com tamanho, data e momento do registro. Ele é calculado sob demanda:

- botão **Hashes pendentes**: envia `{ "only_missing": true }`;
- botão **Registrar hash dos selecionados**: envia `{ "file_ids": [...] }`;
- `POST /inventory/scan` com `calculate_hashes: true` também pode calcular.

A verificação de integridade sempre relê o conteúdo real do arquivo e compara com o hash registrado. Não há atalho por tamanho/data: isso garante que uma alteração que preserve data e tamanho ainda seja detectada. O custo é ler o arquivo inteiro, o que pode ser lento em vídeos grandes. Hashes de arquivos de inventário, versões e manifestos de checkpoint alimentam as regras de validação.

## 8. Como são calculados os indicadores

O progresso fica em `app/services/progress.py`:

- **Progresso por cenas**: quantidade de cenas com estado `concluida` dividida pelo total de cenas, em porcentagem. Se não há cenas, o valor é `null` (exibido como “Não disponível”).
- **Progresso temporal**: união dos intervalos `[início, fim)` das cenas com intervalo válido (`início >= 0` e `fim > início`), limitada à duração planejada quando informada. A união evita contar duas vezes tempos sobrepostos. O resultado é `covered_seconds / planned_duration_seconds`. Sem duração planejada ou sem cenas válidas, o valor é `null`.

O `dashboard_service` usa esses cálculos e consultas agregadas para montar:

- totais de projetos ativos/arquivados;
- cenas por estado e arquivos por categoria;
- arquivos inventariados, armazenamento disponível (soma dos arquivos disponíveis) e hashes;
- última versão e último checkpoint;
- alertas da última validação;
- atividades recentes.

Nenhum indicador é fixo: os testes verificam que valores mudam com os dados e que o dashboard exibe estado vazio quando não há projeto/cenas/arquivos. No projeto demonstrativo, por exemplo, 4 de 16 cenas concluídas = 25% e a união dos intervalos válidos cobre 13:45 de 15:00 = 91,7%.

## 9. Como funciona o motor de validação

O motor em `app/services/validation_engine.py` é determinístico: não há modelo de linguagem, apenas regras. Ele executa 9 verificações:

1. arquivos ausentes;
2. hashes SHA-256 (inventário, versões e manifestos de checkpoint);
3. conteúdo duplicado (mesmo SHA-256 em arquivos disponíveis);
4. intervalos das cenas (`fim > início` e `início >= 0`);
5. sobreposições e lacunas em sequências com cobertura contínua;
6. duração planejada (cenas além do fim planejado);
7. cenas concluídas com arquivos associados;
8. referências de checkpoint (arquivo do manifesto ausente no disco);
9. compatibilidade de mídia (FPS de vídeos associados a cenas comparado ao FPS inteiro do projeto, tolerância de 0,05).

Cada verificação recebe um estado:

- `verificado`: dados e ferramenta suficientes;
- `sem_dados`: faltam dados (projeto sem cenas, sem vídeos associados, FPS não informado etc.);
- `nao_verificado`: ferramenta ausente (FFprobe indisponível).

Sequências só avaliam lacuna/sobreposição se `continuous = 1`; `allow_overlaps = 1` desliga o alerta de sobreposição. Capítulos novos nascem com `continuous = 0`, então pausas ou sobreposições nesses capítulos não são defeitos automáticos.

Cada ocorrência é criada com `_issue(regra, categoria, gravidade, título, descrição, evidência, entidade, ação)`. O resultado geral é `erro` se houver algum erro, `aviso` se houver só avisos, `nao_verificado` se nada foi verificado, senão `aprovado`. O resultado é salvo em `validations` e `validation_issues`; o motor nunca altera arquivos nem corrige dados.

Para adicionar uma regra, o padrão é: criar uma verificação ou acrescentar ocorrências a uma verificação existente, com estado correto, evidência útil, entidade e ação sugerida, e escrever um teste que prove o caso positivo e o negativo.

## 10. Como executar os testes

Instale as dependências de desenvolvimento (inclui pytest e Playwright):

```bat
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

Rode a suíte completa:

```bat
.venv\Scripts\python.exe -m pytest -q
```

Comandos úteis:

```bat
:: só back-end, sem navegador
.venv\Scripts\python.exe -m pytest -q --ignore=tests/test_ui.py

:: arquivo específico
.venv\Scripts\python.exe -m pytest -q tests/test_validation.py

:: um teste específico, mostrando o motivo de skip
.venv\Scripts\python.exe -m pytest -q tests/test_projects.py -rs

:: testes de interface
.venv\Scripts\python.exe -m pytest -q tests/test_ui.py
```

Os testes de back-end usam `tests/conftest.py`: cada teste recebe um banco SQLite temporário e a aplicação é criada com `TESTING=True`. Os testes de UI sobem um servidor real em porta efêmera com banco temporário e controlam o Edge headless. Nada toca o banco `instance/jh_studio.sqlite3`.

Resultado esperado na última verificação (Missão 002): `66 passed, 1 skipped` (o skip é o link simbólico no Windows). Um teste novo deve falhar antes da implementação e passar depois; evite testes que dependem de caminhos absolutos da máquina.

## 11. Exercícios práticos sugeridos

Os exercícios estão em ordem crescente de dificuldade. Antes de começar, crie um branch ou faça uma cópia da pasta; rode a suíte para confirmar que está tudo passando. Depois de cada exercício, rode os testes e escreva um teste novo.

### Exercício 1 — Adicionar um novo filtro de cenas

**Objetivo:** filtrar cenas por técnica audiovisual (`technique`).

Pistas:

1. `app/repositories/scenes_repo.py`: adicione um parâmetro `technique` em `list_scenes` e uma cláusula `s.technique = ?` (ou `LIKE` com escape).
2. `app/services/scene_service.py`: repasse `filters.get("technique")`.
3. `app/routes/api_scenes.py`: leia `request.args.get("technique")`.
4. `app/templates/scenes.html`: crie um campo de busca ou seleção com id próprio.
5. `app/static/js/scenes.js`: inclua o valor em `URLSearchParams`, no listener de mudança e em `clearFilters`.
6. `tests/test_scenes_scripts.py`: crie cenas com técnicas diferentes e confirme o filtro.

Critério de aceite: a API e a interface filtram corretamente; limpar filtros volta a mostrar todas as cenas.

### Exercício 2 — Criar um campo adicional para cenas

**Objetivo:** adicionar `priority` (prioridade: `baixa`, `media`, `alta`) às cenas.

Pistas:

1. `app/database.py`: crie `MIGRATION_002` com `ALTER TABLE scenes ADD COLUMN priority TEXT NOT NULL DEFAULT 'media' CHECK(priority IN ('baixa','media','alta'));` e adicione `(2, MIGRATION_002)` em `MIGRATIONS`. Não altere o SQL da versão 1.
2. `app/models/__init__.py`: valide o novo campo em `validate_scene_payload`.
3. `app/repositories/scenes_repo.py`: inclua o campo no `INSERT`/`UPDATE` e na leitura (o `SELECT s.*` já traz colunas novas).
4. `app/templates/scenes.html` e `app/static/js/scenes.js`: adicione o controle no diálogo e envie no payload.
5. Se quiser exibir na tabela ou em relatórios, atualize `scenes.js` e `report_service.py`.
6. Testes: criar cena sem o campo (padrão `media`), com valor válido e com valor inválido (erro 400).

Critério de aceite: bancos antigos migram para a versão 2 sem perder dados; `GET /api/health` mostra `schema: 2`.

### Exercício 3 — Implementar uma regra de validação

**Objetivo:** gerar um aviso para cena em revisão sem nenhum arquivo associado.

Pistas:

1. Em `validation_engine.py`, dentro da verificação “Cenas concluídas com arquivos associados” (ou crie uma verificação nova), verifique cenas com `status == "em_revisao"` e nenhum arquivo associado.
2. Use `_issue("review_scene_without_files", "cenas", "aviso", ...)` com descrição, evidência (código, título e estado), entidade e ação sugerida (“Associe um arquivo ou revise o estado da cena.”).
3. Cuidado para não duplicar o erro de cena concluída sem arquivos: uma cena `em_revisao` não é `concluida`.
4. Registre a regra em `docs/ROTAS_API.md` e `README.md`.
5. Teste em `tests/test_validation.py`: uma cena em revisão sem arquivo gera aviso; com arquivo não gera; cena planejada não gera esse aviso.

Critério de aceite: a ocorrência aparece na API, na página de Validação e no relatório; o estado geral muda de Aprovado para Aviso quando só houver esse caso.

### Exercício 4 — Criar uma nova rota REST

**Objetivo:** criar `GET /api/projects/<project_id>/chapters`, que devolve a lista de capítulos com contagem de cenas e progresso por quantidade de cenas concluídas.

Pistas:

1. Crie uma função em `scene_service.py` (ou `project_service.py`) que consulta as cenas agrupadas por `chapter` e calcula `total`, `done` e `percent`.
2. Registre a rota no blueprint adequado (`api_scenes.py`, prefixo `/api/projects/<int:project_id>`), validando o projeto com `require_project`.
3. Escreva um teste em `tests/test_api.py` ou `tests/test_scenes_scripts.py` cobrindo projeto vazio, projeto com cenas em capítulos diferentes e isolamento entre projetos.
4. Documente a rota em `docs/ROTAS_API.md`.

Critério de aceite: a rota exige projeto existente, devolve apenas dados do projeto da URL e respeita o contrato JSON documentado.

### Exercício 5 — Escrever um teste automatizado

**Objetivo:** escrever um teste que reproduza e proteja uma correção real.

Escolha um comportamento: por exemplo, o relatório não deve incluir o caminho absoluto da pasta quando `include_paths=0`, mesmo que exista uma evidência de checkpoint contendo esse caminho. Crie um projeto temporário, um arquivo, um checkpoint com referência ausente e execute `generate_report` com e sem `include_paths`. Verifique que:

- com `include_paths=False`, o caminho da pasta temporária não aparece no Markdown, JSON nem contexto;
- com `include_paths=True`, o caminho aparece;
- o caminho relativo do arquivo continua presente.

Pistas: use as fixtures `db`, `project_factory` e `write_file` de `tests/conftest.py`; estude `tests/test_reports_dashboard_demo.py`. Rode o teste antes e depois de qualquer mudança para confirmar que ele realmente testa algo.

### Exercício 6 — Personalizar um indicador do dashboard

**Objetivo:** acrescentar um card “Arquivos com hash” no dashboard, mostrando `arquivos_com_hash` e o percentual em relação aos arquivos registrados.

Pistas:

1. Confira o retorno de `dashboard_service.get_dashboard`: os campos `arquivos_com_hash`, `arquivos_registros` e `arquivos_inventariados` já existem.
2. `app/templates/dashboard.html`: adicione um card com ids próprios na grade de indicadores.
3. `app/static/js/dashboard.js`: preencha os elementos textuais (use `textContent`, nunca `innerHTML`).
4. `app/static/css/style.css`: a grade `.metric-grid` usa 4 colunas no desktop e 2 em telas menores; com um card a mais, ajuste a grade ou o layout para não deixar uma célula vazia e verifique 390 px.
5. `tests/test_ui.py`: amplie o teste do dashboard para conferir o novo indicador com os valores reais da demonstração.
6. `tests/test_reports_dashboard_demo.py`: se necessário, confirme o valor no retorno da API.

Critério de aceite: o card mostra dados reais, fica coerente em estado vazio (sem arquivos) e não quebra o layout em 390 px.

### Exercício 7 (opcional) — Melhorar acessibilidade do filtro de cenas

**Objetivo:** anunciar o número de resultados filtrados para leitores de tela.

Pistas: `#scenes-footer` já recebe o resumo “Exibindo N cenas...”. Adicione `aria-live="polite"` ao elemento ou um texto oculto visualmente que anuncie o resultado; teste com o teste de UI/inspeção do DOM. Evite duplicar anúncios a cada digitação: o filtro de busca já tem debounce de 260 ms.

## 12. Hábitos de estudo recomendados

1. **Leia o fluxo completo:** rota → serviço → repositório → banco e volte pelo retorno. Desenhe o fluxo no papel antes de mudar algo.
2. **Rode um teste por vez:** `pytest -q tests/test_x.py::test_nome -vv` mostra exatamente o que falhou.
3. **Faça mudanças pequenas:** uma alteração por vez, com teste correspondente.
4. **Não use `innerHTML`:** mantenha o padrão de `textContent`/`h()` para evitar XSS.
5. **Respeite a CSP:** não introduza estilos inline nem scripts inline; use classes CSS e arquivos em `app/static`.
6. **Registre decisões:** ao final de cada exercício, anote o que aprendeu no seu próprio caderno ou em um arquivo de notas.
7. **Consulte o relatório de testes:** [RELATORIO_DE_TESTES.md](RELATORIO_DE_TESTES.md) mostra o que já está coberto e o que não está.
