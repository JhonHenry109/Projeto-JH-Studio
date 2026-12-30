# Registro da participação da IA

## Edição 1.3.0

João Victor definiu a edição rápida de cenas e a direção do novo símbolo JH. O Codex implementou o corte, os testes e o monograma vetorial. O sinal de reprodução ocupa o espaço interno do J. A diagonal do J reaparece como um corte entre as partes da barra do H. A geometria em `scripts/gerar_icone.py` gera o ícone de janela e do executável, o favicon e a marca da interface. As capturas de divulgação usam a demonstração e um vídeo sintético com a própria marca.

## Edição 1.2.0 em 29/12/2026

João Victor definiu finalidade, escopo, requisitos e limites de publicação. Codex (GPT-6) executou a análise, a proposta visual, a implementação, os testes locais, a documentação e a montagem. A segunda revisão usou o mesmo modelo. A avaliação artística e a decisão de publicar permanecem humanas. Consulte a [matriz do EXP-002](EXP-002/MATRIZ_REQUISITOS.md).

## Histórico da primeira missão

## Identificação

- **Missão:** 001 — JH Studio (MVP).
- **Data da execução:** 26/12/2026.
- **Solicitante:** João Victor.
- **Modelo indicado na missão:** GPT-6 Luna.
- **Ambiente de execução:** agente de programação Freebuff, com acesso ao terminal e aos arquivos da pasta do projeto em `C:\Projetos Programação\JH-Studio`.
- **Participação de João nesta execução:** definição da missão e das restrições; nenhum código, teste ou documento foi escrito manualmente por João até a entrega.
- **Participação de outros agentes:** não houve outra execução além do agente Freebuff nesta missão. O texto da Missão 001 é a especificação recebida.

## O que a IA fez

A IA executou a missão de ponta a ponta:

1. conferiu o ambiente (Python 3.12.10, FFmpeg/FFprobe 9.0.2, Git 2.56.0, Microsoft Edge) e criou o ambiente virtual `.venv` do projeto;
2. implementou o back-end Flask com SQLite: fábrica da aplicação, segurança, validação de caminhos, modelos, repositórios, serviços, rotas de páginas e API;
3. implementou o esquema SQLite versão 1 com 15 tabelas, chaves estrangeiras, restrições, índices e migração idempotente;
4. implementou os módulos: projetos, cenas e sequências, importação de SRT/TXT/MD, inventário com FFprobe e hash SHA-256 em segundo plano, versões, checkpoints com verificação, renderizações com inspeção técnica, motor de validação determinístico, dashboard, relatórios Markdown/JSON e “GERAR CONTEXTO PARA IA”;
5. implementou a interface completa (10 telas) em HTML/Jinja2, CSS próprio e JavaScript sem frameworks, com tema grafite, navegação lateral, responsividade, `<dialog>` nativo, toasts, estados de carregamento/erro/vazio/sucesso, acessibilidade básica e CSP restritiva;
6. gerou os assets fictícios pequenos em `demo/projeto_demonstracao/` com FFmpeg e implementou a carga/remoção isolada do projeto demonstrativo;
7. escreveu 60 testes Pytest (52 de back-end/API e 8 de interface em navegador real com Edge headless);
8. executou os testes, encontrou e corrigiu defeitos (listados abaixo), e registrou os resultados reais;
9. gerou 13 capturas reais da interface com um banco temporário;
10. escreveu a documentação técnica e educacional e os scripts de instalação/execução no Windows.

Arquivos e pastas criados pela IA (todos dentro da raiz do projeto):

- `app/` (código da aplicação);
- `tests/` (testes);
- `scripts/` (`gerar_assets_demo.py`, `init_db.py`, `seed_demo.py`, `capturar_telas.py`);
- `demo/projeto_demonstracao/` (18 arquivos fictícios existentes);
- `docs/` (documentação);
- `REVISAO_CHATGPT/001_JH_STUDIO_MVP/` (capturas e relatório de implementação);
- `requirements.txt`, `requirements-dev.txt`, `run.py`, `setup.bat`, `iniciar.bat`, `.gitignore`, `README.md`, `AGENTS.md`.

## Decisões técnicas tomadas pela IA

- SQLite com `sqlite3` puro, sem ORM, para manter o código legível e educativo.
- `schema_migrations` desde a primeira versão para permitir evoluir o banco.
- Hash SHA-256 sob demanda, em blocos de 1 MiB, sem calcular todos os arquivos no escaneamento inicial.
- Comparação de hash sempre pelo conteúdo real (sem atalho por data/tamanho).
- Sequências (capítulos) só avaliam lacunas/sobreposições quando configuradas com cobertura contínua; novos capítulos nascem com cobertura desligada.
- Checkpoint como snapshot + manifesto + hashes, sem cópia automática de arquivos e sem restauração destrutiva.
- Renderização apenas como registro manual + inspeção do arquivo de saída com FFprobe; nenhum motor de render próprio.
- Relatórios gerados localmente; caminho absoluto da pasta omitido por padrão, inclusive em evidências de validação.
- CSP restritiva (`style-src 'self'`, `script-src 'self'`) sem `unsafe-inline`/`unsafe-eval`; por isso, barras de progresso usam `<progress>` nativo e não há estilos inline no HTML/JS.
- Playwright instalado apenas como dependência de desenvolvimento, usando o Edge já instalado (sem baixar navegador).
- Nenhum serviço externo, API paga ou publicação foi usado. Nenhum arquivo do Projeto 45 ou de pastas pessoais foi acessado. Nenhum projeto externo foi modificado.

## Correções feitas durante a verificação da IA

- **CSP e estilos inline:** o console do navegador acusou violações de `style-src 'self'` causadas por estilos aplicados via JavaScript. Foram substituídos por classes utilitárias e `<progress>` nativo.
- **Banner do FFprobe:** o texto do banner era removido do DOM e a página de Arquivos falhava ao atualizar o estado. O texto passou a ser reanexado.
- **Foco de diálogo:** `openDialog` agendava `focus()` com `setTimeout`, podendo roubar o foco durante a digitação. O foco passou a ser síncrono após `showModal()`.
- **Caminho local no relatório:** a evidência de checkpoint exportada continha o caminho absoluto da pasta mesmo com `include_paths=0`. Foi adicionada remoção desse caminho nos textos exportados por padrão, coberta por teste de UI.
- **Testes de interface:** foram ajustados seletores e esperas para o comportamento real da interface (por exemplo, transição do menu móvel) sem mascarar defeitos.

## O que a IA não fez

- Não inicializou repositório Git remoto, não fez commit e não publicou nada.
- Não acessou o Projeto 45, o portfólio existente ou outras pastas pessoais.
- Não contratou serviços, não comprou APIs e não gastou dinheiro.
- Não implementou renderização automática, backup automático de arquivos, restauração destrutiva, autenticação de usuários, suporte a FPS fracionário/timecode por quadro ou integração real com modelos de linguagem.
- Não executou testes em Firefox/Safari nem auditoria completa de acessibilidade (ver [RELATORIO_DE_TESTES.md](RELATORIO_DE_TESTES.md)).

## O que ainda depende de João

1. Ler o relatório de implementação e conferir as decisões técnicas.
2. Avaliar a interface e o projeto demonstrativo.
3. Fazer os exercícios do [GUIA_DE_APRENDIZADO.md](GUIA_DE_APRENDIZADO.md) e registrar suas próprias alterações manualmente, para que a participação de João no código passe a existir de fato.
4. Decidir se e quando publicar o projeto no GitHub (o `.gitignore` já está preparado; nenhum repositório remoto foi criado).
5. Definir prioridades para uma futura Missão 002 a partir de [LIMITACOES_CONHECIDAS.md](LIMITACOES_CONHECIDAS.md).

## Missão 002 — distribuição portátil 1.0.0

### Identificação

- **Missão:** 002 — distribuição portátil profissional para Windows x64, independente de Python.
- **Data da execução:** 26–27/12/2026 (UTC).
- **Solicitante:** João Victor, por meio do texto da Missão 002.
- **Agente que executou:** Buffy, no Freebuff Desktop, com acesso ao terminal e aos arquivos da raiz do projeto.
- **Participação de João nesta execução:** especificação, requisitos, restrições de escopo, orçamento zero e pedido de resposta em 24 campos; nenhum código, teste ou documento foi escrito manualmente por João nesta missão.

### O que a IA fez

1. Adaptou o app sem mudar a interface nem as regras: versão 1.0.0, health com identidade, suporte a pasta de dados/demonstração externa, detecção de FFprobe embutido e abertura do navegador em `run.py`/`iniciar.bat`.
2. Criou `app/desktop_support.py` e `packaging/jh_studio_launcher.py`: dados em `%LOCALAPPDATA%\JHStudio`, demo só na primeira execução de banco vazio, portas 5000–5020, identidade via `/api/health`, trava de instância, Waitress em loopback, janela de controle Tk e encerramento seguro.
3. Criou o spec do PyInstaller, ícone, metadados PE 1.0.0, LEIA-ME e o pacote de licenças de terceiros.
4. Criou `scripts/build_distribuicao.py` (one-folder, ZIP, manifesto, `SHA256SUMS.txt`), `scripts/testar_distribuicao.py` (ambiente isolado) e os scripts PowerShell de assinatura/verificação.
5. Escreveu 7 testes em `tests/test_desktop_support.py` e executou a regressão completa (66 passed, 1 skipped).
6. Executou o harness da distribuição (16 aprovados, 0 falhos, 4 não verificados) e uma verificação real do navegador padrão (Brave) na versão final.
7. Gerou captura real da janela de controle, corrigiu o tamanho da janela após a captura inicial cortar botões/rodapé e corrigiu o texto do estado sem navegador.
8. Escreveu os relatórios e guias da distribuição: requisitos, compatibilidade, desempenho, notas da versão, estado da assinatura, build/distribuição, materiais de portfólio e relatório desta missão.
9. Criou `.github/workflows/build-windows.yml` (manual, sem release e sem segredos), **sem executá-lo no GitHub**.

### Decisões técnicas tomadas pela IA

- **Formato one-folder PyInstaller:** escolhido como prioritário; ZIP resultante com ~15 MB; sem instalador nesta versão.
- **Waitress em vez do servidor de desenvolvimento:** servidor WSGI estável, 4 threads, apenas `127.0.0.1`.
- **Tcl/Tk para a janela de controle:** sem dependências extras relevantes; janela leve, sem console.
- **FFmpeg/FFprobe fora do pacote:** o binário local avaliado (Gyan 9.0.2-full) é GPLv3 com muitas bibliotecas estáticas e sem fonte correspondente exata, além de ~218 MB. O usuário pode fornecer o próprio `ffprobe.exe` licenciado em `Recursos internos\bin\ffprobe.exe`; esse caminho não foi testado com binário real.
- **Assinatura:** nenhuma conta, certificado ou autoassinado; distribuição declarada `NotSigned`. SignPath Foundation analisada e considerada ainda não elegível (sem licença OSI própria, repositório público/release/workflow executado e política de assinatura/desinstalador definidos).
- **Licença do código próprio:** não decidida pela IA; nenhum `LICENSE` criado.
- **Git:** nenhum repositório inicializado, commit ou push; o workflow foi deixado apenas como arquivo para quando João publicar.
- **Checkpoints e renderizações:** limites da Missão 001 preservados (não são backup nem renderização automática).

### Defeitos encontrados e corrigidos

- Janela de controle com altura curta cortava botões e rodapé; corrigida por altura maior e ajuste automático ao conteúdo.
- No modo `JH_STUDIO_NO_BROWSER=1`, a janela dizia que o navegador tinha aberto; passou a informar que a abertura automática está desativada.
- `SHA256SUMS.txt` saiu com CRLF e falhava no `sha256sum -c`; passou a ser gravado com LF e revalidado.
- Evidência do navegador com título corrompido pela página de código do console; a captura do teste foi ajustada para UTF-8.

### O que a IA não fez

- Não criou contas, não baixou/comprou certificado, não assinou, não executou SignPath e não simulou confiança.
- Não publicou, não fez deploy, não inicializou Git, não fez commit/push e não criou release.
- Não modificou o portfólio, o Projeto 45, pastas pessoais nem o banco real `instance/jh_studio.sqlite3`.
- Não encerrou o servidor antigo de desenvolvimento que ocupava a porta 5000.
- Não testou Windows limpo/VM sem Python, Windows 10, outro usuário real, rede fisicamente desligada, DPI diferente, máquina com 4 GB, instalador ou SmartScreen com download real.

### O que ainda depende de João

1. Revisar o relatório e os materiais, conferir os limites declarados e registrar sua avaliação.
2. Decidir a licença do código próprio e criar o `LICENSE`.
3. Criar o repositório público, enviar o código e rodar o workflow manual; depois avaliar a elegibilidade SignPath Foundation.
4. Publicar o release `v1.0` com hashes e notas, atualizando o portfólio com `REVISAO_CHATGPT/002_JH_STUDIO_DISTRIBUICAO/MATERIAIS_PORTFOLIO.md`.
5. Se desejar, viabilizar VM limpa/Windows 10 para ampliar a compatibilidade comprovada e um instalador por usuário.

Relatório completo: `REVISAO_CHATGPT/002_JH_STUDIO_DISTRIBUICAO/RELATORIO_IMPLEMENTACAO.md`.
