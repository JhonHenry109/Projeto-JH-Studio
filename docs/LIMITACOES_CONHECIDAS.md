# Limitações conhecidas

## Corte rápido 1.3.0

Um vídeo e um trecho por operação. Os tempos são relativos ao arquivo de origem. A prévia pode depender do codec disponível no Windows e os cortes respeitam os quadros de vídeo. A cópia é recodificada em H.264 com a primeira faixa de áudio em AAC, se houver. Outras faixas, legendas separadas e capítulos não são preservados na cópia. O original é mantido. São necessários FFmpeg com libx264 e AAC e FFprobe com suporte a fd. A exportação usa um limite de 30 minutos de processamento. Uma interrupção abrupta pode deixar um temporário em Cortes JH. Consulte o [guia](CORTES.md).

## Revisão 1.2.0

Consulte as [limitações verificadas](EXP-002/RELATORIO_REVISAO_FINAL.md) e o [modelo de ameaças](EXP-002/MODELO_AMEACAS.md). Esta edição usa janela WebView2, pagina listas na interface e aceita cancelamento antes da confirmação da transação. A comparação de versões depende dos hashes registrados. Diretórios sem leitura ou acima da profundidade configurada impedem a marcação automática de ausências naquela varredura. O inventário e a renderização manual não acompanham ferramentas externas em tempo real.

## Histórico do MVP

Este documento lista o que o MVP 001 **não** faz ou faz com limites claros. As limitações são intencionais para manter o escopo, a segurança e a compreensibilidade do projeto.

## Aplicação e ambiente

- **Monousuário e local:** não há login, perfis, permissões ou multiusuário. A aplicação escuta apenas em `127.0.0.1`; não deve ser exposta na rede. Qualquer processo local com acesso à porta pode usar a API.
- **Um processo de servidor:** o servidor roda em um processo com threads. O SQLite em modo WAL e o `busy_timeout` ajudam em concorrência moderada, mas não há suporte testado a vários processos do servidor escrevendo no mesmo banco.
- **Estado de jobs em memória:** o progresso de inventário/hash vive no `JobManager` em memória. Se o servidor reiniciar durante um job, o andamento é perdido; inventário e hashes já gravados no SQLite permanecem. Não há retomada, cancelamento nem fila entre reinícios.
- **Um job por projeto/escopo:** enquanto há inventário ou hash em andamento no projeto, um novo job do mesmo escopo retorna conflito (409). Não há fila de espera.
- **Dependência de sistema operacional:** instaladores e atalhos `.bat` são para Windows. O código Python é portátil, mas os testes de interface foram executados somente no Microsoft Edge (Chromium) headless do Windows.
- **Sem autenticação de API:** o CSRF protege contra requisições de outros sites no navegador, mas não substitui autenticação para exposição pública.

## Inventário e arquivos

- **Pasta explícita:** o inventário só funciona depois que o usuário informa uma pasta existente. A validação bloqueia raiz de unidade, a pasta pessoal inteira e pastas do sistema (Windows). Dentro de uma pasta permitida, o sistema lê todos os arquivos com permissão do usuário.
- **Limites fixos:** até 20.000 arquivos e profundidade de 16 diretórios; acima do limite de arquivos o inventário falha com pedido para escolher uma subpasta menor. Diretórios ocultos (nome iniciado por `.`) e `.git`, `.venv`, `venv`, `node_modules`, `__pycache__`, `.freebuff`, `.idea`, `.vscode` são ignorados.
- **Links simbólicos e junções:** são ignorados por código. A criação real de symlink/junção não pôde ser exercitada nos testes deste ambiente Windows (sem privilégio), então esse caminho específico não tem cobertura de execução confirmada aqui.
- **Categorias por extensão:** a classificação usa a extensão do arquivo; extensões desconhecidas viram “Outro”. Não há análise de conteúdo para adivinhar tipo.
- **FFprobe opcional:** sem FFprobe, o inventário básico continua, mas duração, resolução, FPS, codecs e presença de áudio ficam sem preenchimento; a verificação de FPS fica como Não verificado. Com FFprobe, arquivos de mídia são analisados um a um, com timeout de 15 s por chamada; arquivos corrompidos ou formatos não suportados podem ficar sem metadados.
- **Escaneamento inicial sem hash:** por padrão não calcula hashes. Hashes são calculados sob demanda (todos, pendentes ou selecionados).
- **Hash lê o arquivo inteiro:** o SHA-256 é calculado em blocos de 1 MiB; arquivos de vários gigabytes podem demorar e consumir disco/CPU. O progresso do job é por arquivo processado, não por bytes lidos. Não há hash parcial nem cache por bloco.
- **Sem exclusão automática de registros:** arquivo ausente vira `available = 0` e permanece no inventário. Não há botão para apagar registro de arquivo do inventário.
- **Sem observação de alterações em tempo real:** mudanças no disco só aparecem depois de atualizar o inventário ou reinspecionar/validar.

## Cenas, sequências e roteiros

- **Tempo em segundos:** os intervalos são gravados em segundos (REAL), não em timecode por quadro. Não há conversão automática entre FPS.
- **FPS inteiro:** o projeto aceita FPS inteiro de 1 a 240. A missão define que a primeira versão trabalha com FPS inteiros; taxas fracionárias não têm suporte específico nem testes dedicados. O FFprobe mede FPS como número decimal e a comparação usa tolerância de 0,05.
- **Cobertura contínua é opt-in:** lacunas e sobreposições só são avaliadas em sequências configuradas com cobertura contínua. Capítulos novos criados por cenas nascem sem cobertura contínua. A correspondência cena–sequência é feita pelo texto exato de `chapter`.
- **Sem correção automática:** o sistema não ajusta intervalos, não move cenas e não corrige arquivos.
- **Importação SRT/TXT/MD é referência:** nunca cria cenas automaticamente. SRT aceita até 2.000 blocos com tempos válidos; TXT/MD até 500 parágrafos separados por linha em branco; arquivo limitado a 512 KB; leitura tenta UTF-8 com BOM e depois cp1252. SRT fora do padrão simples ou com tempos invertidos pode ter blocos ignorados. Não há importação de `.ass`, `.vtt`, `.fdx` ou `.fountain`.
- **Referência entre páginas:** o botão “Usar como referência” usa `sessionStorage` do navegador; se o armazenamento local estiver bloqueado, o usuário vê um erro e pode preencher a cena manualmente.
- **Lista de arquivos no formulário de cena:** exibe no máximo 400 arquivos filtrados por vez; refine a busca para encontrar outros.
- **Sem imagens de capa ou anexos fora do inventário:** a cena só associa arquivos já inventariados no mesmo projeto.

## Versões e checkpoints

- **Versão não é backup:** registrar uma versão guarda referências, caminhos relativos, tamanhos e hashes existentes; não copia arquivos.
- **Versão não pode ser sobrescrita:** depois de criada, não é possível alterar nome, data ou lista de arquivos; apenas descrição, alterações, estado e observações. Não há rota para excluir versão.
- **Checkpoint não é backup nem restauração:** guarda snapshot JSON das cenas, progresso, pendências, manifesto de arquivos e hashes. Não copia vídeos nem restaura arquivos. Se os arquivos originais forem perdidos ou alterados, a verificação acusa o problema, mas não recupera nada.
- **Manifesto sem hash:** arquivo que não tinha hash no momento do checkpoint entra no manifesto sem hash; a verificação classifica esse item como `sem_hash` e o resultado geral como `parcial`.
- **Verificação lê o disco atual:** cada verificação recalcula o estado dos arquivos do manifesto, podendo ser lenta em manifestos grandes. O resultado é gravado no checkpoint e registrado em atividades.
- **Sem exclusão de checkpoint pela interface:** não há rota de exclusão de checkpoint; checkpoints são removidos apenas junto com o projeto (cascata) ou por evolução futura.
- **Restrição de versão:** uma versão referenciada por checkpoint não pode ser excluída no banco (`ON DELETE RESTRICT`); não há exclusão de versão exposta na API.

## Renderizações

- **Sem motor de renderização:** o JH Studio não executa FFmpeg nem Blender, não agenda renderizações e não comprova que uma ferramenta externa está renderizando. O estado (`planejada`, `em_andamento`, `concluida`, `falhou`, `cancelada`) é sempre informado manualmente pelo usuário.
- **Inspeção apenas do arquivo de saída:** verifica existência do caminho relativo dentro da pasta autorizada e, com FFprobe, se há mídia válida e se a duração medida é compatível com a duração informada (tolerância de `max(0,5 s, 2%)`). Não valida codec esperado, resolução esperada, qualidade de imagem ou se o render foi realmente concluído.
- **Sem histórico de tentativas:** cada renderização é um registro; não há versionamento de tentativas de render nem vínculo obrigatório com versão.

## Validação

- **Determinística, não é IA generativa:** o motor aplica regras fixas. Não há modelo de linguagem, aprendizado de máquina nem sugestão semântica.
- **Conjunto limitado de regras:** 11 regras e 9 verificações. Não detecta, por exemplo, corte de áudio, problemas de sincronia, direitos autorais, qualidade artística ou arquivos de projeto Blender quebrados.
- **Validação síncrona:** `POST /validations/run` executa na requisição e só responde ao final. Em projetos com muitos arquivos, a releitura de hashes pode demorar. Não há progresso em tempo real para a validação.
- **Dados insuficientes geram “Não verificado” ou “Sem dados”:** sem FFprobe, sem FPS de projeto, sem vídeos associados ou sem pasta acessível, algumas verificações não são executadas. O resultado geral “Aprovado” só aparece quando há ao menos uma verificação executada e nenhum erro/aviso.
- **FPS:** a regra compara o FPS dos vídeos do inventário associados a cenas com o FPS do projeto; vídeos sem metadados de FPS não são verificados.
- **Sem correção automática:** nenhuma ocorrência altera cenas, arquivos, versões ou checkpoints.
- **Histórico cresce sem expurgo:** cada execução é guardada; não há retenção automática nem exclusão de validações antigas.

## Relatórios e contexto para IA

- **Geração local e sob demanda:** não há envio automático a serviços externos nem integração com API de modelo de linguagem. O recurso “GERAR CONTEXTO PARA IA” apenas monta um texto local e copiável, baseado nos dados registrados.
- **Omissão de caminho local:** por padrão, o caminho absoluto da pasta do projeto é omitido, inclusive de evidências; caminhos relativos dos arquivos permanecem (fazem parte dos dados do projeto). O usuário pode incluir o caminho local explicitamente ao marcar a opção.
- **Sem formatos adicionais:** exporta Markdown, JSON e texto de contexto. Não gera PDF, DOCX, HTML estilizado nem CSV.
- **Tamanho:** em projetos grandes, o Markdown/JSON/contexto pode ficar extenso (lista completa de cenas, arquivos, ocorrências); não há paginação nem resumo automático.
- **Próxima ação determinística:** a “próxima ação sugerida” segue a ordem: cadastrar cenas → validar → corrigir primeiro erro → revisar primeiro aviso → registrar versão → criar checkpoint → avançar cena pendente → registrar hashes. Não é uma recomendação semântica.

## Interface

- **Idioma:** somente português do Brasil; sem internacionalização.
- **Tema:** tema escuro único; não há tema claro.
- **Navegadores testados:** Microsoft Edge headless (Chromium). Firefox e Safari/WebKit não foram testados.
- **Acessibilidade:** há rótulos, nomes acessíveis, landmarks, skip link, foco/`Escape` em diálogos e ajuste para 390×844, com verificações automatizadas básicas. Não houve auditoria completa WCAG nem teste com leitores de tela.
- **Responsividade:** verificada em viewport móvel de 390×844 e desktop 1440×1000; tablets e outras resoluções não foram testados individualmente.
- **Sem gráficos avançados:** os gráficos são barras nativas leves; não há biblioteca de gráficos nem exportação de imagens.
- **Sem temas/atalhos avançados:** não há atalhos de teclado globais, arrastar-e-soltar, edição em lote de cenas ou importação de projetos reais.

## Dados, demonstração e publicação

- **Banco local não versionado:** `instance/jh_studio.sqlite3` e `instance/secret_key` são ignorados pelo Git. Em outra máquina, o banco começa vazio; é necessário carregar o projeto demonstrativo novamente.
- **Caminho da demonstração:** a carga da demonstração grava o caminho absoluto da pasta `demo/projeto_demonstracao` no banco. Se um banco for copiado para outra máquina ou pasta, esse caminho pode ficar inválido; remova e recarregue a demonstração.
- **Assets demo:** os arquivos fictícios são pequenos e foram gerados com FFmpeg. Recriá-los exige FFmpeg instalado; sem isso, use os arquivos já presentes no repositório.
- **Sem Git remoto:** nesta missão nenhum repositório remoto foi criado, nenhum commit foi feito e nada foi publicado. O `.gitignore` está pronto para uma publicação futura.
- **Nenhum teste em arquivos reais do Projeto 45:** todo o desenvolvimento e os testes usaram arquivos temporários e a demonstração fictícia.

## Próximos passos possíveis (fora do escopo do MVP 001)

- Autenticação simples e proteção para uso em rede local, se houver necessidade.
- Fila de jobs persistente, cancelamento e retomada.
- Suporte a FPS fracionário e timecode por quadro.
- Renderização integrada opcional (ex.: acionar FFmpeg/Blender com acompanhamento real).
- Restauração assistida a partir de backup feito pelo usuário.
- Exportação em PDF/HTML e integração opcional com modelo de linguagem via chave do próprio usuário.
- Mais testes em Firefox/Safari, auditoria completa de acessibilidade e testes com arquivos grandes.

## Distribuição 1.0.0 (Missão 002)

- **Sem assinatura digital:** o executável é `NotSigned`. Não há certificado público, SignTool instalado no ambiente de build, conta SignPath nem repositório público. O SmartScreen pode exibir aviso; não foi possível testar o aviso real de reputação porque o ZIP foi gerado localmente e não tem Marca da Web. SignPath Foundation ainda não é elegível (faltam licença OSI própria, repositório público, release e workflow executado).
- **FFprobe/FFmpeg fora do pacote:** por licença (o build local avaliado é GPLv3 com bibliotecas estáticas e sem fonte correspondente exata) e tamanho (~218 MB). Sem FFprobe, metadados de mídia e FPS ficam “Não verificado”; a demo mostra 10 erros e 2 avisos (12 ocorrências) nesse modo. O usuário pode colocar um `ffprobe.exe` licenciado em `Recursos internos\bin\ffprobe.exe`, mas esse caminho não foi testado com um binário real dentro do pacote.
- **Sem instalador/desinstalador:** a entrega é portátil (ZIP + one-folder); o executável depende da pasta `Recursos internos/`. Um instalador por usuário sem administrador foi avaliado como viável, mas não construído.
- **Compatibilidade não comprovada em todos os Windows:** testado em Windows 11 Pro 10.0.26200 x64, com PATH mínimo sem Python/FFprobe e perfil simulado em pasta com espaços/acentos. Não foi testado em Windows 10, Windows recém-instalado/VM limpa, outro usuário real, tela com DPI/escala diferente nem máquina com 4 GB de RAM. O Python global continua instalado na máquina de teste; a independência foi verificada por PATH mínimo, não em um Windows sem Python.
- **Rede não desligada fisicamente:** a operação offline se baseia no código (sem chamadas externas) e na verificação de que o processo só escuta em `127.0.0.1`; não foi provado com o adaptador de rede desligado.
- **Navegador:** o harness usa `JH_STUDIO_NO_BROWSER=1`; a abertura real foi verificada em teste separado com Brave (título correto, saída 0), mas o conteúdo visual dentro do Brave não foi inspecionado e o consumo de RAM/CPU do navegador não foi medido.
- **Desempenho limitado a um cenário:** 41 arquivos / 64,7 MiB (um arquivo de 64 MiB); inventários com milhares de arquivos, arquivos de vários gigabytes e máquinas lentas não foram medidos.
- **Distribuição não é reproduzível byte a byte:** a data UTC de compilação entra no ZIP/manifesto; cada rebuild gera novos hashes. O `.exe` não é reproduzido de forma determinística pelo PyInstaller.
- **Licença do código próprio pendente:** não há `LICENSE` próprio; a decisão é de João Victor. O repositório local não tem Git nem remoto; o workflow `.github/workflows/build-windows.yml` foi criado, mas não executado no GitHub.
- **Limitações herdadas da aplicação:** monousuário, sem autenticação, servidor local apenas em loopback; jobs em memória; checkpoints não são backup; sem renderização automática; FPS inteiro; sem restauração destrutiva.


## Revisão desktop

O executável abre em janela própria com pywebview e o runtime WebView2 do Windows. Esta edição substitui a antiga janela Tk e a abertura automática do navegador. O serviço e os dados continuam locais. O runtime do Windows deve estar presente. Ctrl+K abre a busca de seções. As medições e hashes da versão anterior permanecem históricos. Confira os valores atuais em DISTRIBUICAO/SHA256SUMS.txt.
