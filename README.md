<p align="center">
  <img src="packaging/assets/jh_studio.png" width="108" height="108" alt="Monograma JH Studio">
</p>

<h1 align="center">JH Studio</h1>

<p align="center">Organize roteiros, cenas e arquivos de vídeo no Windows. Retome uma produção de onde parou e faça cortes rápidos sem alterar os originais.</p>

<p align="center">
  <strong><a href="https://github.com/JhonHenry109/Projeto-JH-Studio/releases/download/v1.3.0/JH-Studio-v1.3.0-Windows-x64.zip">Baixar para Windows x64 · v1.3.0</a></strong>
  &nbsp; · &nbsp; <a href="https://github.com/JhonHenry109/Projeto-JH-Studio/releases/tag/v1.3.0">Notas da versão</a>
  &nbsp; · &nbsp; <a href="https://github.com/JhonHenry109/Projeto-JH-Studio/releases/download/v1.3.0/SHA256SUMS.txt">SHA-256</a>
</p>

![Linha do tempo do projeto fictício A Última Sessão, com duração e estado de cada cena](docs/imagens/cenas-1.3.0.png)

## Primeiros passos

1. Baixe o [ZIP portátil](https://github.com/JhonHenry109/Projeto-JH-Studio/releases/download/v1.3.0/JH-Studio-v1.3.0-Windows-x64.zip) e confira o [SHA-256](https://github.com/JhonHenry109/Projeto-JH-Studio/releases/download/v1.3.0/SHA256SUMS.txt). O executável ainda não tem assinatura digital.
2. Extraia a pasta inteira em um diretório novo. Abra `JH-Studio\JH-Studio.exe` junto da pasta `Recursos internos`. O Python já vem incluído. A janela usa o Microsoft Edge WebView2 Runtime.
3. Explore o documentário fictício **A Última Sessão** ou crie uma produção em **Projetos**. A demonstração tem pendências intencionais para você experimentar a validação.
4. Em **Arquivos**, escolha a pasta da produção e atualize o inventário. Em **Cenas**, abra a ficha de um plano para associar os arquivos.

**Para atualizar**, feche a versão anterior e guarde uma cópia de `%LOCALAPPDATA%\JHStudio` e dos originais. A nova edição reutiliza o banco do mesmo perfil do Windows. O inventário registra referências aos arquivos da produção.

## Corte rápido

Em **Cenas**, selecione um plano e clique em **Cortar vídeo**. Arraste as marcas, informe os segundos ou use **I** e **O** durante a reprodução. Escolha **Manter só o trecho** para extrair a seleção ou **Remover o trecho** para unir as partes restantes.

![Corte rápido com seleção de intervalo, prévia e duração da cópia MP4](docs/imagens/corte-1.3.0.png)

Confira a prévia e clique em **Salvar cópia MP4**. A cópia fica em `Cortes JH` dentro do projeto e já aparece vinculada à cena. O vídeo de origem, as demais associações e os tempos do roteiro permanecem intactos.

O corte precisa de **FFmpeg e FFprobe** da mesma instalação no PATH, com suporte ao protocolo `fd`, H.264 via libx264 e AAC. Essas ferramentas são opcionais para organizar a produção e ficam fora do ZIP. Veja o [guia de corte](docs/CORTES.md) para detalhes sobre formatos, áudio e limitações da prévia.

## Da preparação à entrega

| Área | Como usar |
| --- | --- |
| Visão geral | Retome o último projeto e localize a cena atualizada mais recentemente, o último inventário e as pendências. |
| Roteiros e cenas | Importe referências em SRT, TXT ou Markdown, pesquise trechos e percorra as cenas por ordem de início. |
| Arquivos | Filtre por tipo e disponibilidade, identifique ausências e calcule hashes em segundo plano. É possível cancelar antes da gravação. |
| Versões e checkpoints | Compare dois registros por caminho e hash. Consulte o estado da produção em cada marco. Checkpoints não substituem cópias de segurança. |
| Renderizações | Registre manualmente o estado das saídas. A inspeção de mídia com FFprobe é opcional. |
| Validação e relatórios | Filtre ocorrências por regra e exporte Markdown, JSON ou texto de contexto para IA. Revise o conteúdo e os caminhos antes de compartilhar. |

**Atalhos** · `Ctrl+K` busca uma seção, `Ctrl+B` recolhe a barra, `←` e `→` percorrem as cenas e `Esc` fecha painéis ou pula a abertura. Em **Preferências**, escolha densidade e movimento completo, equilibrado, econômico ou reduzido.

## Dados locais

A janela usa um serviço em `127.0.0.1` e um banco SQLite local. O Studio funciona sem conta e gera o contexto para IA no computador. O texto só é compartilhado se você decidir enviá-lo. Use pastas e mídias de confiança. O serviço é destinado a um único usuário e deve permanecer restrito à máquina.

## Desenvolvimento

O projeto usa Python 3.12, Flask, Waitress, SQLite, pywebview, Jinja, CSS e JavaScript. Para iniciar pelo código no Windows com o Edge WebView2 instalado, use `setup.bat` e `iniciar.bat` ou execute na raiz do repositório os comandos abaixo.

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe scripts\init_db.py
.venv\Scripts\python.exe scripts\seed_demo.py
.venv\Scripts\python.exe run.py
```

O modo de desenvolvimento usa `instance/` por padrão. A demonstração é opcional. Para executar a suíte com Edge e Playwright, use um ambiente de teste e rode os comandos abaixo.

```powershell
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe -m pytest -q -rs
```

A edição 1.3.0 passou em **87 testes** no Windows 11. Um teste de link simbólico foi ignorado por falta de permissão do sistema. Consulte o [relatório de testes](docs/RELATORIO_DE_TESTES.md) para ver a cobertura do portátil e os cenários pendentes.

## Documentação

- [Instalação](docs/GUIA_DE_INSTALACAO.md) · [Cortes](docs/CORTES.md) · [Limitações conhecidas](docs/LIMITACOES_CONHECIDAS.md)
- [Arquitetura](docs/ARQUITETURA.md) · [Banco de dados](docs/BANCO_DE_DADOS.md) · [API local](docs/ROTAS_API.md)
- [Compilação e distribuição](docs/BUILD_E_DISTRIBUICAO.md) · [Histórico de versões](https://github.com/JhonHenry109/Projeto-JH-Studio/releases) · [Licenças dos componentes](packaging/licenses/COMPONENTES_E_LICENCAS.md)
- [Guia de aprendizado](docs/GUIA_DE_APRENDIZADO.md) · [Registro da participação da IA](docs/REGISTRO_PARTICIPACAO_IA.md)

Projeto de João Victor, desenvolvido com assistência de IA. A licença pública do código próprio ainda não foi definida.
