# Edição desktop

Esta versão abre em janela própria com Microsoft Edge WebView2 Runtime. A abertura aceita Esc. Ctrl+K localiza as seções. Fechar a janela encerra o aplicativo. Nenhuma instalação de Python é necessária. Consulte LEIA-ME.txt e o manifesto atual para os dados do pacote.

A assinatura continua ausente. Os testes no Windows 11 x64 verificaram o aplicativo e o ZIP em pasta temporária, sem Python no PATH. Os hashes da compilação são os de SHA256SUMS.txt.


---

## Histórico da distribuição original antes da mudança para WebView2

# Estado da assinatura digital — JH Studio 1.0.0

## Resumo executivo

- **Estado desta build:** **NÃO ASSINADA** (`Get-AuthenticodeSignature` →
  `NotSigned`). Não há signatário, cadeia de confiança nem timestamp.
- **Certificado público:** não existe certificado de assinatura de código
  disponível, emitido por autoridade reconhecida ou pela SignPath
  Foundation. Nenhum certificado foi comprado ou contratado.
- **Certificado autoassinado:** não foi usado na distribuição pública.
  Também não foi gerado artefato de demonstração autoassinado nesta
  missão, para não instalar certificados no repositório do Windows sem
  necessidade. Os scripts para o processo técnico futuro estão prontos.
- **SignTool:** não está instalado neste computador (Windows SDK não
  encontrado). A verificação local foi feita com
  `Get-AuthenticodeSignature` do PowerShell.
- **SmartScreen:** executar cópias locais recém-geradas (sem
  Mark-of-the-Web) não mostrou bloqueio nos testes automatizados. O
  comportamento de um arquivo baixado da internet **não foi observado**
  e pode incluir aviso do Windows; não há garantia de ausência de avisos.
- **Impacto:** a ausência de assinatura pública não impede o uso local nem
  os testes técnicos do empacotamento, mas reduz a confiança do usuário
  final e a reputação do publicador. O hash SHA-256 ajuda na integridade,
  mas não prova quem publicou.

## A. Certificado autoassinado (desenvolvimento e testes locais)

Um certificado autoassinado é criado pelo próprio desenvolvedor, sem uma
autoridade certificadora. Ele serve para testar o fluxo do SignTool e
pode ser aceito apenas em máquinas onde a raiz seja instalada manualmente
para testes. **Não é confiável por padrão em outros computadores.** O
Windows e o SmartScreen tendem a tratá-lo como desconhecido; não é
equivalente a um certificado público.

Uso permitido: demonstrar o processo técnico em artefato separado, nunca
na distribuição pública. O script `scripts/assinar_distribuicao.ps1` não
cria certificado e recomenda explicitamente não usar autoassinado na
distribuição pública. Nenhum certificado foi instalado no armazenamento
de confiança do Windows.

## B. Certificado de assinatura de código emitido por autoridade confiável

É o que permite ao Windows verificar a identidade do publicador e a
integridade do executável via Authenticode. Opções atuais:

| Opção | Custo/condição | Situação para o JH Studio |
|---|---|---|
| Certificado OV de code signing (CA comercial) | Pago (ordem de US$ 150–300/ano); chave em token/HSM desde 2023 | Não comprado; exige gasto e identidade. Não usar nesta missão. |
| Certificado EV | Pago (US$ 400+/ano); também não ignora mais o SmartScreen automaticamente | Não comprado. |
| Microsoft Artifact Signing (antigo Trusted Signing) | Serviço gerenciado; SKU Basic cerca de US$ 9,99/mês; validação de identidade em alguns dias úteis; certificados de curta duração com timestamp obrigatório | Não contratado; exige gasto e conta Azure. Alternativa futura. |
| SignPath Foundation (código aberto) | Gratuito; certificado emitido para a SignPath Foundation; requisitos rígidos | **Não elegível ainda**; veja a seção específica. |
| Microsoft Store (MSIX) | Microsoft re-assina o pacote; distribuição grátis na Store, sujeita a aceitação e identidade | Alternativa futura; não implementada. |

### Fluxo Authenticode preparado

O comando canônico documentado pela Microsoft é:

```powershell
signtool sign /fd SHA256 /tr http://timestamp.digicert.com /td SHA256 JH-Studio.exe
signtool verify /pa /v JH-Studio.exe
```

O projeto inclui:

- `scripts/assinar_distribuicao.ps1` — localiza o SignTool, exige
  certificado (`-Thumbprint` ou `-Pfx`), assina com SHA-256 e timestamp
  RFC 3161, e executa `verify /pa /v`. Recusa rodar sem certificado.
- `scripts/verificar_assinatura.ps1` — mostra status Authenticode,
  signatário, emissor, thumbprint, validade, cadeia e timestamp; usa
  SignTool se estiver disponível, senão `Get-AuthenticodeSignature`.
- `scripts/build_distribuicao.py --sign-thumbprint <SHA1>` — suporta
  assinatura do `.exe` antes de montar o ZIP. Só deve ser usado quando
  houver certificado legítimo configurado.

Verificação executada nesta build (evidência em
`REVISAO_CHATGPT/002_JH_STUDIO_DISTRIBUICAO/resultados/verificacao_assinatura.txt`):
`Status: NotSigned`, sem signatário e sem timestamp. O script de
assinatura não foi executado porque não há SignTool nem certificado.

## C. Reputação do arquivo e do publicador no SmartScreen

Assinatura e reputação são coisas diferentes. O SmartScreen considera a
reputação do certificado do publicador e a reputação do hash do arquivo.
Um binário novo, mesmo assinado, pode gerar aviso até acumular confiança;
sem assinatura, a reputação do arquivo tende a recomeçar a cada versão.
A Microsoft não publica um limiar exato e não garante que uma assinatura
elimine todos os avisos. Certificados EV não têm mais isenção automática
desde 2024. Alterar o executável depois de assinar invalida a assinatura.
O Smart App Control do Windows 11 pode bloquear arquivos sem reputação
positiva.

**Comportamento observado nesta missão:** execuções locais dos arquivos
gerados (sem Mark-of-the-Web) não apresentaram bloqueio do SmartScreen.
Não foi simulado um download real da internet, nem anexado
`Zone.Identifier` para forçar o SmartScreen. Portanto, não afirmamos que
usuários finais não verão aviso. Recomendação ao usuário: verificar a
origem e o hash SHA-256; não orientar a ignorar alertas às cegas; usar
os canais oficiais da Microsoft se houver suspeita de falso positivo.

## SignPath Foundation — elegibilidade e pendências

A análise foi feita com os termos públicos atuais em
`https://signpath.org/terms` e `https://about.signpath.io/product/open-source`,
além da documentação de conexão GitHub da SignPath. A Fundação não é uma
autoridade certificadora; o certificado é emitido em nome da SignPath
Foundation e a decisão é discricionária.

### Requisitos gerais (todo o projeto)

- Software sem malware/PUP, ativamente mantido, já lançado na forma em
  que será assinado e documentado na página de download.
- Licença **aprovada pela OSI para todos os componentes**, sem
  dupla-licença comercial e sem componentes proprietários (bibliotecas de
  sistema permitidas).
- Origem verificável: o binário deve ser construído de forma reproduzível
  a partir do repositório, em workflow GitHub, com GitHub-hosted runners
  para projetos OSS. A Fundação verifica a origem automaticamente.
- O projeto deve ser dono do código e dos scripts de build; não se
  re-assina binário de upstream (o executável JH-Studio.exe é nosso, mas
  DLLs de terceiros incluídas não são assinadas por esse processo).

### Requisitos adicionais quando o certificado é emitido pela Fundação

- Página inicial do repositório e páginas de download/release com a
  seção “Code signing policy” e o texto exato pedido pela SignPath,
  papéis e membros (Authors/Reviewers/Approvers), e política de
  privacidade ou declaração de não transferência de dados.
- MFA em SignPath e no repositório, papéis explícitos e aprovação manual
  em cada release.
- Desinstalador obrigatório e aviso de mudanças de sistema; para o
  formato portátil, seria preciso esclarecer com a Fundação se a remoção
  da pasta e a remoção opcional da pasta de dados satisfazem a exigência
  ou se será necessário um instalador/desinstalador real.
- Restrições de metadados do artefato (nome do produto, versão coerente).
- A Fundação pode recusar projetos sem “reputação verificável” suficiente
  para programas executáveis; não há critério numérico público.

### Diagnóstico do JH Studio hoje

| Requisito | Situação |
|---|---|
| Código próprio e scripts de build | Atendido |
| Build automatizado no GitHub com origin verification | **Pendente**: ainda não há repositório Git público nem workflow executado |
| Licença OSI aprovada | **Pendente**: João Victor ainda não escolheu a licença do código próprio; não há arquivo `LICENSE` na raiz |
| Repositório público e releases já lançados | **Pendente**: nenhum repositório remoto foi criado nesta missão |
| Página de download e política de assinatura | **Pendente** |
| Privacidade | Facilmente atendível: o aplicativo não transfere dados; falta publicar a declaração |
| MFA e papéis | **Pendente** (depende de conta e repositório) |
| Desinstalador | **Pendente** de definição com a SignPath; o portátil não tem desinstalador |
| Aplicação à Fundação | **Não feita** (não criar contas externas sem autorização) |

**Conclusão:** o JH Studio tem características compatíveis (código aberto
em potencial, build reproduzível, executável próprio, sem telemetria e
sem ferramentas de segurança ofensiva), mas **não está elegível para
aplicar agora** porque faltam licença OSI aprovada, repositório público
com releases, workflow GitHub executado e política de assinatura. Não há
prazo garantido de aprovação.

### Próximos passos para assinatura legítima (sem gasto)

1. João Victor escolher e aprovar uma licença OSI para o código próprio
   (por exemplo MIT ou Apache 2.0) e publicar `LICENSE` na raiz.
2. Criar repositório público no GitHub, com README, documentação,
   política de privacidade (sem transferência de dados), política de
   assinatura e papéis; manter as capturas e notas da versão.
3. Executar o workflow `.github/workflows/build-windows.yml` em
   GitHub-hosted runner e lançar um release de teste; confirmar que o
   build é reproduzível a partir do repositório.
4. Avaliar e resolver o requisito de desinstalador (instalador por
   usuário sem admin, por exemplo, ou orientação aceita pela Fundação).
5. Solicitar adesão em `https://signpath.org/apply` (sem criar conta
   antes de aprovar a decisão) e, se aprovado, configurar o conector
   GitHub e a aprovação manual de release.
6. Integrar a SignPath Action no workflow, assinar o `.exe` em cada
   release, gerar ZIP e hashes depois da assinatura e verificar com
   `scripts/verificar_assinatura.ps1` (SignTool `verify /pa /v`).

## Microsoft Store / MSIX — alternativa futura

A Microsoft Store pode re-assinar pacotes MSIX e não exige comprar
certificado. Exigiria empacotar o aplicativo como MSIX (com extensão de
confiança total para o servidor local), obter identidade de publicador da
Store, aceitar as políticas da Store e passar pela revisão. Não foi
implementado nesta missão por ser um formato adicional e por exigir
conta e decisão do autor. É uma alternativa razoável para distribuição
a usuários comuns depois de o projeto estar publicado e licenciado.

## Recomendação para a versão 1.0 pública

Publicar a versão 1.0 como **não assinada**, informando isso com clareza,
com SHA-256 publicado e instruções de verificação. Não usar certificado
autoassinado para simular confiança. Planejar a assinatura via SignPath
Foundation assim que os pré-requisitos de licença e repositório público
forem atendidos, ou usar Microsoft Artifact Signing/Store se houver
orçamento ou decisão futura.

## Referências oficiais consultadas

- Microsoft Learn — Using SignTool to sign a file:
  https://learn.microsoft.com/en-us/windows/win32/seccrypto/using-signtool-to-sign-a-file
- Microsoft Learn — Time stamping Authenticode signatures:
  https://learn.microsoft.com/en-us/windows/win32/seccrypto/time-stamping-authenticode-signatures
- Microsoft Learn — SignTool:
  https://learn.microsoft.com/en-us/windows/win32/seccrypto/signtool
- Microsoft Learn — Code signing options:
  https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/code-signing-options
- Microsoft Learn — SmartScreen reputation:
  https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/smartscreen-reputation
- Microsoft Learn — What is Artifact Signing:
  https://learn.microsoft.com/en-us/azure/artifact-signing/overview
- SignPath Foundation — termos:
  https://signpath.org/terms e https://signpath.org/apply
- SignPath — código aberto:
  https://about.signpath.io/product/open-source
- SignPath — conector GitHub/origin verification:
  https://docs.signpath.io/trusted-build-systems/github e
  https://docs.signpath.io/origin-verification
