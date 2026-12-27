# Instruções para agentes de IA — JH Studio

Este arquivo orienta agentes de IA que trabalharem neste repositório. Leia também `README.md`, `docs/ARQUITETURA.md` e `docs/LIMITACOES_CONHECIDAS.md`.

## Contexto do projeto

- **Nome:** JH Studio — gerenciador local de produção audiovisual (MVP 001, Missão 001; distribuição portátil 1.0.0, Missão 002).
- **Dono:** João Victor. Projeto profissional e educacional.
- **Idioma:** código, interface, documentação, mensagens e commits em português do Brasil.
- **Raiz:** a pasta que contém este arquivo. Use caminhos relativos; não grave caminhos absolutos da máquina em código, documentação ou arquivos versionados.
- **Stack:** Python 3.12.10, Flask 3.1.2, Waitress 3.0.2, SQLite via `sqlite3` puro, HTML/Jinja2, CSS3, JavaScript sem frameworks, Pytest 8.4.2 e Playwright 1.66.1 (apenas testes de UI, usando Microsoft Edge/`channel="msedge"`). Build: PyInstaller 6.16.0, Pillow 13.0.0 (somente ícone), Tkinter/Tcl-Tk 8.6 (janela de controle).
- **Ambiente virtual:** use sempre `.venv/Scripts/python.exe` no Windows. Não instale nem altere pacotes no Python global.
- **Banco real:** `instance/jh_studio.sqlite3` (não versionado). Não altere nem apague o banco real em tarefas rotineiras; testes devem usar bancos e pastas temporárias.

## Comandos principais

```bat
:: ambiente (se ainda não existir)
setup.bat

:: iniciar servidor local em 127.0.0.1:5000
.venv\Scripts\python.exe run.py

:: inicializar banco (idempotente)
.venv\Scripts\python.exe scripts\init_db.py

:: carregar demonstração (idempotente)
.venv\Scripts\python.exe scripts\seed_demo.py

:: suíte completa
.venv\Scripts\python.exe -m pytest -q

:: apenas back-end
.venv\Scripts\python.exe -m pytest -q --ignore=tests/test_ui.py

:: capturas reais (banco temporário)
.venv\Scripts\python.exe scripts\capturar_telas.py

:: distribuição portátil (Missão 002) — build e teste isolado
.venv\Scripts\python.exe scripts\build_distribuicao.py
.venv\Scripts\python.exe scripts\testar_distribuicao.py

:: verificar assinatura (não altera o arquivo)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts\verificar_assinatura.ps1 -Caminho DISTRIBUICAO\JH-Studio\JH-Studio.exe
```

Resultado de referência da última execução completa (Missão 002): `66 passed, 1 skipped` (o skip é a criação de link simbólico no Windows em `tests/test_projects.py`). O harness da distribuição tem 16 aprovados, 0 falhos e 4 não verificados (limitações de ambiente). Leia `docs/BUILD_E_DISTRIBUICAO.md` antes de recompilar.

## Regras de trabalho

1. **Escopo mínimo:** faça o que foi pedido e nada além. Não refatore áreas não relacionadas.
2. **Não publique nem gaste:** não crie repositório remoto, não faça `git push`, deploy ou publicação sem pedido explícito. Não contrate serviços, não compre APIs e não adicione dependências pagas.
3. **Não acesse dados pessoais:** não leia o Projeto 45, o portfólio existente, pastas pessoais ou arquivos fora da raiz, salvo caminho explicitamente fornecido pelo usuário para a tarefa.
4. **Preserve dados e arquivos externos:** operações de inventário são somente leitura; arquivar/remover projeto nunca apaga arquivos do disco.
5. **Banco:** não versione `instance/*` (exceto `.gitkeep`), `*.sqlite3`, `instance/secret_key`, `.venv/`, caches ou `.freebuff/`. Não guarde credenciais.
6. **Testes primeiro quando possível:** para correções e recursos, adicione ou ajuste um teste focado. Corrija a causa; não enfraqueça asserções nem esconda erros.
7. **Demonstração isolada:** o projeto demonstrativo tem `demo_key = "documental-a-ultima-sessao"`. Carregar/remover a demo não pode afetar outros projetos nem apagar `demo/`.
8. **Não simule funcionalidades:** não crie botões decorativos nem interfaces que aparentem renderizar, restaurar backup ou usar IA generativa quando isso não existe.
9. **Distribuição:** não inclua banco pessoal, `instance/`, `.venv`, credenciais, FFmpeg/FFprobe nem caminhos privados em `DISTRIBUICAO/` ou no ZIP. O build é **não assinado**; nunca use certificado autoassinado nem simule confiança. Se mudar `app/`, `packaging/` ou o spec, rode o build completo e o harness de distribuição; se mudar só textos externos, use `--skip-build` e revalide os hashes. Atualize hashes nos documentos quando o build mudar. Não publique release nem faça push sem pedido.

## Distribuição (Missão 002)

- **Formato:** Windows x64, PyInstaller one-folder, sem console, pasta `DISTRIBUICAO/JH-Studio/` + ZIP `DISTRIBUICAO/JH-Studio-v1.0-Windows-x64.zip`.
- **Versão:** `APP_VERSION = "1.0.0"` em `app/__init__.py`; metadados PE 1.0.0; health inclui `identificador: "jh-studio"`, `api: 1`, `versao: "1.0.0"`, `schema: 1`.
- **Entrypoint:** `packaging/jh_studio_launcher.py` (janela Tk + Waitress em `127.0.0.1`). Suporte em `app/desktop_support.py`. O `JH-Studio.exe` de entrada depende de `Recursos internos/`.
- **Dados:** `%LOCALAPPDATA%\JHStudio\{banco,config,logs,demo,temp}`; a demo só é carregada na primeira execução de banco vazio (marcador `config/demo_inicial.json`). Nunca grave dados do usuário na pasta do executável.
- **Portas e instância:** tenta 5000–5020; identifica outra instância só pelo `/api/health` novo; nunca encerra processos de terceiros; trava em `config/instancia.lock`; registro em `config/instancia.json`.
- **Assinatura:** `NotSigned`; scripts `scripts/assinar_distribuicao.ps1` e `scripts/verificar_assinatura.ps1`. SignPath Foundation ainda não é elegível; leia `DISTRIBUICAO/ESTADO_ASSINATURA_DIGITAL.md`.
- **FFprobe/FFmpeg:** fora do pacote por licença/tamanho; ver `DISTRIBUICAO/LICENCAS/COMPONENTES_E_LICENCAS.md`.
- **Licença do código próprio:** pendente de decisão de João Victor; não crie `LICENSE` sem essa decisão.
- **GitHub:** `.github/workflows/build-windows.yml` é manual e não foi executado no GitHub; o repositório local ainda não tem `.git`/remoto.

## Padrões de código

- **Camadas:** rota fina em `app/routes` → regra em `app/services` → SQL parametrizado em `app/repositories` → validação de payload em `app/models/__init__.py`. Não coloque SQL nas rotas.
- **Erros:** use `AppError` e subclasses de `app/errors.py`; o tratador global converte para JSON/HTML. Não exponha stack trace ao usuário.
- **SQL:** sempre parâmetros `?`; nunca concatene dados do usuário em SQL. Identificadores dinâmicos (ex.: ordenação) devem vir de mapa fixo permitido.
- **Caminhos:** use `safe_rel_path`, `resolve_under_root`, `validate_project_folder` e `ensure_project_access_folder`. Nunca confie em caminho vindo do cliente.
- **Subprocessos:** lista de argumentos, `shell=False`, timeout e sem executar arquivos encontrados. O FFprobe fica em `app/services/media.py`.
- **Esquema do banco:** para mudar o esquema, crie uma nova `MIGRATION_00N` e acrescente em `MIGRATIONS`; nunca edite o SQL já aplicado da versão 1. `init_db` deve permanecer idempotente.
- **Transações:** serviços que escrevem chamam `db.commit()` ao final; em `IntegrityError`, fazem `rollback` e convertem para `ConflictError`.
- **Front-end:** JavaScript sem frameworks e sem bundler. Use `JH.api` para HTTP, `h()`/`textContent` para DOM. **Nunca use `innerHTML` com dados da API.**
- **CSP:** não introduza `style="..."` em HTML/JS, scripts inline, `eval` ou `new Function`. Estilos ficam em `app/static/css/style.css`; barras de progresso usam `<progress>` nativo. Testes de UI verificam erros de console/CSP.
- **Diálogos:** use `openDialog`/`closeDialog`/`confirmAction` de `app.js`. O foco inicial é síncrono após `showModal()`; não reintroduza foco atrasado com `setTimeout`.
- **Formatação e textos:** mensagens em português claro, sem jargão desnecessário; `textContent` e validação de tamanho em todos os campos.
- **Documentação:** ao mudar rotas, esquema, regras ou comandos, atualize os arquivos correspondentes em `docs/` e o `README.md`. Mantenha a documentação fiel ao que foi executado.

## Checklist antes de encerrar uma tarefa

- [ ] Rodei o menor teste/checagem que cobre a mudança e ele passou (ou informei o que não pude rodar).
- [ ] Não alterei banco real, arquivos externos ou configurações globais.
- [ ] Não adicionei segredos, caminhos pessoais nem artefatos ignorados pelo Git.
- [ ] A interface continua sem erros de console/CSP (quando aplicável, rode `tests/test_ui.py`).
- [ ] Documentação atualizada quando necessário.
- [ ] Se mexi no app/pacote: `scripts/testar_distribuicao.py` passou e os hashes de `DISTRIBUICAO/` e dos documentos estão coerentes com o build atual.
- [ ] Informei o que foi verificado e o que ficou pendente, sem afirmar comportamento que não observei.
