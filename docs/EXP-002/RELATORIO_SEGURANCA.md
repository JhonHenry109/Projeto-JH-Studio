# Revisão defensiva de segurança

A revisão cobriu o JH Studio e sua preparação local para Windows. O método combinou leitura de código e configuração, busca por padrões com supressão de valores, consulta de versões, testes de comportamento e inspeção do pacote. Os resultados descrevem as amostras verificadas em 29/12/2026. Não se atribuiu nota de segurança.

## Exposição e privacidade

A busca inicial percorreu 9.564 arquivos locais, 7.258 entradas compactadas e 775 entradas internas adicionais. No histórico Git disponível foram examinados 1.276 objetos de conteúdo e 2.515 entradas compactadas, além de 310 aninhadas. São contagens de ocorrências, com duplicações. O procedimento local excluiu instância privada, ambientes virtuais, caches e arquivos locais ou entradas compactadas de 80 MiB ou mais. O histórico foi o disponível em disco. Não houve envio de código, amostras ou credenciais para análise externa.

Gitleaks não estava disponível. As expressões locais encontraram 351 ocorrências candidatas a segredo, 16 a conexão e 60 a caminhos de perfil. Houve falsos positivos em sequências binárias e exemplos de documentação de terceiros. **Achado confirmado de privacidade** — referências a perfis de usuário em materiais antigos de revisão, inclusive um resultado da revisão 002 no histórico. A nova entrega exclui esses conteúdos. O histórico não foi reescrito. Uma revisão de publicação deve também considerar os objetos antigos do repositório, mesmo se a intenção for divulgar somente código.

Não foi confirmada credencial real exposta nas verificações. A chave de sessão operacional é privada da instância, fora do pacote. Não se inferiu exposição a partir de uma sequência semelhante a token. A varredura por padrões não cobre todos os segredos ou codificações. Caso um segredo seja confirmado depois, identificar o emissor, interromper a exposição e solicitar rotação por canal autorizado.

## Dependências

Foram consultados metadados do [PyPI](https://pypi.org/) para uma lista fechada de 32 distribuições públicas antes e depois dos ajustes. Os arquivos privados deps0.json e deps1.json registram versão, identificador, aliases e correções informadas. Um mesmo aviso pode aparecer com mais de um identificador.

| Componente | Exposição e decisão |
|---|---|
| [Flask 3.1.2](https://github.com/advisories/GHSA-68rp-wp8r-4726) | CVE-2026-27205, variação de cache por cookie. Sem proxy compartilhado no cenário local. Atualizado para 3.1.3, com respostas dinâmicas marcadas no-store |
| [pip 25.0.1](https://pypi.org/pypi/pip/25.0.1/json) | Avisos CVE-2025-8869, CVE-2026-1703, CVE-2026-3219, CVE-2026-6357, CVE-2026-8643 e CVE-2026-13346. Ferramenta de instalação, atualizada no ambiente virtual para 26.3.1 e ausente do portátil |
| [pytest 8.4.2](https://github.com/advisories/GHSA-6w46-j5rx-g56g) | CVE-2025-71176, diretórios temporários em ambiente Unix. Sem essa condição no teste Windows. Atualizado para 9.2.0 |
| [Pillow 13.0.0](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9) | CVE-2026-137940, operação ImageMath. O catálogo consultado não indicou versão corrigida. O gerador de ícone desenha geometria conhecida, sem ImageMath. O empacotado não inclui PIL. Restringir a ferramenta a insumos locais conhecidos e reavaliar quando houver atualização |

Após os ajustes, pip check não indicou conflito e o único aviso retornado nessa lista foi o de Pillow. A comparação confirma versões afetadas, sem demonstrar exploração no Studio. Componentes nativos do Python, DLLs, WebView2 instalado, sistema operacional e executáveis opcionais não tiveram cobertura exaustiva de avisos. Repetir a análise antes de uma publicação futura.

## Código, automação e distribuição

Foram verificadas as fronteiras entre navegador e serviço, importação de texto, consultas parametrizadas, caminhos, tarefas em segundo plano, fluxo de erros, relatórios e execução de processos. A política de conteúdo mantém scripts e estilos na própria origem. O fluxo manual de build usa leitura de conteúdo do repositório e evita persistir credenciais e anexar registros de revisão. O fluxo remoto não foi disparado.

O ZIP final teve 1.116 entradas comparadas com a pasta de distribuição. O teste de integridade, a inspeção de nomes, a busca de padrões e a comparação dos recursos do aplicativo não produziram alerta no conjunto verificado. Dos 527 módulos observados no arquivo PYZ não constavam PIL, pip, pytest, Playwright, setuptools ou PyInstaller como ferramenta. O carregador do PyInstaller faz parte do executável. Ausência de detecção não é garantia de segurança.

Foram usados como referência os controles de [segurança web do Flask](https://flask.palletsprojects.com/en/stable/web-security/), as [orientações de segurança do pywebview](https://pywebview.flowrl.com/guide/security) e os [protocolos documentados do FFmpeg](https://ffmpeg.org/ffmpeg-protocols.html). Não houve exploração de terceiros. Não foi confirmado problema crítico ou alto sem mitigação aplicável ao pacote no recorte analisado. A decisão de distribuição pública continua pendente.
