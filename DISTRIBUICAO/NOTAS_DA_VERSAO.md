# JH Studio 1.1.0

Janela própria com introdução, busca rápida e sugestões de código e início ao criar uma cena. A validação avisa quando faltam dados. Consulte SHA256SUMS.txt para verificar a distribuição atual.

# Edição desktop

Esta versão abre em janela própria com Microsoft Edge WebView2 Runtime. A abertura aceita Esc. Ctrl+K localiza as seções. Fechar a janela encerra o aplicativo. Nenhuma instalação de Python é necessária. Consulte LEIA-ME.txt e o manifesto atual para os dados do pacote.

A assinatura continua ausente. Os testes no Windows 11 x64 verificaram o aplicativo e o ZIP em pasta temporária, sem Python no PATH. Os hashes da compilação são os de SHA256SUMS.txt.


---

## Histórico da distribuição original antes da mudança para WebView2

# Notas da versão — JH Studio 1.0.0 (v1.0)

**Data da compilação (UTC):** 2026-12-27T00:23:43Z (confira
`manifesto_distribuicao.json` e `INFORMACOES_DA_VERSAO.txt`).
**Formato:** Windows x64, portátil, `one-folder` (PyInstaller), sem
instalador e sem console visível.
**Estado:** funcional; **não assinado digitalmente** (veja
`ESTADO_ASSINATURA_DIGITAL.md`).

## O que é o JH Studio

MVP funcional de gerenciamento local de produção audiovisual,
desenvolvido de forma colaborativa com inteligência artificial. Organiza
projetos, inventário de arquivos, cenas e capítulos, roteiros/legendas,
versões, checkpoints, renderizações manuais, validação determinística,
relatórios em Markdown/JSON e contexto para IA. Os dados ficam no
computador do usuário; não há cadastro, nuvem, telemetria ou envio de
informações.

## Principais mudanças da Missão 002 (distribuição)

- Executável independente para Windows x64 com Python 3.12.10, Flask,
  Waitress, SQLite, templates, CSS, JavaScript, ícones e demonstração
  embutidos.
- Servidor local via Waitress, restrito a `127.0.0.1`, em vez de depender
  do servidor de desenvolvimento.
- Janela de controle leve em Tkinter com estado, botão **Abrir
  aplicativo** e botão **Encerrar aplicativo**; fechar a janela encerra o
  servidor com segurança.
- Abertura automática do navegador padrão depois de confirmar
  `/api/health` por polling, não por espera fixa.
- Detecção de instância existente somente após verificar a identidade do
  JH Studio (`aplicacao`, `identificador`, `status`).
- Tratamento de conflito de portas: tenta 5000 a 5020; nunca encerra
  processos de terceiros; se a porta 5000 estiver com outro serviço, usa
  a próxima livre.
- Dados persistentes e separados em `%LOCALAPPDATA%\JHStudio`:
  `banco/`, `config/`, `logs/`, `demo/`, `temp/`. Nada é gravado na
  pasta do executável.
- Primeira execução cria o banco, copia os 18 arquivos demonstrativos
  fictícios e carrega a demonstração apenas se o banco estiver vazio;
  um marcador impede recarregar a demo depois que o usuário a remover.
- Versão da aplicação e metadados PE atualizados para 1.0.0; o
  `/api/health` agora informa `identificador`, `api` e `versao`.
- `scripts/build_distribuicao.py` compila, monta a pasta, gera ZIP,
  manifesto SHA-256 e `SHA256SUMS.txt`; `scripts/testar_distribuicao.py`
  testa a cópia isolada; scripts PowerShell de assinatura/verificação
  foram preparados.
- Testes novos do iniciador desktop e do modo de dados do usuário.
- Documentação de licenças de terceiros incluída em `LICENCAS/`.

## Conteúdo da entrega

- `JH-Studio-v1.0-Windows-x64.zip` — pacote portátil (15.731.487 bytes;
  SHA-256 `ab5930c999343256833e9df7b8bb964cab60933ce2e321ad094f61852625663c`).
- `JH-Studio/` — a mesma distribuição já extraída.
- `LEIA-ME.txt` — instruções para o usuário final.
- `LICENCAS/` — licenças e avisos dos componentes incluídos.
- `SHA256SUMS.txt` — hashes do ZIP, do executável e do manifesto.
- `manifesto_distribuicao.json` — versão, data, dependências, ferramentas,
  estado da assinatura e hashes de todos os arquivos da pasta.
- `REQUISITOS_DO_SISTEMA.md`, `RELATORIO_COMPATIBILIDADE.md`,
  `RELATORIO_DESEMPENHO.md`, `ESTADO_ASSINATURA_DIGITAL.md`,
  `NOTAS_DA_VERSAO.md`.

## O que NÃO mudou

- Interface, tema, rotas, regras de negócio, esquema de banco (15
  tabelas, schema 1), 11 regras de validação, relatórios e contexto para
  IA foram preservados.
- O projeto demonstrativo continua com 16 cenas, 19 registros de
  inventário (18 arquivos + 1 ausente simulado), 3 versões, 2 checkpoints
  e 5 renderizações. Sem FFprobe, a validação inicial tem 10 erros e 2
  avisos (12 ocorrências) e a checagem de FPS fica “não verificada”; com
  FFprobe seriam 10 erros e 3 avisos (13 ocorrências).
- O banco real de desenvolvimento em `instance/` não foi incluído nem
  alterado por esta distribuição.

## Limitações conhecidas desta versão

- FFprobe/FFmpeg não são redistribuídos (licença GPLv3 e tamanho; veja
  `LICENCAS/COMPONENTES_E_LICENCAS.md`). A inspeção de metadados de mídia
  é opcional; o usuário pode colocar um `ffprobe.exe` licenciado em
  `Recursos internos\bin\ffprobe.exe`.
- Build sem assinatura Authenticode; SignPath Foundation ainda não
  elegível (falta licença OSI, repositório público e workflow executado).
- Sem autenticação/multiusuário; continua sendo aplicativo local de um
  usuário. Não expor o servidor na rede.
- Estado dos jobs de inventário/hash fica em memória e não sobrevive ao
  fechamento; o banco e os hashes já gravados permanecem.
- Checkpoints não são backup e não restauram arquivos; renderizações são
  registro manual, sem motor de render.
- FPS do projeto é inteiro; sem suporte específico a taxas fracionárias
  ou timecode.
- Sem instalador nesta versão (portátil). Um instalador por usuário sem
  administrador é viável, mas não foi construído.
- Testado em Windows 11 x64; Windows 10, Windows recém-instalado e
  máquina com 4 GB de RAM não foram efetivamente testados.
- Licença do código próprio ainda não definida por João Victor.

## Próximos passos sugeridos

1. Revisão e aprovação de João Victor (conteúdo, licença e texto).
2. Escolher licença OSI, criar repositório público no GitHub e publicar
   a versão 1.0 com os hashes e notas.
3. Iniciar o processo de assinatura pela SignPath Foundation quando os
   pré-requisitos estiverem atendidos.
4. Divulgar os materiais de portfólio sem apresentar recursos planejados
   como implementados.
5. Avaliar instalador por usuário e uma demonstração online isolada como
   trabalhos futuros.
