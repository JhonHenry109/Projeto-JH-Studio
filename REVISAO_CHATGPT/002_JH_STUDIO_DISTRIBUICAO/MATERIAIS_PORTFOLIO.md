# Materiais para portfólio — JH Studio 1.0.0

Este arquivo reúne fatos, textos e imagens para o portfólio de João
Victor. O portfólio existente **não foi modificado** nesta missão. Use
somente o que está marcado como implementado e testado; não apresente
roteiro como produto pronto, nem este pacote como assinado ou publicado.

## Resumo curto (para o portfólio)

**JH Studio** é um aplicativo local para Windows que organiza a pré e a
pós-produção de projetos audiovisuais: projetos, inventário de arquivos,
cenas e roteiros, versões, checkpoints, renderizações registradas,
validação determinística, relatórios e contexto para IA. É um MVP
funcional em **Python, Flask, SQLite e JavaScript sem frameworks**, agora
distribuído como **executável portátil independente de Python** para
Windows x64. Roda só em `127.0.0.1`, guarda os dados em
`%LOCALAPPDATA%\JHStudio` e não envia informações para a nuvem.

## O que foi realmente entregue

- Aplicativo web local funcional (Missão 001), preservado.
- Distribuição portátil Windows x64 `1.0.0` em `DISTRIBUICAO/`:
  - `JH-Studio-v1.0-Windows-x64.zip` — 15.731.487 bytes;
  - pasta extraível `JH-Studio/` — 33.904.237 bytes, 1.089 arquivos;
  - `JH-Studio.exe` — 4.386.446 bytes;
  - hashes SHA-256 e manifesto completo;
  - orientações, requisitos, compatibilidade, desempenho e licenças.
- Janela de controle nativa com “Abrir aplicativo” e “Encerrar
  aplicativo”, inicialização via Waitress, abertura do navegador padrão,
  instância única e tratamento de portas ocupadas.
- Demonstração fictícia com 16 cenas, 19 registros de inventário, 3
  versões, 2 checkpoints e 5 renderizações; carregada só na primeira
  execução de banco vazio.
- Documentação técnica, de licenças e de revisão.
- Scripts de build, teste isolado, assinatura e verificação de assinatura.

## O que não deve ser anunciado como pronto

- **Assinatura digital:** não assinado (`NotSigned`). SignPath Foundation
  ainda não é elegível (faltam licença OSI, repositório público, release e
  workflow executado).
- **Instalador:** não existe; a entrega é portátil (ZIP + one-folder).
- **Publicação online / GitHub:** o projeto local não tem `.git` nem
  remoto; não há link público nem release publicado.
- **FFmpeg/FFprobe embutidos:** não incluídos por licença (GPLv3) e
  tamanho; o usuário pode colocar um FFprobe licenciado na pasta
  `Recursos internos\bin\`.
- **IA generativa dentro do app:** o JH Studio gera contexto para IA e
  relatórios locais; não há integração de modelo nem chamadas de rede.
- **Renderização:** as renderizações são registro manual; o app não
  renderiza nem controla Blender/FFmpeg.
- **Windows limpo / Windows 10:** testado em Windows 11 x64 em ambiente
  isolado por PATH mínimo e perfil simulado; não foi executado em uma VM
  limpa nem em Windows 10.
- **Licença do código próprio:** ainda pendente de decisão de João
  Victor; não há arquivo `LICENSE` próprio.

## Capturas e imagens

### Interface (reais, Missão 001)

Estão em `DISTRIBUICAO/CAPTURAS/` e
`REVISAO_CHATGPT/001_JH_STUDIO_MVP/capturas/`:

- `01_dashboard.png` — visão geral;
- `02_projetos.png` — projetos;
- `03_cenas.png` — cenas;
- `04_cena_dialogo.png` — diálogo de cena;
- `05_roteiros_srt.png` — roteiro/legenda SRT;
- `06_arquivos.png` — inventário de arquivos;
- `07_versoes.png` — versões;
- `08_checkpoints.png` — checkpoints;
- `09_checkpoint_detalhe.png` — detalhe de checkpoint;
- `10_renderizacoes.png` — renderizações;
- `11_validacao.png` — validação determinística;
- `12_relatorios_contexto_ia.png` — relatórios e contexto para IA;
- `13_mobile_cenas.png` — responsividade 390 × 844.

As capturas da interface são da Missão 001; a barra lateral ainda mostra
“MVP 001”, porque a interface visual não foi alterada na Missão 002.

### Janela de controle (real, Missão 002)

`REVISAO_CHATGPT/002_JH_STUDIO_DISTRIBUICAO/capturas/janela_controle.png`

Captura real da janela do `JH-Studio.exe` feita com `PrintWindow`, sem
capturar a área de trabalho. Foi gerada com `JH_STUDIO_NO_BROWSER=1`,
por isso mostra “Abertura automática do navegador desativada.” No uso
normal, a linha é “O navegador padrão foi aberto automaticamente.” (veja
`resultados/navegador_padrao.txt`). A janela passou por correção de
altura após a captura inicial cortar botões/rodapé; a imagem final é a
corrigida.

## Sugestão de texto para o portfólio (curto)

> **JH Studio — MVP local de gestão audiovisual (2026)**  
> Aplicativo desktop local para Windows que organiza projetos, arquivos,
> cenas, versões e checkpoints de produções audiovisuais, com validação
> determinística e geração de relatórios e contexto para IA. Construído
> em Python/Flask/SQLite com interface web local sem frameworks e
> distribuído como executável portátil independente de Python. Projeto
> colaborativo entre João Victor (direção, requisitos e avaliação) e IA
> (implementação), com testes automatizados, distribuição não assinada e
> limitações documentadas.

## Sugestão de texto para o post de lançamento (por Markdown)

- O problema: projetos audiovisuais espalham arquivos, versões, cenas e
  checkpoints por várias ferramentas; falta um lugar local para enxergar
  o estado da produção e gerar um contexto confiável para a equipe/IA.
- O que o JH Studio faz: inventário, cenas/roteiros, versões,
  checkpoints, renderizações manuais, validação, relatórios e contexto
  para IA.
- O que é novo na v1.0: executável portátil para Windows x64, sem exigir
  Python; dados em `%LOCALAPPDATA%\JHStudio`; janela de controle;
  abertura automática do navegador; instância única e portas seguras.
- Como é feito: Python 3.12, Flask, Waitress, SQLite, HTML/CSS/JS puro,
  PyInstaller; testes Pytest/Playwright.
- Transparência: distribuição **não assinada**; FFprobe opcional fora do
  pacote por licença; primeiro uso testado em Windows 11 x64; Windows 10
  e VM limpa ainda não testados.
- Como obter: (quando publicado) link do release no GitHub com ZIP e
  hashes; até lá, o arquivo está em `DISTRIBUICAO/`.
- Licença do projeto: a definir antes da publicação.

## Metadados para a página do projeto

| Campo | Valor |
| --- | --- |
| Nome | JH Studio |
| Versão | 1.0.0 (rótulo v1.0) |
| Tipo | Aplicativo local / desktop com interface web local |
| Plataforma | Windows x64 |
| Stack | Python 3.12.10, Flask 3.1.2, Waitress 3.0.2, SQLite 3, HTML/CSS/JS sem frameworks |
| Empacotamento | PyInstaller 6.16.0, one-folder, sem console |
| Tamanho do ZIP | 15.731.487 bytes (~15,0 MiB) |
| Requisitos | Windows 10/11 x64 (testado em 11), ~150 MB livres estimados; sem admin, sem Python, sem internet |
| Estado de assinatura | Não assinado (`NotSigned`); SignPath Foundation ainda não elegível |
| Demonstração | Projeto fictício “A Última Sessão — Documentário Demonstrativo (Fictício)” |
| Testes | 66 passed, 1 skipped (regressão); 16 aprovados, 0 falhos, 4 não verificados (distribuição); 1 navegador real verificado |
| Capturas | `DISTRIBUICAO/CAPTURAS/` e `REVISAO_CHATGPT/002_JH_STUDIO_DISTRIBUICAO/capturas/` |
| Relatórios | `DISTRIBUICAO/*.md` e `REVISAO_CHATGPT/002_JH_STUDIO_DISTRIBUICAO/` |
| Licença do código | Pendente de decisão de João Victor |

## Checklist antes de publicar no portfólio/GitHub

- [ ] João revisou textos, marca e limites.
- [ ] Licença do projeto escolhida e adicionada.
- [ ] Repositório público criado no GitHub e código enviado.
- [ ] Workflow `build-windows.yml` executado manualmente e logs revisados.
- [ ] Release `v1.0` criado com ZIP, hashes e notas.
- [ ] Assinatura: publicar como **não assinado** ou obter assinatura
      SignPath antes.
- [ ] Link do portfólio só aponta para o release depois de verificar o
      hash baixado.
- [ ] Nenhuma imagem ou texto promete recurso não implementado.
