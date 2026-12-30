# Guia de instalação e execução

Para o [portátil 1.3.0](https://github.com/JhonHenry109/Projeto-JH-Studio/releases/tag/v1.3.0), escolha o ZIP Windows x64 da versão. Verifique o [SHA-256](https://github.com/JhonHenry109/Projeto-JH-Studio/releases/download/v1.3.0/SHA256SUMS.txt). Extraia a pasta inteira em uma pasta nova e abra `JH-Studio\JH-Studio.exe`. O executável não tem assinatura digital. A janela usa o WebView2 Runtime e o Python acompanha o pacote. Consulte o [guia de cortes](CORTES.md) para os requisitos opcionais de FFmpeg e FFprobe.

Antes de atualizar, feche o Studio e guarde uma cópia de `%LOCALAPPDATA%\JHStudio` e dos originais. A edição portátil usa o mesmo perfil de dados das edições anteriores.

## Execução a partir do código e histórico

O procedimento de navegador externo nas instruções antigas pertence ao histórico do projeto.

Este guia descreve como preparar, iniciar, testar e encerrar o JH Studio no Windows. Os comandos usam caminhos relativos à raiz do repositório.

## 1. Requisitos

| Item | Necessidade | Observação |
| --- | --- | --- |
| Windows 10/11 | Obrigatório | Atalhos `.bat` incluídos; o sistema também roda por comandos manuais. |
| Python 3.12 | Obrigatório | Testado com Python 3.12.10. O ambiente virtual fica em `.venv/`. |
| Microsoft Edge | Opcional | Necessário apenas para os testes de interface em navegador. |
| FFmpeg/FFprobe | Opcional | Recomendado. Sem FFprobe, o inventário básico continua funcionando; metadados e FPS ficam como Não verificado. |
| Internet | Apenas na instalação | `pip install` baixa as dependências. A execução do sistema é offline. |

O sistema não precisa de Node.js, banco externo, conta em nuvem, API paga ou GPU.

## 2. Instalação rápida com scripts

Na pasta do projeto, execute:

```bat
setup.bat
```

O script:

1. cria o ambiente virtual `.venv` com `py -3.12` (ou `python` como alternativa);
2. instala as dependências de execução de `requirements.txt`;
3. inicializa `instance/jh_studio.sqlite3` com o esquema versão 1;
4. mostra o comando para instalar as dependências de testes.

Para iniciar:

```bat
iniciar.bat
```

O script inicializa o banco (operação idempotente) e sobe o servidor em `http://127.0.0.1:5000`. Pressione `Ctrl+C` ou feche a janela para encerrar.

## 3. Instalação manual (PowerShell, cmd ou Git Bash)

### 3.1 Criar o ambiente virtual

PowerShell/cmd:

```bat
py -3.12 -m venv .venv
```

Se `py` não existir:

```bat
python -m venv .venv
```

### 3.2 Instalar dependências

Somente execução:

```bat
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Execução + testes:

```bat
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

Versões fixadas:

- `Flask==3.1.2` (execução);
- `pytest==8.4.2` (testes);
- `playwright==1.66.1` (testes de interface; usa o Edge instalado, sem baixar navegador).

O arquivo `requirements-dev.txt` inclui `requirements.txt`.

### 3.3 Inicializar o banco de dados

```bat
.venv\Scripts\python.exe scripts\init_db.py
```

Saída esperada (exemplo): caminho do banco, versão do esquema (`1`) e quantidade de projetos. O comando pode ser repetido sem apagar dados.

### 3.4 Carregar o projeto demonstrativo (opcional)

Pela interface: abra **Projetos** e clique em **Carregar projeto demonstrativo**.

Ou por linha de comando:

```bat
.venv\Scripts\python.exe scripts\seed_demo.py
```

O comando é idempotente: se o projeto demonstrativo já existir, informa que nada foi alterado. Os arquivos fictícios ficam em `demo/projeto_demonstracao/`. Para recriá-los com FFmpeg:

```bat
.venv\Scripts\python.exe scripts\gerar_assets_demo.py
```

### 3.5 Iniciar o servidor

```bat
.venv\Scripts\python.exe run.py
```

Saída esperada:

```text
JH Studio iniciado em http://127.0.0.1:5000
Pressione Ctrl+C para encerrar.
```

Acesse `http://127.0.0.1:5000` no navegador. O servidor escuta apenas em loopback (`127.0.0.1`) e roda com `debug=False` e sem recarregador automático.

Para usar outra porta:

```bat
set JH_STUDIO_PORT=5050
.venv\Scripts\python.exe run.py
```

(PowerShell: `$env:JH_STUDIO_PORT=5050`.)

### 3.6 Encerrar

No terminal do servidor, pressione `Ctrl+C`. Os dados já gravados permanecem em `instance/jh_studio.sqlite3`. Ao reiniciar, o esquema é verificado e os dados continuam disponíveis.

## 4. Executar os testes

Suíte completa (inclui interface, se Playwright e Edge estiverem disponíveis):

```bat
.venv\Scripts\python.exe -m pytest -q
```

Somente testes de back-end, sem abrir navegador:

```bat
.venv\Scripts\python.exe -m pytest -q --ignore=tests/test_ui.py
```

Somente testes de interface:

```bat
.venv\Scripts\python.exe -m pytest -q tests/test_ui.py
```

Os testes usam bancos e pastas temporárias; não alteram `instance/jh_studio.sqlite3` nem os arquivos de `demo/`. Se Playwright ou Edge não estiverem disponíveis, `tests/test_ui.py` é pulado automaticamente com uma mensagem explicativa.

Para gerar novamente as capturas reais (banco temporário + projeto demonstrativo):

```bat
.venv\Scripts\python.exe scripts\capturar_telas.py
```

As imagens são gravadas em `REVISAO_CHATGPT/001_JH_STUDIO_MVP/capturas/`.

## 5. Configuração por variáveis de ambiente

| Variável | Padrão | Descrição |
| --- | --- | --- |
| `JH_STUDIO_PORT` | `5000` | Porta usada por `run.py` em `127.0.0.1`. |
| `JH_STUDIO_DATABASE` | `instance/jh_studio.sqlite3` | Caminho do arquivo SQLite. |
| `JH_STUDIO_FFPROBE` | `ffprobe` | Nome ou caminho do executável FFprobe. |
| `JH_STUDIO_NO_BROWSER` | vazio | Defina `1` para não abrir o navegador automaticamente (desenvolvimento e distribuição). |
| `JH_STUDIO_DATA_DIR` | vazio | Pasta de dados usada pela distribuição (`banco/`, `config/`, `logs/`, `demo/`, `temp/`). Vazio = `%LOCALAPPDATA%\JHStudio`. |
| `JH_STUDIO_DEMO_DIR` | vazio | Pasta dos arquivos fictícios da demo (o padrão é a demo embutida ou `demo/projeto_demonstracao`). |

Configurações internas fixas na fábrica (`app/__init__.py`): limite de upload HTTP de 2 MB, roteiro de até 512 KB, timeout do FFprobe de 15 s, até 20.000 arquivos e 16 níveis de profundidade no inventário, blocos de hash de 1 MiB.

## 5A. Usar a versão portátil (sem Python)

1. Extraia `DISTRIBUICAO/JH-Studio-v1.0-Windows-x64.zip` para uma pasta com permissão de escrita (por exemplo, dentro de Documentos ou Área de Trabalho). Não precisa de administrador; não execute direto de dentro do ZIP.
2. Abra a pasta `JH-Studio` e execute `JH-Studio.exe`. Mantenha `Recursos internos/` junto do executável. Não há janela de console; aparece a janela de controle.
3. Aguarde o estado **Disponível**. O navegador padrão abre com `http://127.0.0.1:<porta>`; se não abrir, use **Abrir aplicativo**.
4. Use o sistema normalmente. Para fechar, use **Encerrar aplicativo** na janela de controle ou feche essa janela; o servidor e a porta são liberados.
5. Dados do usuário: `%LOCALAPPDATA%\JHStudio` (`banco`, `config`, `logs`, `demo`, `temp`). A demonstração fictícia é carregada só na primeira execução com banco vazio; reinícios não duplicam dados.
6. Se outra instância do JH Studio 1.0 estiver aberta, o novo executável abre o navegador na instância existente e sai. Se a porta 5000 estiver com outro programa, o app usa a próxima porta livre (5000–5020) sem encerrar o outro programa.
7. FFprobe é opcional e não vem no pacote. Para inspeção de mídia, coloque um `ffprobe.exe` licenciado em `JH-Studio\Recursos internos\bin\ffprobe.exe` (caminho não testado com binário real nesta missão).
8. O executável é **não assinado** (`NotSigned`); o SmartScreen pode avisar. Leia `DISTRIBUICAO/ESTADO_ASSINATURA_DIGITAL.md` e `DISTRIBUICAO/LEIA-ME.txt`.

Guia completo do usuário: `DISTRIBUICAO/LEIA-ME.txt`. Build, testes e publicação: `docs/BUILD_E_DISTRIBUICAO.md`.

## 6. Como usar em uma apresentação

1. Inicie o sistema e abra **Projetos** → **Carregar projeto demonstrativo**.
2. Abra **Visão geral** para mostrar indicadores, gráficos, alertas e atividades reais.
3. Percorra **Cenas** (16 cenas, filtros, estados e cobertura das sequências), **Roteiros e legendas** (importe `demo/projeto_demonstracao/07_legendas/cena_01.srt` para ver blocos e “Usar como referência”), **Arquivos** (filtros, FFprobe, hashes em segundo plano), **Versões**, **Checkpoints** (detalhes e verificação), **Renderizações**, **Validação** (13 ocorrências intencionais) e **Relatórios e IA** (Markdown, JSON e “GERAR CONTEXTO PARA IA”).
4. Para remover a demonstração: **Projetos** → **Remover dados demonstrativos**. Outros projetos e os arquivos de `demo/` não são afetados.

## 7. Solução de problemas

| Sintoma | Causa provável | Solução |
| --- | --- | --- |
| `Ambiente virtual nao encontrado` | `iniciar.bat` rodou antes do `setup.bat`. | Execute `setup.bat` ou crie `.venv` manualmente. |
| Porta 5000 ocupada | Outro processo está usando a porta. | Use `set JH_STUDIO_PORT=5050` antes de iniciar. |
| FFprobe indisponível | Não está no `PATH`. | Instale o FFmpeg ou defina `JH_STUDIO_FFPROBE` com o caminho completo do `ffprobe.exe`. O inventário básico continua funcionando. |
| Testes de interface pulados | Playwright ou Edge ausente. | Instale `requirements-dev.txt` e confirme o Edge em `C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe`. |
| Teste de symlink pulado | Windows sem permissão para criar link simbólico. | É uma limitação do ambiente de teste; não afeta a aplicação. |
| Projeto demonstrativo já carregado | `seed_demo.py` ou a interface já o cadastraram. | Use **Remover dados demonstrativos** em Projetos antes de carregar novamente. |
| Recriar o banco local do zero | Dados de teste indesejados. | Pare o servidor e apague `instance/jh_studio.sqlite3`, `-wal` e `-shm`. Em seguida rode `iniciar.bat` e recarregue a demonstração. Isso apaga os projetos locais. |

## 8. Preparação para publicação futura

- O `.gitignore` exclui `.venv/`, caches, `instance/*` (exceto `.gitkeep`), bancos `*.sqlite3`, `instance/secret_key`, `.freebuff/` e logs.
- Não há credenciais nem caminhos absolutos obrigatórios no código. Os scripts `.bat` usam `%~dp0`.
- O banco real e o segredo de sessão não devem ser enviados ao GitHub.
- Nenhum repositório remoto foi criado e nenhum `git push` foi executado nesta missão.
