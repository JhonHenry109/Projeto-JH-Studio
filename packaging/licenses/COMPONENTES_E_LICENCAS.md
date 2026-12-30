# Componentes distribuídos e licenças — JH Studio 1.3.0

Esta pasta acompanha o `JH-Studio-v1.3.0-Windows-x64.zip` e a pasta
`DISTRIBUICAO/1.3.0/JH-Studio`. Os textos integrais das licenças disponíveis
estão nos arquivos ao lado. Este documento é um resumo informativo e
não substitui os textos legais.

## Componentes incluídos no pacote

| Componente | Versão | Licença | Uso | Arquivo de licença |
|---|---|---|---|---|
| Python | 3.12.10 | PSF License 2.0 | Interpretador embutido | `Python.txt` |
| Flask | 3.1.3 | BSD-3-Clause | Servidor web local | `Flask.txt` |
| Werkzeug | 3.1.9 | BSD-3-Clause | Base WSGI/HTTP do Flask | `Werkzeug.txt` |
| Jinja2 | 3.1.6 | BSD-3-Clause | Modelos HTML | `Jinja2.txt` |
| MarkupSafe | 3.0.4 | BSD-3-Clause | Escape de HTML | `MarkupSafe.txt` |
| itsdangerous | 2.2.0 | BSD-3-Clause | Sessão assinada | `itsdangerous.txt` |
| click | 8.5.1 | BSD-3-Clause | Dependência do Flask | `click.txt` |
| blinker | 1.9.0 | MIT | Sinais do Flask | `blinker.txt` |
| colorama | 0.4.6 | BSD-3-Clause | Saída/terminal no Windows | `colorama.txt` |
| Waitress | 3.0.2 | ZPL 2.1 | Servidor WSGI no Windows | `Waitress.txt` |
| PyInstaller (bootloader) | 6.16.0 | GPLv2+ com exceção para distribuição de programas não livres | Inicialização do executável | `PyInstaller_bootloader.txt` |
| Tcl/Tk | 8.6 (Python 3.12.10) | Licença estilo BSD (Tcl/Tk) | Mensagens de inicialização | `Tcl_Tk_license.terms` |
| SQLite | embutido no Python 3.12.10 | Domínio público | Banco de dados local | `SQLite_copyright.html` |
| OpenSSL | 3.0.16 (embutido no Python) | Apache 2.0 | Criptografia/hash do Python | `Python_componentes_de_terceiros.html` |
| libffi, Expat, zlib | embutidos no Python 3.12.10 | MIT / MIT / zlib | Bibliotecas nativas do Python | `Python_componentes_de_terceiros.html` |
| bzip2 / libbzip2 | embutido no Python 3.12.10 | Estilo BSD (4 cláusulas) | Compressão | `BZip2.txt` |
| XZ Utils / liblzma | embutido no Python 3.12.10 | 0BSD (liblzma) | Compressão | `XZ_Utils_COPYING.txt` |
| mpdecimal | embutido no Python 3.12.10 | BSD-2-Clause | Aritmética decimal | `mpdecimal.txt` |
| Microsoft Visual C++ Runtime / Universal CRT (`VCRUNTIME140*.dll`, `ucrtbase.dll`, DLLs `api-ms-win-*`) | 14.x | Termos de redistribuição do Microsoft Visual Studio / Windows SDK | Bibliotecas de execução exigidas pelo Python e pelo Windows | Incluídas como componentes redistribuíveis da Microsoft; consulte os termos oficiais em https://visualstudio.microsoft.com/licensing/ e https://learn.microsoft.com/cpp/windows/universal-crt-deployment |

As bibliotecas de terceiros referidas em `Python_componentes_de_terceiros.html`
são as que acompanham a compilação oficial do Python 3.12.10 para Windows.
Os arquivos `Tcl_Tk_license.terms`, `BZip2.txt`, `XZ_Utils_COPYING.txt`,
`mpdecimal.txt` e `SQLite_copyright.html` foram incluídos para cobrir
componentes nativos que não aparecem naquele HTML.

## Ferramentas de build (NÃO incluídas no pacote final)

| Ferramenta | Versão | Licença | Observação |
|---|---|---|---|
| PyInstaller | 6.16.0 | GPLv2+ com exceção de bootloader | Usado para gerar o executável; o bootloader faz parte do `.exe` e sua licença está em `PyInstaller_bootloader.txt` |
| Pillow | 13.0.0 | MIT-CMU | Usado apenas para gerar o ícone; não é importado nem incluído no pacote |
| pytest | 9.2.0 | MIT | Apenas testes de desenvolvimento |
| Playwright | 1.66.1 | Apache 2.0 | Apenas testes de interface com Edge headless |

## FFmpeg e FFprobe — NÃO incluídos

A compilação local usada durante o desenvolvimento foi
`ffprobe 9.0.2-full_build-www.gyan.dev`, Windows x64, estática, marcada
pelo empacotador como **GPLv3** e construída com dezenas de bibliotecas
de terceiros (por exemplo libx264, libx265, libaom, libvpx, libass e
outras). O site do empacotador informa a licença, mas não oferece, junto
com o binário, o pacote completo de código-fonte correspondente e os
scripts de compilação dessa combinação específica.

Para redistribuir esse binário seria necessário cumprir as obrigações
do GPLv3 para o binário e para as bibliotecas estáticas vinculadas,
incluindo a oferta do código-fonte correspondente exato. O binário também
tem cerca de 218 MB, o que aumentaria muito o tamanho da distribuição.
Por isso, **FFprobe e FFmpeg não são redistribuídos nesta versão**.

O JH Studio funciona sem eles; a inspeção de metadados de mídia fica
como "não verificado". Um usuário que já possua uma cópia licenciada do
FFprobe pode colocá-la em `Recursos internos\bin\ffprobe.exe` por conta
própria. Nenhuma licença de terceiros é alterada por esse uso opcional.

Se no futuro o projeto quiser incluir FFprobe, a opção mais limpa é usar
uma compilação LGPL com o código-fonte correspondente e os avisos
publicados junto com o release, ou orientar a instalação separada pelo
usuário.

## Fontes tipográficas e ícones

- Nenhum arquivo de fonte é redistribuído. A interface usa fontes do
  sistema operacional (por exemplo Segoe UI, com alternativas genéricas).
- O ícone `jh_studio.ico` e o favicon SVG foram criados para o projeto.
- O monograma JH é desenhado por geometria vetorial própria, sem arquivos de fonte.

## Licença do código próprio do JH Studio

A licença pública do código-fonte próprio ainda **não foi definida** por
João Victor. Não há `LICENSE` na raiz do projeto nesta missão. Até que o
autor escolha uma licença (por exemplo MIT, Apache 2.0 ou GPL), o código
próprio permanece sem licença pública definitiva, e essa escolha é
pré-requisito para a assinatura gratuita pela SignPath Foundation.

## Janela desktop

A janela usa pywebview 6.2.1 com pythonnet e o Microsoft Edge WebView2 Runtime instalado no Windows. O motor do sistema não é distribuído no ZIP. Consulte os avisos disponíveis em `WEBVIEW_LICENCAS.md` e as versões no manifesto externo.
