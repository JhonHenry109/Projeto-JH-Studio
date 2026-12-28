# Edição desktop

Esta versão abre em janela própria com Microsoft Edge WebView2 Runtime. A abertura aceita Esc. Ctrl+K localiza as seções. Fechar a janela encerra o aplicativo. Nenhuma instalação de Python é necessária. Consulte LEIA-ME.txt e o manifesto atual para os dados do pacote.

A assinatura continua ausente. Os testes no Windows 11 x64 verificaram o aplicativo e o ZIP em pasta temporária, sem Python no PATH. Os hashes da compilação são os de SHA256SUMS.txt.


---

## Histórico da distribuição original antes da mudança para WebView2

# Requisitos do sistema — JH Studio 1.0.0

Este documento separa o que foi **efetivamente testado** do que é
**estimativa** ou apenas esperado por construção. O JH Studio é uma
distribuição portátil para Windows x64; não há instalador nesta versão.

## Ambiente efetivamente testado (26/12/2026 e 27/12/2026 UTC)

| Item | Valor observado |
|---|---|
| Sistema operacional | Microsoft Windows 11 Pro, versão 10.0.26200, 64 bits |
| Processador | Intel Core i5-3470 @ 3.20 GHz, 4 núcleos físicos, 4 lógicos |
| Memória total da máquina | 15,96 GB (7,47 GB livres no início dos testes) |
| Execução do aplicativo | Sem elevação administrativa (`TokenElevation = 0`) |
| Rede | Servidor restrito a `127.0.0.1`; sem chamadas externas de rede no código |
| Python no PATH do teste | Ausente (`PATH` mínimo: `C:\Windows\System32;C:\Windows`) |
| FFprobe no PATH do teste | Ausente; aplicativo funciona sem ele |
| Navegador para abertura automática | O shell do Windows abriu o Brave em perfil temporário isolado, com a janela “Visão geral · JH Studio - Brave” |
| Interface validada em navegador | Microsoft Edge headless (Playwright) contra o servidor empacotado, sem erros de console/CSP |
| Caminhos testados | Pasta extraída e `LOCALAPPDATA` com espaços e acentos |

O computador de teste possui Python instalado globalmente fora do PATH do
aplicativo. Portanto, a independência foi testada por PATH mínimo e runtime
embutido no pacote, **não** em um Windows recém-instalado sem Python.
Windows Sandbox não estava disponível. Veja `RELATORIO_COMPATIBILIDADE.md`.

## Requisitos estimados (não comprovados em hardware limpo)

- **Sistema:** Windows 10 x64 (22H2 ou posterior) ou Windows 11 x64.
  Não foi possível executar em Windows 10 nesta missão. O Python 3.12
  embutido não suporta Windows 7/8; não declaramos compatibilidade com eles.
- **Processador:** x64 com 2 núcleos ou mais (estimativa). O teste usou
  4 núcleos de geração antiga (Intel Core i5-3470).
- **Memória:** 4 GB de RAM no total para o sistema e o navegador
  (estimativa). O processo do JH Studio mediu cerca de **58,6 a 59,0 MB**
  de working set em repouso; o consumo do navegador não foi medido e é
  adicional. Em máquinas com 4 GB, use um navegador com poucas abas.
- **Disco:** aproximadamente **150 MB livres** no total (estimativa):
  ZIP de 15,0 MB, pasta extraída de 32,3 MiB e dados do usuário
  (demonstração e banco pequenos). Projetos com vídeos grandes ocupam
  espaço conforme os arquivos do usuário; o JH Studio não os copia.
- **Tela:** 1366 × 900 foi usada nos testes de interface; o layout
  responsivo foi capturado até 390 × 844 na Missão 001. A janela de
  controle mede 540 × 460 pixels na área de cliente e ajusta a altura
  ao conteúdo (cerca de 564 × 524 pixels externos, incluindo a barra de
  título, na captura de 100% de escala).
- **Navegador:** navegador atualizado com HTML5, CSS e JavaScript.
  A abertura automática usa o navegador padrão do Windows por meio do
  shell do sistema (`os.startfile`). Não é possível garantir um navegador
  específico, pois cada usuário tem o seu.
- **Privilégios:** nenhum privilégio administrativo é necessário.
- **Internet:** não é necessária para executar. A abertura de links
  externos não faz parte do fluxo do aplicativo.
- **FFprobe:** opcional. Sem ele, a leitura de metadados de mídia fica
  “não verificada” e a demonstração mostra 12 ocorrências em vez de 13
  (a verificação de FPS não é executada).

## O que não é necessário instalar

Python, Flask, SQLite, FFmpeg, FFprobe, Visual Studio Code, Git, Pytest,
Playwright, ambientes virtuais ou dependências via `pip`. Todos os
componentes de execução necessários estão em `Recursos internos/`; o
runtime C/C++ da Microsoft (UCRT/VCRUNTIME) está incluído na pasta.

## Observações sobre o ambiente de teste

A porta 5000 estava ocupada, na máquina de teste, por uma instância antiga
do servidor de desenvolvimento da Missão 001. O aplicativo empacotado não
a confundiu com uma instância compatível e escolheu a porta 5001. O teste
de conflito ocupou também a porta 5001 com um serviço falso que não era o
JH Studio; o aplicativo escolheu a porta 5002 e preservou o serviço falso.
Nenhum processo de terceiros foi encerrado.
