# Build e distribuição — JH Studio 1.2.0

A montagem atual cria `build/1.2.0/` e `DISTRIBUICAO/1.2.0/`. O script recusa um destino já preenchido. Preserve a edição verificada e use uma cópia de trabalho limpa para uma nova compilação. No Windows x64 com Python 3.12 e o ambiente virtual ativo do projeto, execute na raiz os comandos abaixo.

```powershell
.venv\Scripts\python.exe -m pip install -r requirements-build.txt -r requirements-dev.txt
.venv\Scripts\python.exe -m pip check
.venv\Scripts\python.exe -m pytest -q -rs
.venv\Scripts\python.exe scripts\build_distribuicao.py
.venv\Scripts\python.exe scripts\testar_distribuicao.py
Get-FileHash -Algorithm SHA256 .\DISTRIBUICAO\1.2.0\JH-Studio-v1.2.0-Windows-x64.zip
```

Compare cada montagem com o manifesto que ela gerou. O carimbo de data e hora pode mudar os hashes. Veja o [registro da distribuição verificada](EXP-002/RELATORIO_RELEASE.md). O fluxo remoto é manual e não foi acionado.

---

# Arquivo histórico da edição 1.1.0

As instruções e os hashes a seguir pertencem à montagem anterior. Não os use para publicar ou verificar a edição 1.2.0.

Este guia descreve como gerar, testar e publicar a distribuição portátil
Windows x64 do JH Studio. O processo foi executado localmente na Missão
002; o workflow do GitHub Actions foi criado, mas **não foi executado no
GitHub** porque o repositório local ainda não tem remoto.

## 1. Pré-requisitos (máquina de build)

- Windows x64 com Python 3.12.10 e o `.venv` do projeto.
- Dependências de build e teste:
  ```powershell
  .venv\Scripts\python.exe -m pip install -r requirements-build.txt -r requirements-dev.txt
  ```
  `requirements-build.txt` contém `PyInstaller==6.16.0` e `Pillow==13.0.0`
  (Pillow é usado apenas para gerar o ícone). `requirements-dev.txt` contém
  pytest e Playwright para a regressão e para o teste de interface do pacote.
- Microsoft Edge instalado (usado nos testes com Playwright/`channel="msedge"`).
- FFprobe/FFmpeg **não** são necessários para o build e não são incluídos.

## 2. Gerar o build

```powershell
.venv\Scripts\python.exe scripts\build_distribuicao.py
```

O script `scripts/build_distribuicao.py`:

1. gera o ícone `packaging/assets/jh_studio.ico`/`.png` com Pillow, se preciso;
2. chama o PyInstaller com `packaging/JH-Studio.spec` (one-folder, sem
   console, x64, versão 1.1.0, nome `JH-Studio.exe`);
3. monta `DISTRIBUICAO/JH-Studio/` com `Recursos internos/` (runtime,
   Flask, Waitress, SQLite, Tcl/Tk, templates, estáticos), `LEIA-ME.txt` e
   `LICENCAS/`;
4. gera `JH-Studio-v1.1.0-Windows-x64.zip` (datas fixas no ZIP; a pasta e o
   executável são a fonte);
5. gera `DISTRIBUICAO/manifesto_distribuicao.json`, `SHA256SUMS.txt` e
   `INFORMACOES_DA_VERSAO.txt`.

Opções:

| Opção | Efeito |
| --- | --- |
| `--skip-build` | Reaproveita `build/pyinstaller-dist/` e remonta pasta/ZIP/manifesto. Use só quando apenas textos externos (docs, licenças, LEIA-ME) mudarem. **Não** use se `app/`, `packaging/` ou o spec mudarem. |
| `--sign-thumbprint <SHA1>` | Tenta assinar o `JH-Studio.exe` com um certificado confiável já instalado, via `signtool.exe` (Windows SDK). Sem certificado, o build continua **não assinado**. |

Observações:

- **O build não é reproduzível byte a byte.** A data/hora UTC de compilação
  entra em `INFORMACOES_DA_VERSAO.txt` e no manifesto; por isso cada rebuild
  muda o hash do ZIP (e, se o PyInstaller rodar, o do `.exe`). Registre os
  hashes da versão que for publicada.
- `SHA256SUMS.txt` é gravado com quebra de linha LF (`\n`) para funcionar
  com `sha256sum -c` no Git Bash. No PowerShell use
  `Get-FileHash -Algorithm SHA256`.
- O `.exe` de entrada (`JH-Studio.exe`, ~4,2 MiB) é um carregador do
  PyInstaller; o runtime real fica em `Recursos internos/`. Não copie só o
  `.exe` para outro lugar: ele precisa da pasta `Recursos internos/`.
- `PyInstaller` e `Pillow` não são redistribuídos. As licenças de terceiros
  estão em `LICENCAS/` (geradas a partir de `packaging/licenses/`).

## 3. Testar a distribuição

```powershell
.venv\Scripts\python.exe scripts\testar_distribuicao.py
```

O harness `scripts/testar_distribuicao.py`:

- extrai o ZIP para uma pasta temporária com espaços e acentos;
- usa `LOCALAPPDATA`, `APPDATA`, `USERPROFILE` e `TEMP` temporários e
  `PATH=C:\Windows\System32;C:\Windows` (sem Python/FFprobe);
- inicia o `JH-Studio.exe` real com `JH_STUDIO_NO_BROWSER=1`;
- valida hash/tamanho/metadados PE, ausência de dados privados, banco,
  demo, páginas, API, CSRF, loopback, falta de elevação, interface em Edge
  headless, instância existente, persistência, conflito de porta com
  serviço estranho, encerramento seguro, inventário/hash e desempenho;
- grava `REVISAO_CHATGPT/002_JH_STUDIO_DISTRIBUICAO/resultados/testes_distribuicao.json`,
  `.txt` e logs em `resultados/logs/`.

Opção: `--zip <caminho>` testa outro ZIP. O harness **não** encerra
processos de terceiros; se a porta 5000 estiver ocupada, usa a próxima
livre. Ele limpa as pastas temporárias que criou.

Resultado local da versão final (execução `2026-12-27T00:25:13Z`):
**16 aprovados, 0 falhos, 4 não verificados**. Os 4 não verificados são
limitações reais do ambiente de teste (Windows Sandbox/VM limpa, rede
fisicamente desligada, Windows 10/outro usuário real e confirmação visual
do navegador dentro do harness). A abertura real do navegador padrão foi
verificada em teste separado na versão final: Brave aberto com o título
“Visão geral · JH Studio - Brave”, código de saída 0
(`resultados/navegador_padrao.txt`).

### Testes de regressão

```powershell
.venv\Scripts\python.exe -m pytest -q --disable-warnings -rs
```

Resultado local final: **66 passed, 1 skipped** (o skip é o link simbólico
em `tests/test_projects.py`, não permitido no Windows deste ambiente).
Inclui os 8 testes de UI em Edge headless e os 7 testes de
`tests/test_desktop_support.py`.

## 4. Integridade e hashes

Na pasta `DISTRIBUICAO/`:

```bash
sha256sum -c SHA256SUMS.txt
```

No PowerShell:

```powershell
Get-FileHash -Algorithm SHA256 .\DISTRIBUICAO\JH-Studio-v1.1.0-Windows-x64.zip
Get-FileHash -Algorithm SHA256 .\DISTRIBUICAO\JH-Studio\JH-Studio.exe
```

Os hashes desta versão estão em [SHA256SUMS.txt](../DISTRIBUICAO/SHA256SUMS.txt).
Confira o manifesto do pacote após cada compilação.

Se você reconstruir a distribuição, **atualize os hashes** nos documentos
que os citam (`NOTAS_DA_VERSAO.md`, `INFORMACOES_DA_VERSAO.txt` gerado e
os relatórios de revisão) e rode novamente o harness antes de publicar.

## 5. Assinatura digital

Estado atual: **não assinado** (`NotSigned`). Não há certificado público,
conta SignPath, SignTool instalado nem repositório público. Leia
`DISTRIBUICAO/ESTADO_ASSINATURA_DIGITAL.md` para a análise completa.

Scripts preparados (validados sintaticamente, não executados com
certificado):

```powershell
# Verificar (não altera nada)
.\scripts\verificar_assinatura.ps1 -Caminho .\DISTRIBUICAO\JH-Studio\JH-Studio.exe

# Assinar quando houver certificado confiável e SignTool (Windows SDK)
.\scripts\assinar_distribuicao.ps1 -Caminho .\DISTRIBUICAO\JH-Studio\JH-Studio.exe -Thumbprint <SHA1>
# ou com PFX
.\scripts\assinar_distribuicao.ps1 -Caminho .\DISTRIBUICAO\JH-Studio\JH-Studio.exe -Pfx .\certificado.pfx -PfxPassword (Get-Content .\senha.txt)
```

Depois de assinar, gere novamente ZIP, manifesto e hashes (o hash do
`.exe` muda), rode o harness e só então publique. Nunca use certificado
autoassinado na distribuição pública e nunca grave senha/PFX no
repositório. O caminho recomendado é passar `--sign-thumbprint` ao build:
o script assina o executável já copiado para `DISTRIBUICAO/JH-Studio/`
**antes** de gerar o ZIP e o manifesto. Não assine manualmente depois do
build: um `--skip-build` seguinte copia de novo o executável não assinado
de `build/pyinstaller-dist/` e sobrescreve a assinatura.

### SignPath Foundation

Ainda **não elegível**: falta licença OSI própria, repositório público,
release e workflow executado no GitHub, além de política de assinatura e
desinstalador definidos. Quando esses pré-requisitos existirem, o passo de
assinatura deve ser feito pelo fluxo do SignPath (não por segredo local no
workflow). Até lá, a distribuição deve ser tratada como **não assinada** e
o SmartScreen pode exibir aviso.

## 6. Workflow do GitHub Actions

Arquivo: `.github/workflows/build-windows.yml`.

- Disparo apenas manual (`workflow_dispatch`).
- Permissão `contents: read`; sem segredos; sem publicação de release.
- Passos: checkout, Python 3.12, instalar dependências, `pytest`, build,
  harness da distribuição e upload do ZIP/manifesto/relatórios como
  artefato temporário do Actions (14 dias).
- **Não foi executado no GitHub.** O repositório local ainda não tem `.git`
  nem remoto. Quando João criar o repositório público e enviar o código,
  rode o workflow manualmente e confira os logs antes de usar o artefato.
- O artefato gerado no GitHub terá hashes diferentes dos locais (data de
  compilação e ambiente do runner). Não publique dois builds como se fossem
  o mesmo arquivo.

## 7. Publicação (procedimento manual futuro)

1. Revisar código, conteúdo, marca e escolher a licença do projeto
   (pendente com João).
2. Confirmar a política de privacidade e o texto de licença em `LICENCAS/`.
3. Rodar build e harness localmente; opcionalmente rodar o workflow manual.
4. Se houver assinatura legítima, assinar, remontar ZIP/manifesto e testar.
5. Criar a tag/release `v1.1.0` no GitHub (manual) com:
   `JH-Studio-v1.1.0-Windows-x64.zip`, `SHA256SUMS.txt`,
   `NOTAS_DA_VERSAO.md`, `LEIA-ME.txt`, `LICENCAS/` e hashes no texto.
6. Publicar o link no portfólio somente depois de revisar os materiais de
   `REVISAO_CHATGPT/002_JH_STUDIO_DISTRIBUICAO/MATERIAIS_PORTFOLIO.md`.
7. Não anunciar como assinado, “certificado”, “instalador”, “online” ou
   “sem limitações” enquanto isso não for verdade.

## 8. Solução de problemas

- **`PyInstaller` não encontrado:** instale `requirements-build.txt` no
  `.venv`; não use o Python global.
- **Arquivo em uso ao reconstruir:** feche instâncias do `JH-Studio.exe`
  (incluindo a janela do Studio). O build não encerra processos de
  terceiros.
- **Harness falha na porta 5000/5001:** verifique se há outro JH Studio
  antigo; ele é ignorado se não tiver identidade nova, mas o teste precisa
  das portas 5001/5002 livres para o cenário de conflito.
- **`sha256sum -c` reclama de `\r`:** o arquivo foi editado no Windows e
  virou CRLF; regenere com o build (LF) ou use `dos2unix`.
- **`NotSigned` ao verificar:** esperado nesta versão; não é falha de
  integridade do hash.
- **FFprobe:** não incluído; consulte `LICENCAS/COMPONENTES_E_LICENCAS.md`.

## Revisão desktop

O executável abre em janela própria com pywebview e o runtime WebView2 do Windows. Esta edição substitui a antiga janela Tk e a abertura automática do navegador. O serviço e os dados continuam locais. O runtime do Windows deve estar presente. Ctrl+K abre a busca de seções. As medições e hashes da versão anterior permanecem históricos. Confira os valores atuais em DISTRIBUICAO/SHA256SUMS.txt.
