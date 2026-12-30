# Modelo de ameaças

**Escopo.** Aplicação monousuário, executada pelo titular em máquina Windows confiável. Os ativos incluem originais referenciados, banco, histórico, preferências, chave local, relatórios copiados e o pacote. Entradas externas possíveis são um site aberto no navegador, uma pasta selecionada pelo usuário, um roteiro ou mídia recebidos, um programa no computador e o próprio arquivo de distribuição.

| Fronteira e risco | Controle verificado | Limite residual |
|---|---|---|
| Janela → serviço local. Requisição vinda de outro contexto | Loopback, Host e porta, validação de origem, contexto de navegação, token nas escritas, CSP e cache restrito | O token protege a sessão web. Outro processo local com as permissões do usuário não é isolado por esse mecanismo |
| Pasta autorizada → catálogo. Leitura indireta ou dados malformados | Revalidação de raiz, nomes relativos, verificação de links, teto de tamanho e profundidade, parâmetros SQL | Há um intervalo entre verificar o caminho e abrir o arquivo. Usar pastas locais confiáveis |
| Mídia → processo auxiliar | Arquivo já aberto, protocolo fd, binário identificado, ambiente reduzido e tempo limitado | A confiabilidade do executável e dos decodificadores externos depende da instalação local |
| Tarefas → SQLite e preferências | Transação, exclusão de operações concorrentes no mesmo escopo, cancelamento até a confirmação, substituição atômica de JSON | Não há criptografia própria do banco. Falha física do disco e corrupção externa exigem backup |
| Relatório → área de transferência | Controles de privacidade antes de copiar e geração local | Revisar texto, caminhos, nomes e sinopse antes de compartilhar. Outros aplicativos podem ler a área de transferência |
| Código e revisão → pacote | Diretório dedicado, manifesto, lista de componentes, inspeção do ZIP, checksums e publicação manual | ZIP sem assinatura. Um arquivo de hashes recebido pela mesma fonte não confirma a identidade do produtor |

Não foram usados ataques em serviços externos, dados particulares de produções, testes destrutivos ou credenciais. Contas remotas, pagamentos, sincronização pública e servidor de exposição à internet não fazem parte do produto.
