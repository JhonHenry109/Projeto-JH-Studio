# Relatório de testes

## JH Studio 1.3.0 para Windows x64

A edição com o monograma JH foi verificada no Windows 11 usando dados fictícios e perfis temporários. A comparação de integridade usa o [manifesto da edição](https://github.com/JhonHenry109/Projeto-JH-Studio/releases/download/v1.3.0/manifesto_distribuicao.json) e os [hashes publicados](CORTES.md).

| Verificação | Resultado |
|---|---|
| Regressão com pytest | 87 aprovações, nenhuma falha e um caso ignorado. O sistema não permitiu criar o link simbólico do teste |
| Marca | Vetores da abertura e da barra lateral, página de erro, favicon e sete tamanhos do ícone do Windows conferidos |
| Mídia sintética | Extração e remoção interna com áudio. Conferência dos quadros, duração, cancelamento, falha de escrita e revisão da origem |
| Corte no executável | Vídeo de seis segundos sem áudio convertido em cópia de quatro segundos. Vínculo e filtro no inventário verificados. SHA-256 da origem preservado |
| Interface de corte | Prévia e controles em 1366 × 825, 780 × 550 e 390 × 844 no Edge. A faixa estreita é um ensaio de layout no navegador |
| Pacote | 1.119 entradas comparadas com a montagem. 16 verificações aprovadas, zero falhas e quatro casos sem verificação |

A validação da distribuição incluiu inicialização, criação e persistência de dados fictícios, proteção de requisições locais, conflito de porta, segunda instância, fechamento e leitura de assinatura. O Windows retornou **NotSigned**.

Ficaram sem verificação o Windows recém-instalado, a execução com rede fisicamente desconectada, o Windows 10 com outro perfil real e a abertura visual pelo navegador padrão, que é uma alternativa antiga. A janela atual usa WebView2. As verificações não garantem compatibilidade com todos os formatos de mídia.

## Histórico

Para a versão 1.2.0, consulte [resultados legíveis por máquina](EXP-002/RESULTADO_TESTES.json), [desempenho](EXP-002/RELATORIO_DESEMPENHO.md) e [revisão final](EXP-002/RELATORIO_REVISAO_FINAL.md). A execução abaixo está preservada como histórico.

## Resumo da execução

- **Data:** 26/12/2026
- **Ambiente:** Windows, Python 3.12.10, Flask 3.1.2, pytest 8.4.2, Playwright 1.66.1 com Microsoft Edge headless (canal `msedge`), FFprobe 9.0.2.
- **Comando completo:** `.venv\Scripts\python.exe -m pytest -q --disable-warnings -rs`
- **Resultado:** **59 passed, 1 skipped** (60 testes coletados; 46,12 s na última execução completa).

```text
..................s.........................................             [100%]
SKIPPED [1] tests\test_projects.py:142: Sistema não permitiu criar link simbólico para o teste.
59 passed, 1 skipped in 46.12s
```

- **Testes de back-end/API:** 52 coletados — 51 passaram, 1 pulado.
- **Testes de interface em navegador real:** 8 coletados — 8 passaram.
- O teste pulado é `test_safe_paths_block_traversal_and_escape` (`tests/test_projects.py`): as verificações de `..`, caminho absoluto, unidade de disco, `~` e caminho vazio executam antes da parte de link simbólico, mas o Windows do ambiente não permitiu criar o symlink e o teste foi marcado como pulado nesse ponto. `tests/test_inventory.py::test_scan_skips_symlinks_and_ignored_dirs` passou: confirma que diretórios ignorados, arquivos ocultos e conteúdo fora da pasta não entram no inventário; a criação efetiva de links simbólicos para validar `skipped_links` só ocorre se o sistema permitir, o que não foi possível confirmar neste ambiente. O bloqueio por código existe em `safe_rel_path`, `resolve_under_root` e `_collect_entries`, mas a criação real de symlink/junção não foi exercitada aqui.

## Cobertura por arquivo

| Arquivo | Testes | Resultado | O que verifica |
| --- | --- | --- | --- |
| `tests/test_projects.py` | 8 | 7 passaram, 1 pulado | Criação/persistência em SQLite, validação de entradas, projeto vazio e edição, isolamento entre projetos, arquivamento lógico sem apagar arquivos, bloqueio de travessia de caminho, rejeição de unidade inteira/pasta pessoal/pastas do sistema, CRUD da API com CSRF. |
| `tests/test_scenes_scripts.py` | 10 | 10 passaram | CRUD de cenas, duração e estados, regras de validação, filtros/pesquisa/ordenação, associação de arquivos, criação/configuração de sequências, parser SRT com tempos, importação SRT/TXT/MD sem criar cenas, rejeição de formatos/conteúdo inválido, importação multipart com CSRF, progresso por cenas e cobertura temporal por união de intervalos. |
| `tests/test_inventory.py` | 8 | 8 passaram | Categorização sem hash por padrão, detecção de novo/modificado/ausente/reaparecido, hash de selecionados e apenas pendentes, inventário básico sem FFprobe, links simbólicos e diretórios ignorados, rejeição de pasta ausente e de excesso de arquivos, reinspeção de arquivo, job em background com progresso via API. |
| `tests/test_versions_checkpoints.py` | 5 | 5 passaram | Versão com arquivos/hashes e não sobrescrita de nome/data, validação e rejeição de arquivos de outro projeto, fluxo de checkpoint com snapshot/manifesto/verificação, checkpoint íntegro com todos os hashes e manifesto customizado, validação de erros/duplicatas/isolamento. |
| `tests/test_renders.py` | 3 | 3 passaram | Ciclo de renderização, inspeção FFprobe e estados manuais; validação e segurança (caminho fora da pasta); comportamento sem FFprobe (`nao_verificado`). |
| `tests/test_validation.py` | 8 | 8 passaram | Arquivo ausente, hash divergente e duplicatas; detecção de hash divergente pelo conteúdo real mesmo com mesma data/tamanho; regras de cena (lacuna, sobreposição, intervalo inválido, além do planejado, concluída sem arquivos); cena concluída com arquivo ausente não gera duplicidade indevida; checkpoint com referência ausente e integridade após remoção; FPS divergente e ausência de falso positivo; projeto vazio não verificado e projeto limpo aprovado; pasta ausente com arquivos como erro. |
| `tests/test_reports_dashboard_demo.py` | 5 | 5 passaram | Markdown/JSON/contexto a partir de dados reais, escape de HTML e próxima ação, indicadores calculados e estado vazio, dashboard com projeto ativo real, carga/validação/remoção da demonstração sem afetar outro projeto nem arquivos de `demo/`. |
| `tests/test_api.py` | 5 | 5 passaram | Cabeçalhos de segurança, health e CSRF; 404/405 e erros JSON; escape de HTML contra XSS em página; projeto ativo na sessão rejeitando arquivado e usado pelo dashboard; fluxo completo pela API e persistência após “reinício” (nova aplicação sobre o mesmo banco). |
| `tests/test_ui.py` | 8 | 8 passaram | Navegação, formulários, filtros, botões, estados vazios, mensagens de erro, responsividade 390×844, acessibilidade básica, ausência de erros JS/CSP no console, diálogos, importação SRT como referência sem auto-criação de cena, job de hash, renderização/inspeção, validação, relatórios, cópia para área de transferência, downloads e menu móvel com `Escape`. |

## Testes de interface em detalhe

Ambiente: `tests/test_ui.py` sobe um servidor Flask real em `127.0.0.1` com porta efêmera e banco SQLite temporário, carrega o projeto demonstrativo e controla o Microsoft Edge headless via Playwright. O teste é pulado automaticamente se Playwright ou Edge não estiverem disponíveis. Nenhum arquivo do banco real é usado.

Casos executados:

1. `test_dashboard_navigation_all_sections_and_no_console_errors` — dashboard com indicadores reais (4/16 cenas, 25%, 91,7%, v0.3, CP-002, 6 alertas exibidos), gráficos, atividades, navegação pelas 10 seções, barra de demonstração e ausência de erros de página/console.
2. `test_scene_filters_sort_empty_state_and_new_dialog_validation` — filtro por estado, estado vazio, limpar filtros, ordenação por código, filtro por capítulo, erros de validação no diálogo de nova cena, cobertura das sequências.
3. `test_create_project_scene_edit_status_and_delete_via_ui` — criar projeto pela interface, erro de nome vazio, abrir projeto, criar cena, alterar estado na tabela, editar, excluir com confirmação, verificar sequência remanescente.
4. `test_import_srt_view_blocks_and_use_as_reference_without_auto_scene` — importar SRT pela interface, ver 2 blocos com tempos, usar bloco como referência (formulário preenchido, sem salvar), confirmar que nenhuma cena foi criada automaticamente, excluir material.
5. `test_inventory_filters_probe_note_and_hash_job_ui` — 19 registros, nota do FFprobe, filtros de categoria e disponibilidade, seleção de arquivos, “Hashes pendentes” em background até o estado “Concluída”.
6. `test_render_dialog_error_valid_create_and_delete` — criação de registro em branco e exclusão, erro de caminho que escapa da pasta, criação com cena/caminho/duração, inspeção “Aprovado” com FFprobe, reinspeção e exclusão.
7. `test_validation_run_filter_history_and_reports_context_copy_and_download` — validação (9 verificações, 13 ocorrências, 10 erros/3 avisos), filtro de severidade, executar novamente, ver histórico, prévia de relatório em Markdown/JSON, alternar caminho local (omitido por padrão, inclusive nas evidências), downloads `.json` e `.md`, gerar contexto, copiar para a área de transferência e conferir o conteúdo.
8. `test_mobile_responsive_menu_dialog_escape_overflow_and_accessibility` — viewport 390×844 sem overflow horizontal, menu móvel com backdrop e fechamento por `Escape`, diálogo dentro da tela, `Escape` fecha, controles visíveis com rótulo acessível, botões com nome acessível, landmarks e skip link.

### Defeitos encontrados e corrigidos durante os testes

- **CSP bloqueando estilos inline:** o console do Edge acusou violações de `style-src 'self'` causadas por estilos definidos via JavaScript. Foram substituídos por classes utilitárias e elemento nativo `<progress>`, mantendo a CSP restritiva sem `unsafe-inline`.
- **Banner do FFprobe quebrando a página Arquivos:** `setFfprobeBanner` removia o elemento de texto do DOM e o próximo acesso falhava. Corrigido reanexando o texto ao banner.
- **Foco assíncrono roubando digitação:** `openDialog` agendava `focus()` com atraso, podendo mover o foco para o primeiro campo durante o preenchimento. O foco passou a ser síncrono após `showModal()`.
- **Caminho local vazando no relatório:** a evidência de uma regra de checkpoint continha o caminho absoluto da pasta mesmo com `include_paths=0`. O relatório passou a omitir esse caminho em todos os textos exportados por padrão, e o teste de UI cobre o caso.

## O que não foi testado

- Navegadores Firefox e Safari/WebKit: os testes de UI rodam somente no Microsoft Edge (Chromium) headless.
- Auditoria completa de acessibilidade (WCAG): foram feitas verificações automatizadas básicas de rótulos, nomes acessíveis, landmarks, skip link, foco/`Escape` e overflow em 390×844, não uma avaliação manual com leitor de tela.
- Arquivos de vídeo grandes (gigabytes) e inventários próximos ao limite de 20.000 arquivos: os testes usam arquivos pequenos e bancos temporários.
- Concorrência intensa de escrita, múltiplos processos do servidor e interrupção abrupta durante um job de hash.
- Comportamento real de FFprobe ausente no sistema operacional nos testes de UI (há teste de back-end simulando ausência; nos testes de UI o FFprobe estava disponível).
- Renderização automática: não existe e não foi testada, por não fazer parte desta missão.

## Observações sobre isolamento

- Todas as fixtures de teste usam `tmp_path`/`tmp_path_factory` para banco e arquivos; o banco real `instance/jh_studio.sqlite3` não é tocado pela suíte.
- O teste da demonstração cria outro projeto e confirma que a carga/remoção da demo não altera esse projeto nem remove arquivos de `demo/`.
- As capturas em `REVISAO_CHATGPT/001_JH_STUDIO_MVP/capturas/` foram geradas pelo script `scripts/capturar_telas.py` com banco temporário, sem erros de JavaScript ou CSP.

## Missão 002 — empacotamento e distribuição portátil (1.0.0)

As seções anteriores documentam a Missão 001 (59 testes). A Missão 002 acrescentou 7 testes unitários em `tests/test_desktop_support.py` e um harness de distribuição; o aplicativo e os testes anteriores foram preservados.

### Regressão final

- Comando: `.venv/Scripts/python.exe -m pytest -q --disable-warnings -rs`
- Resultado (27/12/2026 UTC): **66 passed, 1 skipped** em 67,96 s; 0 falhas. O skip continua sendo `tests/test_projects.py:142` (link simbólico não permitido no Windows). Inclui os 8 testes de UI em Edge headless.
- Evidência: `REVISAO_CHATGPT/002_JH_STUDIO_DISTRIBUICAO/resultados/resumo_testes_regressao.txt`.

### Harness da distribuição isolada

- Comando: `.venv/Scripts/python.exe scripts/testar_distribuicao.py`
- Resultado final (execução 2026-12-27T00:25:13Z): **16 aprovados, 0 falhos, 4 não verificados**. Evidências em `REVISAO_CHATGPT/002_JH_STUDIO_DISTRIBUICAO/resultados/testes_distribuicao.json`, `.txt` e `resultados/logs/01..04*.log`.
- Cobertura: integridade do ZIP/PE/hashes; ausência de dados privados/FFprobe/FFmpeg; primeira execução em pasta com espaços/acentos, `LOCALAPPDATA` temporário e `PATH=C:\Windows\System32;C:\Windows`; layout de dados; demo (16 cenas, 19 arquivos, 3 versões, 2 checkpoints, 5 renderizações); 10 páginas HTTP 200; loopback only; sem elevação; CSRF 403; pasta do sistema recusada 400; interface em Edge headless sem erros de console/CSP; segunda instância reutilizada; persistência de projeto/cena; encerramento seguro por `WM_CLOSE`; conflito de porta 5001 ocupada por serviço falso → escolha de 5002 sem encerrar terceiros; inventário/hash de 41 arquivos (64,7 MiB).
- **Não verificados (`AMB-01` a `AMB-04`)**: Windows recém-instalado/VM limpa (sem Windows Sandbox), rede fisicamente desligada, Windows 10/outro usuário real e confirmação visual do navegador dentro do harness. Os três primeiros continuam não verificados; o navegador foi coberto em teste separado.

### Navegador padrão real (versão final)

Teste separado sem `JH_STUDIO_NO_BROWSER`, com perfil temporário isolado: o shell do Windows abriu o **Brave** com `--single-argument http://127.0.0.1:5001/`; janela “Visão geral · JH Studio - Brave”; servidor pronto em 6,7 s; log de abertura `ok`; saída 0 após fechar a janela de controle. O navegador do teste foi fechado por `CloseMainWindow` e os 21 processos Brave do usuário não foram tocados. O conteúdo visual dentro do Brave não foi inspecionado. Evidência: `resultados/navegador_padrao.txt`.

### Integridade e assinatura

- `resultados/verificacao_integridade.txt`: CRC do ZIP OK (1.089 entradas), 1.089/1.089 hashes do manifesto OK, `sha256sum -c SHA256SUMS.txt` OK.
- `resultados/verificacao_assinatura.txt`: `Status Authenticode: NotSigned`, sem signatário, sem cadeia e sem timestamp. Nenhum certificado autoassinado foi usado.

### Desempenho final (harness)

- Primeira execução 5,73 s; reinício quente 1,63 s; encerramento seguro 0,23 s; conflito de portas (5000/5001 → 5002) 2,75 s.
- RAM ociosa 58,72 MB working set / 35,39 MB privada; CPU ociosa 0,00% de um núcleo; 10 páginas média 16,0 ms / máxima 38,2 ms; dashboard API 11,1 ms.
- Inventário 41 arquivos (64,7 MiB) 0,177 s; hash SHA-256 0,469 s (137,8 MiB/s). O consumo do navegador não foi medido. Faixas e método em `DISTRIBUICAO/RELATORIO_DESEMPENHO.md`.

### O que não foi testado na Missão 002

- Windows limpo/VM sem Python instalado, Windows 10, outro usuário real, tela com DPI/escala diferente e máquina com 4 GB.
- Rede fisicamente desconectada (a operação offline foi inferida do código e do único soquete em loopback).
- FFprobe real colocado em `Recursos internos\bin\ffprobe.exe` dentro do pacote.
- Instalador/desinstalador (não existe nesta versão), assinatura com certificado real, SmartScreen com arquivo baixado da internet e execução do workflow no GitHub.
- Inventário com milhares de arquivos, arquivos de vários gigabytes e o próprio executável em máquina com disco lento.

Detalhes completos: `REVISAO_CHATGPT/002_JH_STUDIO_DISTRIBUICAO/RELATORIO_IMPLEMENTACAO.md` e `DISTRIBUICAO/RELATORIO_COMPATIBILIDADE.md`.
