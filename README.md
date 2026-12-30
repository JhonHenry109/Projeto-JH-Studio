# JH Studio 1.3.0

**Edição desktop para revisão local em Windows x64.** O ZIP portátil está em `DISTRIBUICAO/1.3.0/` na máquina de montagem. O executável não tem assinatura digital. Consulte o [guia de corte e verificação](docs/CORTES.md). A [documentação de 1.2.0](docs/EXP-002/RELATORIO_RELEASE.md) continua disponível para a edição anterior.

Em **Cenas**, escolha a cena e clique em **Cortar vídeo**. Marque o início e o fim no arquivo de origem com as alças, os campos em segundos ou as teclas **I** e **O**. Mantenha só a seleção ou retire a parte marcada, assista à prévia e clique em **Salvar cópia MP4**. Para esse recurso, mantenha FFmpeg e FFprobe disponíveis na mesma instalação local.

Extraia o ZIP inteiro em uma nova pasta e abra `JH-Studio/JH-Studio.exe`. Use **Ctrl+K** para buscar uma área, **Ctrl+B** para recolher a barra e as **setas** para escolher uma cena no trilho. Em Preferências, ajuste movimento e densidade. Em Versões, escolha dois registros para ver diferenças. Consulte as pendências em Validação antes de copiar um relatório.

**[Download anterior 1.1.0 para Windows x64](https://github.com/JhonHenry109/Projeto-JH-Studio/releases/download/v1.1.0/JH-Studio-v1.1.0-Windows-x64.zip)** · Extraia a pasta inteira e abra `JH-Studio.exe`. Python incluído. A janela usa o Microsoft Edge WebView2 Runtime.

Em Cenas, o Studio sugere um código livre e o início após a última cena. Confira o tempo de fim. Você pode vincular os arquivos depois. Em Validação, consulte quais verificações realmente tiveram dados.


Gerenciador local de produção audiovisual para organizar projetos, inventariar arquivos, acompanhar cenas, registrar versões e checkpoints, acompanhar renderizações, validar integridade e gerar relatórios e contexto para agentes de IA.

Aplicação web local em **Python + Flask + SQLite + HTML5 + CSS3 + JavaScript sem frameworks**. Funciona em `127.0.0.1`, sem serviços externos, sem APIs pagas e sem conexão permanente com a internet. O FFprobe é opcional: quando disponível, enriquece o inventário e a inspeção de mídia.

> Projeto profissional e educacional. O projeto demonstrativo usa dados e arquivos **fictícios**, gerados dentro da pasta `demo/`. Nenhum arquivo pessoal externo é acessado automaticamente.

*Captura histórica da primeira edição, com dados fictícios.*

![Visão geral do JH Studio com o projeto demonstrativo](REVISAO_CHATGPT/001_JH_STUDIO_MVP/capturas/01_dashboard.png)

## Janela desktop

A edição desktop usa uma janela própria do Windows, com Microsoft Edge WebView2 Runtime e a interface local do Studio. O serviço Waitress permanece restrito ao computador. A abertura com claquete pode ser pulada por Esc ou clique e respeita a preferência do sistema por menos movimento. Ctrl+K abre a busca de seções. Feche a janela para encerrar. Para desenvolvimento sem janela, defina JH_STUDIO_NO_BROWSER=1 ao iniciar run.py.

As orientações da edição 1.0 original sobre a janela de controle e o navegador descrevem a distribuição anterior.

## Sumário

- [O que está implementado](#o-que-está-implementado)
- [Execução rápida no Windows](#execução-rápida-no-windows)
- [Versão portátil 1.1.0 (Missão 002)](#versão-portátil-110-missão-002)
- [Execução manual](#execução-manual)
- [Projeto demonstrativo](#projeto-demonstrativo)
- [Estrutura do repositório](#estrutura-do-repositório)
- [Testes](#testes)
- [Segurança](#segurança)
- [Documentação](#documentação)
- [Limitações resumidas](#limitações-resumidas)
- [Participação da IA](#participação-da-ia)

## O que está implementado

- **Projetos**: criar, editar, listar, selecionar o projeto ativo, arquivar logicamente e restaurar. Arquivar não apaga arquivos do disco.
- **Inventário de arquivos**: analisa uma pasta escolhida explicitamente pelo usuário, categoriza arquivos, lê metadados com FFprobe (duração, resolução, FPS, codecs, áudio) e detecta novos, modificados, ausentes e reaparecidos. Não calcula hashes de todos os arquivos durante o escaneamento inicial.
- **Hashes SHA-256 sob demanda**: por arquivo selecionado ou apenas pendentes, em segundo plano, com progresso e sem bloquear a interface.
- **Cenas e roteiros**: cadastro e edição de cenas, filtros, pesquisa, ordenação, mudança de estado, associação com arquivos do inventário, sequências/capítulos com cobertura contínua configurável, importação de SRT/TXT/Markdown como referência (nunca cria cenas automaticamente).
- **Versões**: registro de marcos do projeto com arquivos e hashes existentes; não há sobrescrita de versões registradas.
- **Checkpoints**: snapshot de cenas, progresso, pendências, versão e manifesto de arquivos/hashes. A verificação posterior compara o disco atual com o manifesto. **Checkpoint não é backup** e não restaura arquivos.
- **Renderizações**: registro manual de estado, ferramenta, datas, duração informada e arquivo de saída; inspeção técnica com FFprobe quando disponível. O JH Studio não renderiza nem controla Blender/FFmpeg.
- **Validação determinística**: 9 verificações e 11 regras (arquivos ausentes, hash divergente, duplicatas, intervalos inválidos, sobreposições, lacunas em sequências contínuas, cenas além do planejado, cenas concluídas sem arquivos, checkpoint com referência ausente, FPS divergente e pasta indisponível). Resultados possíveis: Aprovado, Aviso, Erro e Não verificado.
- **Dashboard**: indicadores reais calculados do SQLite, gráficos leves, alertas da última validação e atividades recentes, com estado vazio quando não há dados.
- **Relatórios e IA local**: relatórios em Markdown e JSON, além do recurso **GERAR CONTEXTO PARA IA** (texto copiável e baixável). Tudo é gerado localmente, com opção de omitir o caminho absoluto da pasta do projeto (omitido por padrão).
- **Segurança**: CSRF nas escritas da API, CSP restritiva sem `unsafe-inline`/`unsafe-eval`, escaping de saída, validação de caminhos contra path traversal, subprocessos sem `shell=True` e com timeout, banco com consultas parametrizadas e chaves estrangeiras ativas.

## Execução rápida no Windows

Pré-requisito: Python 3.12 instalado. FFprobe é opcional, mas recomendado.

```bat
setup.bat
iniciar.bat
```

Na janela do aplicativo, na página **Projetos**, use **Carregar projeto demonstrativo** para explorar o sistema com dados fictícios.

- `setup.bat` cria o `.venv` do projeto, instala as dependências de execução (`requirements.txt`) e inicializa o banco local.
- `iniciar.bat` inicializa o esquema (idempotente) e sobe o servidor em `127.0.0.1:5000`.
- Para encerrar, pressione `Ctrl+C` na janela ou feche-a.

Para testes automatizados e de interface, instale também as dependências de desenvolvimento:

```bat
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe -m pytest -q
```

Os testes de interface usam Microsoft Edge headless via Playwright; nenhum download de navegador é necessário. Guia completo: [docs/GUIA_DE_INSTALACAO.md](docs/GUIA_DE_INSTALACAO.md).

## Versão portátil 1.1.0 (Missão 002)

Para usar o JH Studio **sem instalar Python**, utilize a distribuição portátil para Windows x64 em [`DISTRIBUICAO/`](DISTRIBUICAO/):

1. Extraia `DISTRIBUICAO/JH-Studio-v1.1.0-Windows-x64.zip` para uma pasta sua (não é preciso privilégio de administrador).
2. Execute `JH-Studio.exe` na pasta extraída. Mantenha a pasta `Recursos internos/` junto do executável.
3. O Studio abre em janela própria. Pressione Esc para pular a introdução ou Ctrl+K para procurar uma seção.

- Dados do usuário (banco, configuração, logs, demo, temporários) ficam em `%LOCALAPPDATA%\JHStudio`, nunca na pasta do executável.
- Na primeira execução com banco vazio, a demonstração fictícia é carregada uma única vez. Reinícios não duplicam dados nem sobrescrevem um banco existente.
- Portas: o app tenta `127.0.0.1` nas portas 5000–5020; se a 5000 estiver ocupada por outro programa, usa a próxima livre, sem encerrar terceiros. Uma instância existente do JH Studio é detectada pelo `/api/health` e reutilizada.
- **Não assinado digitalmente:** `NotSigned`; o SmartScreen pode avisar. Veja [ESTADO_ASSINATURA_DIGITAL.md](DISTRIBUICAO/ESTADO_ASSINATURA_DIGITAL.md).
- **FFprobe/FFmpeg não incluídos** por licença (GPLv3) e tamanho; sem eles o aplicativo funciona, mas a inspeção de metadados de mídia fica limitada. Detalhes em [LICENCAS/COMPONENTES_E_LICENCAS.md](DISTRIBUICAO/LICENCAS/COMPONENTES_E_LICENCAS.md).
- Guia do usuário: [DISTRIBUICAO/LEIA-ME.txt](DISTRIBUICAO/LEIA-ME.txt). Requisitos, compatibilidade e desempenho: [REQUISITOS_DO_SISTEMA.md](DISTRIBUICAO/REQUISITOS_DO_SISTEMA.md), [RELATORIO_COMPATIBILIDADE.md](DISTRIBUICAO/RELATORIO_COMPATIBILIDADE.md), [RELATORIO_DESEMPENHO.md](DISTRIBUICAO/RELATORIO_DESEMPENHO.md).
- Confira os hashes da versão 1.1.0 em [SHA256SUMS.txt](DISTRIBUICAO/SHA256SUMS.txt).

A distribuição foi testada localmente em Windows 11 x64 com PATH mínimo sem Python/FFprobe e perfil simulado em pasta com espaços/acentos. **Não foi testada em VM limpa, Windows 10 ou máquina sem Python instalado**; leia as limitações antes de publicar. O rebuild e os testes estão em [docs/BUILD_E_DISTRIBUICAO.md](docs/BUILD_E_DISTRIBUICAO.md).

## Execução manual

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe scripts\init_db.py
.venv\Scripts\python.exe scripts\seed_demo.py
.venv\Scripts\python.exe run.py
```

O Studio abre a própria janela. O servidor usa somente loopback e `debug=False`.

Variáveis de ambiente opcionais:

| Variável | Padrão | Efeito |
| --- | --- | --- |
| `JH_STUDIO_PORT` | `5000` | Porta do servidor local. |
| `JH_STUDIO_DATABASE` | `instance/jh_studio.sqlite3` | Caminho do banco SQLite. |
| `JH_STUDIO_FFPROBE` | `ffprobe` | Binário ou caminho do FFprobe. |

## Projeto demonstrativo

O projeto **A Última Sessão — Documentário Demonstrativo (Fictício)** é carregado pela interface ou por `scripts/seed_demo.py`. Ele contém:

- 16 cenas fictícias em 3 capítulos, em estados diferentes;
- 19 registros de inventário (18 arquivos existentes + 1 ausente simulado);
- 3 versões, 2 checkpoints e 5 renderizações registradas;
- alertas intencionais e verificáveis: arquivo ausente, hash divergente em inventário/versão/checkpoint, duplicata real de imagem, intervalo inválido, sobreposição, lacuna em sequência contínua, cena além do planejado, cena concluída sem arquivos, checkpoint com referência ausente e vídeo a 24 fps em projeto de 30 fps.

Os arquivos fictícios ficam em `demo/projeto_demonstracao/` (menos de 1 MB) e podem ser recriados com:

```bat
.venv\Scripts\python.exe scripts\gerar_assets_demo.py
```

Carregar ou remover o projeto demonstrativo não altera outros projetos. A remoção apaga apenas os registros do projeto demonstrativo no banco; os arquivos em `demo/` são preservados.

## Estrutura do repositório

```text
JH-Studio/
├── app/
│   ├── __init__.py          # fábrica Flask, CSP, erros, configuração
│   ├── database.py          # conexão SQLite, esquema v1 e migrações
│   ├── security.py          # CSRF, cabeçalhos e validação de caminhos
│   ├── errors.py            # erros de aplicação com status HTTP
│   ├── models/              # validação de payloads e rótulos
│   ├── repositories/        # SQL parametrizado por entidade
│   ├── services/            # regras de negócio, inventário, validação, relatórios
│   ├── routes/              # blueprints de páginas HTML e API JSON
│   ├── templates/           # Jinja2/HTML server-side
│   ├── static/              # CSS, JavaScript sem frameworks e ícones SVG
│   └── desktop_support.py   # suporte ao launcher: dados, identidade, portas, trava, navegador
├── tests/                   # Pytest: API, serviços, segurança, UI (Playwright/Edge) e launcher
├── packaging/               # launcher Tk, spec PyInstaller, versão PE, ícone, LEIA-ME e licenças
├── scripts/                 # init_db, seed_demo, assets demo, capturas, build, teste e assinatura
├── demo/projeto_demonstracao/ # arquivos fictícios pequenos
├── docs/                    # documentação técnica e educacional
├── DISTRIBUICAO/            # versão portátil 1.1.0: ZIP, pasta extraída, licenças e relatórios
├── REVISAO_CHATGPT/001_JH_STUDIO_MVP/ # capturas reais e relatório da Missão 001
├── REVISAO_CHATGPT/002_JH_STUDIO_DISTRIBUICAO/ # relatório, materiais e evidências da Missão 002
├── .github/workflows/       # build manual Windows (não executado no GitHub)
├── instance/                # banco local e segredo de sessão (não versionar)
├── requirements.txt          # Flask + Waitress
├── requirements-build.txt    # PyInstaller + Pillow (somente build)
├── requirements-dev.txt
├── run.py
├── setup.bat
├── iniciar.bat
├── AGENTS.md
└── .gitignore
```

## Testes

Na edição 1.2.0 foram aprovados 80 testes de regressão e um foi ignorado. A verificação do portátil aprovou 16 itens e deixou quatro sem verificação. Consulte os [resultados do EXP-002](docs/EXP-002/RESULTADO_TESTES.json).

Resultado histórico (Missão 002, 27/12/2026 UTC), com Python 3.12.10, Flask 3.1.2, Waitress 3.0.2, pytest 8.4.2 e Playwright 1.66.1 (Edge headless):

```text
66 passed, 1 skipped
```

O teste ignorado é o de link simbólico no Windows (o ambiente não permitiu criar o symlink sem privilégio). Foram executados 8 testes de interface em navegador real e 7 testes novos do suporte ao launcher. O harness da distribuição portátil (`scripts/testar_distribuicao.py`) aprovou 16 testes, com 0 falhas e 4 não verificados (limitações de ambiente: VM limpa, rede desligada, Windows 10/outro usuário e confirmação visual do navegador dentro do harness). Uma verificação separada confirmou o navegador padrão (Brave) abrindo a URL local. Detalhes em [docs/RELATORIO_DE_TESTES.md](docs/RELATORIO_DE_TESTES.md) e [docs/BUILD_E_DISTRIBUICAO.md](docs/BUILD_E_DISTRIBUICAO.md).

## Segurança

- Servidor local em `127.0.0.1` com `debug=False`; não exponha a aplicação na rede.
- Escritas em `/api/*` exigem `X-CSRF-Token` obtido em `/api/csrf` ou embutido nas páginas.
- Cabeçalhos `Content-Security-Policy`, `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy` e `Permissions-Policy`; API com `Cache-Control: no-store`.
- Saída dinâmica em JavaScript usa `textContent`/helper DOM seguro; templates Jinja2 escapam HTML.
- Caminhos relativos são normalizados e resolvidos dentro da pasta autorizada; `..`, caminhos absolutos, unidades de disco, links simbólicos/junções e pastas protegidas do sistema são rejeitados ou ignorados.
- Subprocessos do FFprobe usam lista de argumentos, sem `shell=True`, com timeout de 15 s.
- O segredo de sessão é gerado localmente em `instance/secret_key` e ignorado pelo Git. Não há senhas, credenciais ou chaves de API no repositório.

## Documentação

- [Guia de instalação](docs/GUIA_DE_INSTALACAO.md)
- [Arquitetura](docs/ARQUITETURA.md)
- [Banco de dados e diagrama de entidades](docs/BANCO_DE_DADOS.md)
- [Rotas HTTP e API](docs/ROTAS_API.md)
- [Relatório de testes](docs/RELATORIO_DE_TESTES.md)
- [Guia de aprendizado](docs/GUIA_DE_APRENDIZADO.md)
- [Registro da participação da IA](docs/REGISTRO_PARTICIPACAO_IA.md)
- [Limitações conhecidas](docs/LIMITACOES_CONHECIDAS.md)
- [Build e distribuição](docs/BUILD_E_DISTRIBUICAO.md)
- [Leia-me da distribuição](DISTRIBUICAO/LEIA-ME.txt)
- [Requisitos do sistema](DISTRIBUICAO/REQUISITOS_DO_SISTEMA.md)
- [Relatório de compatibilidade](DISTRIBUICAO/RELATORIO_COMPATIBILIDADE.md)
- [Relatório de desempenho](DISTRIBUICAO/RELATORIO_DESEMPENHO.md)
- [Notas da versão 1.1.0](DISTRIBUICAO/NOTAS_DA_VERSAO.md)
- [Estado da assinatura digital](DISTRIBUICAO/ESTADO_ASSINATURA_DIGITAL.md)
- [Licenças dos componentes](DISTRIBUICAO/LICENCAS/COMPONENTES_E_LICENCAS.md)
- [Relatório de implementação da Missão 001](REVISAO_CHATGPT/001_JH_STUDIO_MVP/RELATORIO_IMPLEMENTACAO.md)
- [Relatório de implementação da Missão 002](REVISAO_CHATGPT/002_JH_STUDIO_DISTRIBUICAO/RELATORIO_IMPLEMENTACAO.md)
- [Materiais para portfólio](REVISAO_CHATGPT/002_JH_STUDIO_DISTRIBUICAO/MATERIAIS_PORTFOLIO.md)
- [Instruções para agentes de IA](AGENTS.md)

## Limitações resumidas

MVP local para um único usuário, sem autenticação. O estado das tarefas em segundo plano fica em memória e não sobrevive a um reinício. Hashes leem o arquivo inteiro e podem ser lentos em arquivos muito grandes. Checkpoints não são backup. Não há renderização automática nem restauração destrutiva. FPS é tratado como inteiro no projeto; timecode por quadro e FPS fracionário não têm suporte específico nesta missão. A distribuição 1.2.0 é **não assinada**, não inclui FFprobe/FFmpeg, não tem instalador e ainda não foi testada em Windows limpo/Windows 10; a licença do código próprio está pendente. Lista completa em [docs/LIMITACOES_CONHECIDAS.md](docs/LIMITACOES_CONHECIDAS.md).

## Participação da IA

O [registro do EXP-002](docs/EXP-002/MATRIZ_REQUISITOS.md) descreve a edição 1.2.0 e separa a execução assistida da avaliação humana. Os registros seguintes descrevem as missões anteriores.

A Missão 001 foi executada pela IA no Freebuff a partir da especificação de João Victor. Toda a implementação inicial (código, testes, assets fictícios e documentação) foi escrita pela IA; João ainda não implementou manualmente nenhuma parte e fará a avaliação crítica. A Missão 002 (empacotamento, launcher, testes isolados, documentação de distribuição e licenças) também foi executada pela IA a partir da especificação de João; João decide a licença, revisa e avalia. O registro transparente está em [docs/REGISTRO_PARTICIPACAO_IA.md](docs/REGISTRO_PARTICIPACAO_IA.md) e o relatório da Missão 002 em [REVISAO_CHATGPT/002_JH_STUDIO_DISTRIBUICAO/RELATORIO_IMPLEMENTACAO.md](REVISAO_CHATGPT/002_JH_STUDIO_DISTRIBUICAO/RELATORIO_IMPLEMENTACAO.md).
