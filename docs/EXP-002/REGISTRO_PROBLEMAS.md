# Problemas observados e resoluções

| Identificação | Observação ou reprodução | Mudança e reteste |
|---|---|---|
| UX-01 | A lista anterior limitava a exibição a 500 arquivos e a tabela de 600 cenas gerava 16.518 elementos | Paginação da apresentação. Em volume, 2.171 elementos em cenas. Teste de troca de página e filtro |
| UX-02 | Ao trocar uma referência dentro da mesma página o navegador mudava o fragmento sem reabrir o conteúdo | Escuta de hashchange e seleção vinculada. Verificação com cena e referência |
| UX-03 | O indicador fixo de 12% atribuía uma fração ao mapeamento sem total conhecido | Progresso indeterminado até haver valores. Cancelamento testado com escrita em andamento |
| QA-01 | Recarregar antes da resposta interrompia a gravação no teste de preferências | Esperar o retorno HTTP no teste e verificar no próximo carregamento. A gravação em disco é atômica |
| QA-02 | A paginação alterou o rodapé esperado para poucas cenas | Rótulo recuperado, regressão integral aprovada |
| QA-03 | O primeiro isolamento de FFprobe por pipe perdeu duração WAV em dois testes | Entrada fd com arquivo pesquisável. Repetição de 22 casos focados e suíte completa |
| QA-04 | A transição entre documentos interferiu em três testes da interface | Removida a transição global. Indicador animado local. Teclado, mudança rápida e regressão retestados |
| QA-05 | A consulta de assinatura devolvia valor vazio e bloqueava INT-03 | Consulta compatível com o PowerShell disponível. Windows confirmou NotSigned. Reexecução do pacote aprovada |
| QA-06 | O índice de licenças ainda citava a edição 1.0 e uma versão antiga do pytest | Corrigido e reempacotado. Diferença binária restrita a dois textos, incluindo a data de montagem. Hash do executável preservado |
| PERF-01 | Varredura sintética mais lenta e mais memória JavaScript em uma amostra | Resultados mantidos no relatório. Repetir em máquina de produção com carga controlada antes de concluir sobre desempenho global |

Os relatórios de etapas intermediárias ficam no arquivo privado. A decisão sobre distribuição deve usar os resultados do ZIP final. As correções de segurança possuem registro próprio.
