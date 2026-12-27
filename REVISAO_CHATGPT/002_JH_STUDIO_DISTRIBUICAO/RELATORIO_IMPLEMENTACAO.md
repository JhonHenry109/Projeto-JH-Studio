# Relatório de implementação — Missão 002

## 1. Identificação

- **Missão:** 002 — distribuição portátil profissional para Windows x64.
- **Produto:** JH Studio 1.0.0 (rótulo v1.0), Windows x64.
- **Raiz:** `C:\Projetos Programacao\JH-Studio`.
- **Modelo que executou:** Buffy/Freebuff (IA), a partir da especificação
  da Missão 002 fornecida por João Victor. A direção, os requisitos, a
  marca e a avaliação final são de João Victor.
- **Data local da entrega:** 26/12/2026 (madrugada de 27/12/2026 em UTC).
- **Estado:** entregue e testado localmente no escopo possível; existem
  limitações e pendências declaradas na seção 10.

Esta missão preservou o aplicativo da Missão 001. Não houve reconstrução
da interface nem mudança de rotas, regras de negócio ou esquema do banco.
O foco foi empacotar, iniciar com segurança, isolar dados, testar e
documentar.

## 2. Resultado final da distribuição

Build final compilado em **2026-12-27T00:23:43Z** (`data_compilacao_utc`
do manifesto). Executável testado pelo harness em **2026-12-27T00:25:13Z**.

| Artefato | Tamanho | SHA-256 |
| --- | --- | --- |
| `DISTRIBUICAO/JH-Studio-v1.0-Windows-x64.zip` | 15.731.487 bytes (15,0 MiB) | `ab5930c999343256833e9df7b8bb964cab60933ce2e321ad094f61852625663c` |
| `DISTRIBUICAO/JH-Studio/JH-Studio.exe` | 4.386.446 bytes (4,2 MiB) | `980aa2531e40807eb7555757b9514744555cca7b6b6257a6c6e242f116dc6884` |
| `DISTRIBUICAO/JH-Studio/` | 33.904.237 bytes (32,3 MiB), 1.089 arquivos | conferido por arquivo no manifesto (1.089/1.089 OK) |
| `DISTRIBUICAO/manifesto_distribuicao.json` | 222 KB | `9d664987599f4dd02c48b11ee5a919af4ccd82326856e462e375cfe71c3d02ef` |

- Versão PE do executável: FileVersion/ProductVersion `1.0.0`;
  ProductName `JH Studio`; OriginalFilename `JH-Studio.exe`.
- Assinatura Authenticode: **`NotSigned`**.
- ZIP com 1.089 entradas; CRC de todas as entradas verificado (`testzip`
  retornou `None`).
- `SHA256SUMS.txt` contém o ZIP, o executável e o manifesto; foi gravado
  com LF e validado com `sha256sum -c` a partir de `DISTRIBUICAO/`
  (`resultados/verificacao_integridade.txt`).
- Os arquivos do aplicativo não contêm banco pessoal, `.venv`, caches,
  segredos, FFmpeg/FFprobe nem caminhos privados do usuário.

O build **não é reproduzível byte a byte**: a data/hora UTC entra nos
textos e cada rebuild muda o ZIP (e o exe quando o PyInstaller roda). Os
hashes acima valem para este build local; se algo for recompilado, os
documentos que citam hashes precisam ser atualizados e os testes
repetidos.

## 3. O que foi feito no aplicativo (preservando a Missão 001)

- `app/__init__.py`: `APP_VERSION = "1.0.0"`, `APP_IDENTIFIER = "jh-studio"`,
  suporte a `JH_STUDIO_DATA_DIR` (dados do usuário fora da pasta do
  executável), `JH_STUDIO_DEMO_DIR` (demo editável) e detecção de
  `ffprobe.exe` em `bin/` ao lado dos recursos.
- `app/routes/api_common.py`: `/api/health` passou a retornar
  `identificador: "jh-studio"`, `api: 1`, `versao: "1.0.0"`, `schema: 1`
  e `ffprobe_disponivel`, além dos campos já existentes. A identidade só é
  aceita quando esses campos confirmam o novo JH Studio.
- `app/services/demo_service.py`: raiz da demonstração configurável por
  `DEMO_FILES_DIR`; constante `DEMO_ROOT` preservada.
- `app/services/media.py`: resolução robusta do FFprobe (absoluto,
  relativo ou embutido).
- `app/desktop_support.py` (novo): resolução de dados/layout, consulta de
  saúde, verificação de identidade, registro de instância, sondagem de
  portas em paralelo, trava de instância e abertura do navegador.
- `run.py` e `iniciar.bat`: no modo de desenvolvimento, abrem o navegador
  padrão depois que o `/api/health` fica pronto; `JH_STUDIO_NO_BROWSER=1`
  desativa. O comportamento principal da Missão 001 continua igual.
- Esquema do banco, 15 tabelas, 11 regras de validação, 9 verificações,
  páginas, rotas, relatórios e demo não mudaram de regra. A interface
  visual permaneceu a mesma (inclusive o rótulo “MVP 001” na barra
  lateral).

## 4. Empacotamento e execução

- **Ferramenta:** PyInstaller 6.16.0, formato one-folder (prioritário na
  missão), sem console, com metadados PE 1.0.0 e ícone próprio.
- **Conteúdo embutido:** Python 3.12.10, Flask 3.1.2, Werkzeug, Jinja2,
  MarkupSafe, itsdangerous, click, blinker, colorama, Waitress 3.0.2,
  SQLite 3, Tcl/Tk 8.6 (Tkinter), bibliotecas nativas do Python
  (OpenSSL, libffi, Expat, zlib, bzip2, liblzma, mpdecimal) e
  UCRT/VCRUNTIME da Microsoft; templates, estáticos, ícones e a
  demonstração.
- **Fora do pacote:** FFmpeg/FFprobe (decisão de licença/tamanho; veja a
  seção 8), Pillow, pytest, Playwright, PyInstaller como ferramenta,
  `.venv`, banco pessoal, caches e credenciais.
- **Pasta de runtime:** `Recursos internos/`; o `JH-Studio.exe` de entrada
  é um carregador e depende dessa pasta.
- **Scripts:** `packaging/jh_studio_launcher.py` (entrypoint),
  `packaging/JH-Studio.spec`, `packaging/version_info.txt`,
  `packaging/assets/jh_studio.ico|png`, `scripts/gerar_icone.py`.
- **Especificação local do usuário final:** `packaging/extras/LEIA-ME.txt`,
  copiado para `DISTRIBUICAO/LEIA-ME.txt` e embutido no ZIP em
  `JH-Studio/LEIA-ME.txt`.

## 5. Inicialização, janela de controle e encerramento

Implementado em `packaging/jh_studio_launcher.py` e
`app/desktop_support.py`:

1. Na primeira execução, cria a separação de dados em
   `%LOCALAPPDATA%\JHStudio`: `banco/`, `config/`, `logs/`, `demo/`,
   `temp/`. `tempfile.tempdir` do processo aponta para `temp/`.
2. Cria o banco novo (esquema 1) se não existir. Se o banco é novo/vazio
   e ainda não há o marcador `config/demo_inicial.json`, copia os 18
   arquivos fictícios para `demo/projeto_demonstracao` e carrega a
   demonstração. O marcador impede carregar a demo de novo em reinícios
   ou recriar dados que o usuário apagou. Um banco existente nunca é
   sobrescrito.
3. Sonda portas de 5000 a 5020. Para cada porta ocupada, consulta
   `/api/health` com timeout curto: só considera “instância existente” se
   `aplicacao`, `identificador: "jh-studio"` e `status` confirmarem a
   identidade. Um servidor antigo (ex.: `run.py` com saúde 0.1.0 sem
   `identificador`) ou outro serviço é ignorado, nunca encerrado.
4. Se confirma instância existente, abre o navegador nela (salvo
   `JH_STUDIO_NO_BROWSER=1`), registra no log e sai com código 0, sem
   iniciar outro servidor.
5. Caso contrário, adquire a trava em `config/instancia.lock` (trava de
   arquivo do Windows), inicia Waitress com 4 threads em `127.0.0.1` e,
   em paralelo, faz polling em `/api/health` até ficar pronto (limite de
   20 s; sem espera fixa). Só abre o navegador padrão depois que a saúde
   responde e o registro `config/instancia.json` é gravado.
6. A janela Tkinter mostra estado, endereço local, botão “Abrir
   aplicativo” e botão “Encerrar aplicativo”. A altura se ajusta ao
   conteúdo para não cortar textos longos ou mensagens de erro.
7. Encerramento pelo botão, pelo X ou por `WM_CLOSE`: para o servidor
   (`server.close()`), aguarda a thread, remove o registro, libera a
   trava e sai com código 0. O log registra “encerrado com segurança”.
8. Logs rotativos em `logs/jh_studio.log`; o registro de instância tem
   porta, PID, versão, horário e identidade.
9. `JH_STUDIO_NO_BROWSER=1` desativa só a abertura do navegador; é usado
   nos testes para não abrir janelas reais e a janela de controle informa
   “Abertura automática do navegador desativada.”

### Evidências de inicialização (execução final)

- Primeira execução: **5,73 s** (faixa em execuções válidas: 4,71–8,53 s).
- Reinício quente: **1,63 s** (1,61–1,63 s).
- Conflito de portas (5000 e 5001 ocupadas): **2,75 s** para ficar pronto
  na porta 5002 (2,75–3,50 s), preservando o serviço falso da porta 5001.
- Encerramento por `WM_CLOSE`: **0,23 s** (0,19–0,27 s), código 0, porta
  liberada e registro removido.
- Navegador padrão real (teste separado, versão final): Brave abriu com
  `--single-argument http://127.0.0.1:5001/` e janela “Visão geral · JH
  Studio - Brave”; servidor pronto em 6,7 s; log “Abertura do navegador
  padrão solicitada: ok.”; código de saída 0 após fechar a janela de
  controle (`resultados/navegador_padrao.txt`).
- Interface instalada (Edge headless/Playwright): cenas com 16 linhas,
  visão geral e projetos, sem erros de console/CSP; 4,23 s no teste final.

## 6. Dados do usuário e privacidade

Layout em `%LOCALAPPDATA%\JHStudio`:

```text
%LOCALAPPDATA%\JHStudio\
├── banco\jh_studio.sqlite3
├── config\secret_key
├── config\demo_inicial.json
├── config\instancia.lock
├── config\instancia.json
├── logs\jh_studio.log
├── demo\projeto_demonstracao\   (18 arquivos fictícios)
└── temp\
```

- Nenhum dado do usuário é gravado na pasta do executável.
- O banco real de desenvolvimento em `instance/` não foi incluído nem
  tocado pela distribuição.
- O segredo de sessão é gerado localmente em `config/secret_key`; não há
  segredo empacotado.
- O pacote não contém caminhos privados da máquina de João, nome de
  usuário, credenciais ou banco pessoal. O harness verifica isso no
  inventário do ZIP (41 itens, incluindo tamanho/hashes e ausência de
  `instance/`, `*.sqlite3` pessoal, `.venv`, `ffprobe.exe`, `ffmpeg.exe`).
- A demonstração só é carregada na primeira execução de banco vazio; os
  testes confirmaram que reiniciar não duplica cenas nem recarrega demo.

## 7. Segurança, isolamento e integridade

- Servidor Waitress em `127.0.0.1`, 4 threads; a verificação confirmou
  que o único soquete em escuta do processo é loopback na porta escolhida.
- Execução sem elevação: `TokenElevation = 0` verificado no processo do
  aplicativo; o harness também não é elevado.
- CSRF: escrita sem `X-CSRF-Token` retorna 403; escrita em pasta do
  sistema retorna 400 (validação de caminho preservada).
- O aplicativo não encerra nem sequestra processos de terceiros. Em
  conflito, ignora a porta ocupada; no teste, o serviço falso continuou
  respondendo depois do teste.
- Não há chamadas de rede externas no código do aplicativo; a única
  resposta de rede é o servidor local. A abertura do navegador é delegada
  ao shell do Windows.
- `sha256sum -c` e a conferência dos 1.089 arquivos do manifesto
  confirmam integridade após o build.
- O instalador de teste do harness usou `LOCALAPPDATA`, `APPDATA`,
  `USERPROFILE` e `TEMP` temporários e `PATH=C:\Windows\System32;C:\Windows`,
  sem `PYTHONPATH`/`PYTHONHOME`/`VIRTUAL_ENV`; a cópia foi extraída para
  pasta com espaços e acentos.

## 8. Licenças e decisão sobre FFmpeg/FFprobe

- `DISTRIBUICAO/LICENCAS/` contém os textos/avisos dos componentes
  incluídos: Flask, Werkzeug, Jinja2, MarkupSafe, itsdangerous, click,
  blinker, colorama, Waitress, PyInstaller, Python, Tcl/Tk, bzip2, XZ,
  mpdecimal, SQLite e notas Microsoft (UCRT/VCRUNTIME), além de
  `COMPONENTES_E_LICENCAS.md`.
- **FFprobe/FFmpeg não foram incluídos.** O binário local avaliado (Gyan
  9.0.2-full) é GPLv3 com muitas bibliotecas estáticas e sem pacote de
  fonte correspondente exato disponível; além disso tem cerca de 218 MB.
  Redistribuir esse binário no ZIP exigiria cumprir obrigações GPL
  adicionais e aumentaria muito o pacote. O aplicativo continua
  funcional sem ele; um usuário avançado pode colocar um `ffprobe.exe`
  licenciado em `Recursos internos\bin\ffprobe.exe`. Esse caminho embutido
  não foi testado com um binário real dentro do pacote nesta missão.
- Sem FFprobe, a demo tem 10 erros e 2 avisos (12 ocorrências) e a
  verificação de FPS fica “não verificada”; com FFprobe seriam 10 erros e
  3 avisos (13 ocorrências).
- **Licença do código próprio do JH Studio:** não definida. Nenhum
  `LICENSE` próprio foi criado; a decisão é de João Victor. Não há
  repositório Git inicializado, commit ou push.

## 9. Assinatura digital, SmartScreen e SignPath Foundation

- Estado: **não assinado**. O script `scripts/verificar_assinatura.ps1`
  retornou `Status Authenticode: NotSigned`, sem signatário, sem cadeia e
  sem timestamp (`resultados/verificacao_assinatura.txt`).
- Nenhuma conta foi criada, nenhum certificado foi comprado/baixado e
  nenhum certificado autoassinado foi usado na distribuição. Nenhum
  `signtool.exe` foi instalado (não havia Windows SDK).
- `scripts/assinar_distribuicao.ps1` e `scripts/verificar_assinatura.ps1`
  foram criados e passaram por validação sintática do parser PowerShell;
  não foram executados com certificado real.
- **SmartScreen:** não foi possível observar o aviso real de reputação
  porque o ZIP foi gerado localmente e não foi baixado da internet; o
  arquivo não tem histórico de reputação. Por ser não assinado, é
  esperado que o Windows/SmartScreen possa exibir aviso ao baixar ou
  executar de outra origem. Isso não foi simulado e não foi declarado
  como confiável.
- **SignPath Foundation:** analisada como opção gratuita legítima, mas o
  projeto **ainda não é elegível** no estado atual: falta licença OSI
  própria, repositório público no GitHub, release e workflow executado,
  além de política de assinatura/desinstalador definidos. Leia
  `DISTRIBUICAO/ESTADO_ASSINATURA_DIGITAL.md` para a análise e as fontes
  oficiais.

## 10. Testes e evidências

### 10.1 Regressão do projeto

Comando: `.venv/Scripts/python.exe -m pytest -q --disable-warnings -rs`

- Resultado final: **66 passed, 1 skipped** em 67,96 s (execução
  2026-12-27T00:28:44Z; inclui 8 testes de UI em Edge headless e 7 testes
  novos de `tests/test_desktop_support.py`).
- O skip é `tests/test_projects.py:142`, criação de link simbólico não
  permitida pelo Windows do ambiente; é o mesmo tipo de skip já
  documentado na Missão 001.
- Evidência: `resultados/resumo_testes_regressao.txt`.

### 10.2 Harness da distribuição

Comando: `.venv/Scripts/python.exe scripts/testar_distribuicao.py`

- Resultado final: **16 aprovados, 0 falhos, 4 não verificados**
  (execução 2026-12-27T00:25:13Z).
- Evidências: `resultados/testes_distribuicao.json`,
  `resultados/testes_distribuicao.txt`, `resultados/logs/01..04*.log`.
- Aprovados cobrem: integridade do ZIP/PE/hash, ausência de dados
  privados/FFprobe, primeira execução isolada, layout de dados, demo
  (16 cenas/19 arquivos/3 versões/2 checkpoints/5 renderizações), 10
  páginas 200, loopback only, sem elevação, CSRF 403, pasta do sistema
  400, interface Edge headless, instância existente, persistência de
  projeto/cena, encerramento seguro, conflito de porta 5001→5002 e
  inventário/hash de 41 arquivos.
- Não verificados no harness (`AMB-01` a `AMB-04`): Windows recém-
  instalado/VM limpa (sem Windows Sandbox), rede fisicamente desligada,
  Windows 10/outro usuário real e confirmação visual do navegador dentro
  do próprio harness. A abertura real do navegador foi coberta no teste
  separado da seção 10.3; os outros três continuam não verificados.

### 10.3 Navegador padrão real

Teste separado com a versão final, sem `JH_STUDIO_NO_BROWSER`, perfil
temporário isolado: Brave abriu com a URL local, título “Visão geral · JH
Studio - Brave”, log de sucesso, saída 0; o navegador de teste foi
fechado por `CloseMainWindow` e os processos Brave do usuário não foram
tocados. Evidência: `resultados/navegador_padrao.txt`.

### 10.4 Integridade, assinatura e captura real

- `resultados/verificacao_integridade.txt`: CRC do ZIP OK (1.089
  entradas), 1.089/1.089 hashes do manifesto OK, `sha256sum -c` OK.
- `resultados/verificacao_assinatura.txt`: `NotSigned`.
- `capturas/janela_controle.png`: captura real da janela do executável
  final, via `PrintWindow` (sem capturar a área de trabalho). Mostra o
  estado com `JH_STUDIO_NO_BROWSER=1` (“Abertura automática do navegador
  desativada.”); no uso normal a linha é “O navegador padrão foi aberto
  automaticamente.”, conforme o teste da seção 10.3.
- `build/` (ignorado pelo Git) contém os scripts temporários
  `control_window_capture.py`, `browser_check.py` e afins usados nestas
  evidências, além dos logs do PyInstaller.

### 10.5 Desempenho final (harness)

| Métrica | Valor |
| --- | --- |
| Primeira execução / reinício quente | 5,73 s / 1,63 s |
| Encerramento seguro | 0,23 s |
| RAM ociosa (working set / privada) | 58,72 MB / 35,39 MB |
| RAM após inventário/hash (working set) | 58,82 MB |
| CPU ociosa | 0,00% de um núcleo |
| 10 páginas — média / máxima | 16,0 ms / 38,2 ms |
| `/api/dashboard` — média | 11,1 ms |
| Inventário 41 arquivos (64,7 MiB) | 0,177 s |
| Hash SHA-256 dos mesmos 41 arquivos | 0,469 s (137,8 MiB/s) |

Faixas entre execuções válidas e método estão em
`DISTRIBUICAO/RELATORIO_DESEMPENHO.md`. O consumo do navegador não foi
medido.

## 11. Defeitos encontrados e corrigidos durante a missão

1. **Janela de controle cortava botões e rodapé.** A primeira captura real
   mostrou a janela com altura curta. A altura foi aumentada (540×460;
   área de cliente) e passou a se ajustar ao conteúdo com
   `winfo_reqheight()`; a captura final mostra título, status, endereço,
   dois botões e rodapé completos.
2. **Texto incorreto no modo de teste.** Com `JH_STUDIO_NO_BROWSER=1`, a
   janela dizia que o navegador tinha sido aberto. O estado do navegador
   (`ok`/`failed`/`disabled`) passou a ir no evento de “pronto” e a janela
   mostra a mensagem correspondente.
3. **`SHA256SUMS.txt` com CRLF.** O `sha256sum -c` no Git Bash falhava
   por `\r`. O build passou a gravar o arquivo com LF e o hash foi
   revalidado. Um efeito colateral é que a correção motivou um novo build
   e a atualização dos hashes.
4. **Tempo do navegador não incluído no harness principal.** O harness
   usa `JH_STUDIO_NO_BROWSER=1` para não abrir janelas; foi criado um
   teste separado real do navegador padrão, repetido na versão final.

## 12. Limitações e o que não foi verificado

- Sem Windows Sandbox/VM limpa: não foi provado que o app roda em Windows
  sem Python instalado; foi provado que roda com PATH mínimo sem Python,
  usando o runtime embutido, na máquina atual (Windows 11 Pro
  10.0.26200 x64). O Python global continua instalado na máquina.
- Windows 10 x64, outro usuário real do Windows, máquina com 4 GB de RAM
  e tela com DPI/escala diferente não foram testados.
- A rede não foi fisicamente desligada; a afirmação de operação offline
  se baseia no código (sem chamadas externas) e na verificação de que o
  processo só escuta em `127.0.0.1`.
- O harness principal não confirma visualmente o navegador; isso foi
  feito no teste separado com Brave. O conteúdo visual dentro do Brave
  não foi inspecionado; a interface foi validada em Edge headless.
- A distribuição é **não assinada**; não há instalador/desinstalador nem
  release público/GitHub. O workflow do GitHub Actions foi criado, mas
  não executado.
- FFprobe não está incluído; a inspeção de metadados de mídia fica
  limitada sem um binário colocado pelo usuário. O caminho
  `Recursos internos\bin\ffprobe.exe` não foi testado com FFprobe real
  dentro do pacote.
- A licença do código próprio continua pendente.
- O consumo de RAM/CPU do navegador não foi medido; o inventário de
  desempenho cobre um arquivo de 64 MiB e 41 arquivos no total, não
  milhares de arquivos nem arquivos de vários gigabytes.

## 13. Arquivos principais criados ou alterados

**Aplicativo e suporte**

- `app/__init__.py`, `app/desktop_support.py` (novo),
  `app/routes/api_common.py`, `app/services/demo_service.py`,
  `app/services/media.py`, `run.py`, `iniciar.bat`.

**Empacotamento e build**

- `packaging/jh_studio_launcher.py` (novo),
  `packaging/JH-Studio.spec` (novo),
  `packaging/version_info.txt` (novo),
  `packaging/assets/jh_studio.ico` e `.png` (novos),
  `scripts/gerar_icone.py` (novo),
  `scripts/build_distribuicao.py` (novo),
  `scripts/testar_distribuicao.py` (novo),
  `scripts/assinar_distribuicao.ps1` (novo),
  `scripts/verificar_assinatura.ps1` (novo),
  `packaging/extras/LEIA-ME.txt` (novo),
  `packaging/licenses/*` (novos; copiados para `DISTRIBUICAO/LICENCAS/`),
  `requirements.txt` (Flask + Waitress fixados),
  `requirements-build.txt` (novo), `.gitignore` (`build/`),
  `.github/workflows/build-windows.yml` (novo, não executado no GitHub).

**Testes**

- `tests/test_desktop_support.py` (novo, 7 testes).

**Documentação**

- `DISTRIBUICAO/LEIA-ME.txt`, `LICENCAS/`, `REQUISITOS_DO_SISTEMA.md`,
  `RELATORIO_COMPATIBILIDADE.md`, `RELATORIO_DESEMPENHO.md`,
  `NOTAS_DA_VERSAO.md`, `ESTADO_ASSINATURA_DIGITAL.md`,
  `CAPTURAS/` (13 capturas da interface + captura da janela de controle
  do executável), `SHA256SUMS.txt`, `manifesto_distribuicao.json`,
  `INFORMACOES_DA_VERSAO.txt` — gerados nesta missão.
- `docs/BUILD_E_DISTRIBUICAO.md` (novo); README, AGENTS e docs do projeto
  atualizados com a distribuição 1.0.0 (histórico da Missão 001
  preservado).
- `REVISAO_CHATGPT/002_JH_STUDIO_DISTRIBUICAO/`: este relatório,
  `MATERIAIS_PORTFOLIO.md`, `resultados/*`, `capturas/janela_controle.png`.

## 14. Pendências para João Victor

1. Revisar esta entrega e o conteúdo do app; registrar a avaliação.
2. Decidir a licença do código próprio e criar o `LICENSE`.
3. Criar o repositório público no GitHub, enviar o código e rodar o
   workflow manual; só então avaliar a elegibilidade SignPath Foundation.
4. Após revisão, publicar o release `v1.0` e atualizar o portfólio com
   `MATERIAIS_PORTFOLIO.md`, sem anunciar recursos não implementados.
5. Se quiser cobertura maior de compatibilidade, testar em VM limpa,
   Windows 10 e conta de usuário sem Python.
