# Distribuição local para avaliação

**JH Studio 1.2.0 · Windows x64 · 29/12/2026, hora local.** O histórico apontava a versão desktop 1.1.0. Esta edição acrescenta funcionalidades compatíveis e mantém o banco na versão 1. Não houve push, criação de tag remota, release ou publicação.

## Executar

1. Use Windows x64 com o Microsoft Edge WebView2 Runtime. O teste ocorreu em Windows 11. O Python 3.12.10 acompanha o programa. Não há instalador nem necessidade de operar como administrador. FFmpeg e FFprobe não são distribuídos. A inspeção opcional depende de uma versão confiável de FFprobe com protocolo fd.
2. Feche a edição anterior e guarde uma cópia da pasta `%LOCALAPPDATA%\JHStudio` e dos originais importantes. As duas versões do portátil utilizam o mesmo perfil do Windows. Um checkpoint conserva registros da produção e não substitui o backup.
3. Confira a procedência e os hashes. Extraia o ZIP inteiro em uma pasta nova. Abra `JH-Studio\JH-Studio.exe` junto da pasta Recursos internos. Não mova apenas o executável.
4. Na demonstração fictícia, abra a visão geral. Use Ctrl+K para localizar Cenas e Ctrl+B para recolher a navegação. Selecione um trecho com as setas e abra a ficha. Visite Arquivos, compare dois registros em Versões e use uma regra em Validação para conferir as pendências. Revise os dados antes de copiar o relatório. Esc fecha os diálogos e pula a abertura.
5. Aguarde o término ou a confirmação de cancelamento de inventários. Feche a janela para encerrar. Os dados ficam no perfil. Para deixar de usar a edição, guarde o perfil e os originais e retire apenas a pasta extraída que lhe pertence. Para voltar à edição anterior, mantenha os dados salvos e a pasta 1.1.0 separada.

## Material verificado

A pasta `DISTRIBUICAO/1.2.0/` inclui o pacote portátil, a árvore extraída com 1.116 arquivos e 37.418.340 bytes, `SHA256SUMS.txt`, `manifesto_distribuicao.json`, `LEIA-ME.txt`, `INFORMACOES_DA_VERSAO.txt` e `LICENCAS/`. Confira no manifesto os componentes e o hash de cada arquivo. A pasta LICENCAS inclui os textos de terceiros e os avisos de WebView. O autor ainda não escolheu uma licença pública para o código próprio.

| Arquivo | SHA-256 |
|---|---|
| JH-Studio-v1.2.0-Windows-x64.zip | `529a81e35187def676208bc625471c683e0cfd113364ba31ecb117b612d1d916` |
| JH-Studio/JH-Studio.exe | `875e8366416a30dcab8a9b4bc947d8f34e5a47a5e1622cac903ca3cc93fa40b5` |
| manifesto_distribuicao.json | `00621ea2dd547b77032f05afe99b0f9cda788961dc5782d8a3c7f0072e867597` |

O ZIP tem 17.642.728 bytes e o executável tem 5.234.065 bytes. Na pasta que contém o ZIP, o manifesto e a pasta extraída, execute no PowerShell e compare com os três valores acima.

```powershell
Get-FileHash -Algorithm SHA256 .\JH-Studio-v1.2.0-Windows-x64.zip
Get-FileHash -Algorithm SHA256 .\JH-Studio\JH-Studio.exe
Get-FileHash -Algorithm SHA256 .\manifesto_distribuicao.json
Get-AuthenticodeSignature .\JH-Studio\JH-Studio.exe
```

O Windows retornou **NotSigned**. Sem certificado de assinatura disponível, a origem não é atestada por Authenticode. Divergência de hash exige interromper o uso e conferir a fonte. Uma nova montagem terá seus próprios hashes. O comando de build recusa sobrescrever uma edição existente.

## Critérios de decisão

A remontagem corrigiu o índice de licenças e atualizou o horário gravado. O conteúdo restante ficou idêntico byte a byte. O teste automatizado do ZIP final passou em 16 itens, sem falhas. Restam quatro casos de ambiente no registro de testes. A publicação deve ter uma decisão específica sobre autoria, assinatura e licenças, uma nova revisão dos avisos de dependências, verificação em ambiente limpo e autorização explícita. Não distribuir publicamente se surgir uma falha crítica ou alta sem mitigação adequada.
