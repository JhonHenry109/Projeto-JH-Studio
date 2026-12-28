# Edição desktop

Esta versão abre em janela própria com Microsoft Edge WebView2 Runtime. A abertura aceita Esc. Ctrl+K localiza as seções. Fechar a janela encerra o aplicativo. Nenhuma instalação de Python é necessária. Consulte LEIA-ME.txt e o manifesto atual para os dados do pacote.

A assinatura continua ausente. Os testes no Windows 11 x64 verificaram o aplicativo e o ZIP em pasta temporária, sem Python no PATH. Os hashes da compilação são os de SHA256SUMS.txt.


---

## Histórico da distribuição original antes da mudança para WebView2

# Relatório de compatibilidade — JH Studio 1.0.0

## Resumo

A distribuição portátil foi executada a partir de uma cópia extraída do
ZIP, fora da raiz de desenvolvimento, em pasta com espaços e acentos, com
`LOCALAPPDATA` temporário, `PATH` mínimo sem Python e sem FFprobe, e sem
privilégios administrativos. Passou em todos os 16 testes da distribuição;
4 cenários não puderam ser verificados e estão declarados abaixo.

**Não foi testado em um Windows recém-instalado.** O computador usado já
tinha Python global e ferramentas de desenvolvimento; elas foram
removidas do ambiente do processo, mas continuavam instaladas no sistema.
Não havia Windows Sandbox nem máquina virtual limpa autorizada.

## Matriz de testes

| Cenário | Como foi verificado | Resultado |
|---|---|---|
| Windows 11 x64 | Windows 11 Pro 10.0.26200, Intel Core i5-3470, 4 núcleos, 15,96 GB | **Testado** |
| Windows 10 x64 | Não executado | **Não verificado** |
| Windows recém-instalado / VM limpa | Sem Windows Sandbox/VM; teste isolado na máquina atual | **Não verificado** |
| Sem Python no PATH | Processo iniciado com `PATH=C:\Windows\System32;C:\Windows`; Python do runtime é o embutido no pacote (`Recursos internos`) | **Testado (PATH mínimo)** |
| Sem `.venv` ou raiz de desenvolvimento | ZIP extraído em `...\Ambiente Isolado\Cópia Extraída com Espaços e Açúcar` e executado de lá | **Testado** |
| Sem FFprobe global | PATH mínimo sem ffprobe; `/api/health` retornou `ffprobe_disponivel: false`; inventário, cenas, versões, checkpoints, validação, relatórios e demo funcionaram | **Testado** |
| Sem privilégios administrativos | Token do processo do aplicativo consultado via API do Windows: `TokenElevation = 0`; teste também não elevado | **Testado** |
| Sem conexão à internet | Não foi fisicamente desconectada a rede do computador | **Não verificado**; o código não faz chamadas externas e o servidor só escuta em loopback |
| Caminho com espaços e acentos | Pasta extraída, `LOCALAPPDATA`, `APPDATA`, perfil, TEMP e nome do projeto com espaços/acentos (ç, ã, é) | **Testado** |
| Outro usuário real do Windows | Perfil simulado por variáveis de ambiente, sem criar conta real | **Parcial / não verificado em conta real** |
| Navegador padrão abre automaticamente | Execução sem `JH_STUDIO_NO_BROWSER`; Brave abriu com `--single-argument http://127.0.0.1:5001/` e janela “Visão geral · JH Studio - Brave”; log confirmou solicitação | **Testado em teste separado** (veja `resultados/navegador_padrao.txt`) |
| Interface no navegador | Edge headless (Playwright) contra o servidor empacotado: cenas com 16 linhas, visão geral e projetos, sem erros de console/CSP | **Testado** |
| Criação do banco e da demonstração | `%LOCALAPPDATA%\JHStudio\banco\jh_studio.sqlite3`: 16 cenas, 19 arquivos, 3 versões, 2 checkpoints, 5 renderizações; 18 arquivos demo copiados | **Testado** |
| Persistência após reiniciar | Projeto “Projeto Persistente ç” e cena “Cena persistente ç” criados pela API, WM_CLOSE, novo início: dados mantidos; demo não duplicada | **Testado** |
| Detecção de instância existente | Segunda execução do `.exe` saiu com código 0 em menos de 1 s, sem novo servidor; instância original preservada; registro/log confirmaram reutilização | **Testado** |
| Conflito de porta com serviço estranho | Porta 5000 ocupada por servidor antigo de desenvolvimento (não confundido com JH Studio); porta 5001 ocupada por serviço falso HTTP; app escolheu 5002, preservou o serviço falso e encerrou com segurança | **Testado** |
| Encerramento seguro | WM_CLOSE na janela de controle (mesmo caminho do botão Encerrar): código 0 em 0,17–0,25 s, porta liberada, registro removido, log “encerrado com segurança” | **Testado** |
| Instalação em pasta somente leitura | Não testado | **Não verificado** |
| Múltiplos monitores / DPI alto / escala 125% ou 150% | Não testado nesta missão | **Não verificado** |
| Instalador por usuário | Avaliado como viável, mas não construído (formato portátil priorizado) | **Não implementado** |

## Detalhes do ambiente isolado

- Cópia extraída do ZIP: `C:\Users\<usuario>\AppData\Local\Temp\JH Studio Testes ç ã\Ambiente Isolado\Cópia Extraída com Espaços e Açúcar\JH-Studio`
  (caminho real substituído por marcador nas evidências).
- Dados do usuário: `%LOCALAPPDATA%\JHStudio` simulado dentro do ambiente
  isolado, em pasta com acentos.
- `PATH` do processo: somente `C:\Windows\System32;C:\Windows`.
- Variáveis `PYTHONPATH`, `PYTHONHOME` e `VIRTUAL_ENV` ausentes.
- `JH_STUDIO_NO_BROWSER=1` nos testes automatizados principais; removido
  no teste separado de abertura do navegador padrão.
- O executável foi executado a partir de sua própria pasta extraída, sem
  referência à pasta do projeto.

## Observações importantes

1. **Porta 5000 ocupada.** A máquina de teste tinha uma instância antiga
   do servidor de desenvolvimento da Missão 001 (`run.py`, saúde sem o
   campo `identificador`) escutando em `127.0.0.1:5000`. Ela foi deixada
   intacta. O JH Studio 1.0 confirmou que não era uma instância
   compatível, registrou a porta ocupada e usou 5001. No teste de
   conflito, um serviço falso foi colocado em 5001 e o aplicativo usou
   5002. Isso comprova que o aplicativo não encerra nem sequestra
   processos de terceiros.
2. **Navegador padrão.** Neste computador, o shell do Windows abriu o
   Brave com perfil isolado temporário; a janela abriu com o título da
   página do JH Studio. O teste principal de interface foi feito em Edge
   headless. O conteúdo visual dentro do Brave não foi inspecionado; a
   página foi validada pelo teste principal e pelo título da janela.
3. **Rede.** Não foi desligado o adaptador de rede do computador. A
   afirmação de que o aplicativo não precisa de internet se baseia no
   código (sem bibliotecas de rede externa, sem telemetria, servidor
   Waitress em `127.0.0.1`) e na verificação de que o único soquete em
   escuta do processo era `127.0.0.1:<porta>`. Não é uma prova obtida com
   a rede fisicamente desligada.
4. **DLLs de terceiros.** O executável `JH-Studio.exe` tem versão PE
   1.0.0 e é x64. O pacote inclui Python 3.12.10, VCRUNTIME140,
   VCRUNTIME140_1, UCRT e bibliotecas do Python. Todas as DLLs de
   terceiros não levam assinatura do JH Studio.
5. **FFprobe.** Não incluído (veja `LICENCAS/COMPONENTES_E_LICENCAS.md`).
   A demonstração sem FFprobe tem 10 erros e 2 avisos; a verificação de
   FPS fica “não verificada”. Com um FFprobe licenciado colocado em
   `Recursos internos\bin\ffprobe.exe`, a inspeção de mídia volta a
   funcionar, mas esse binário não foi testado dentro do pacote nesta
   missão.

## Conclusão de compatibilidade

Declaramos compatibilidade **testada** com Windows 11 x64 na máquina de
teste, com PATH mínimo e perfil simulado em pasta com espaços e acentos.
Compatibilidade com Windows 10 x64, Windows recém-instalado, outros
usuários reais e máquinas com 4 GB de RAM é **estimada/esperada**, não
comprovada. Não há garantia para Windows 7/8, Windows ARM, Linux ou macOS.
