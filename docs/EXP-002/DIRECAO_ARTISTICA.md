# Direção artística e movimento

A unidade visual é o corte de uma cena. A claquete introduz a marca, o filete da barra identifica a área e o mesmo contraste de borda destaca o trecho em análise. A página inicial enfatiza a produção ativa. As listas priorizam nome, estado, ações e tempo, com metadados em segundo plano. Há uma cor de foco e estados semânticos acompanhados de palavras.

| Uso | Regra aplicada em style.css e desktop.css |
|---|---|
| Fundo e planos | Grafite #111116, superfícies #1B1B23 e #22222D, limites #32323E |
| Foco e texto | Violeta #B39AFF e foco claro #CBB7FF, texto #F5F4FB, apoio #B0AFBF |
| Semântica | Verde-água #6BD9B3 para conclusão, âmbar #F0BE70 para revisão, coral #FF928E para bloqueio e erro |
| Tipografia | Segoe UI local em 14 px, títulos em 21 e 16 px. Consolas para código, duração e contagem |
| Ritmo | Intervalos curtos de 4–8 px nas ações, 12–16 px nos grupos e separação maior entre seções. Raios-base de 7 e 12 px |
| Componentes | Ícone SVG, botões de texto e ação principal, campos filtráveis, painel modal, indicador ativo, trilho, ficha, controle de páginas, grupos expansíveis, feedback e progresso nativo |

## Referências estudadas

A página de [edição do DaVinci Resolve](https://www.blackmagicdesign.com/products/davinciresolve/edit) motivou a relação entre trecho e detalhe. O Studio usa blocos legíveis com duração escrita. Os [espaços de trabalho do Blender](https://docs.blender.org/manual/en/5.4/interface/window_system/workspaces.html) inspiraram a persistência do contexto ao trocar de tarefa. O [comparador do Frame.io](https://help.frame.io/en/articles/9952618-comparison-viewer) orientou a escolha explícita de dois estados, aqui comparados por metadados e hashes. A [documentação de filtros do Linear](https://linear.app/docs/filters) motivou a passagem de um resumo de problemas ao subconjunto relevante. Foram estudados princípios de uso, sem incorporar marcas, ativos ou código dessas interfaces.

## Contrato de movimento

A curva principal é cubic-bezier(.16,.8,.3,1). A mudança dos dados precede a resposta visual. Movimentos curtos dispensam antecipação separada. A representação final também funciona estática.

| Gesto e intenção | Início, ação e acomodação | Término, interrupção e custo |
|---|---|---|
| Reconhecer a abertura | Contorno SVG em 320 ms com curva (.4,0,.2,1), claquete articulada em 380 ms, texto escalonado, saída suave de 240 ms após 390 ms | Área já disponível por baixo. Clique, Esc, Enter ou espaço retiram a camada. Animação única |
| Localizar a área | Guardar a coordenada vertical anterior. Deslocar o marcador até zero em 265 ms com curva (.18,.75,.28,1) | Um pseudo-elemento no desktop. Ao navegar de novo, o documento anterior é descartado. Sem armazenamento, usa estado local |
| Ler a produção | Conectores passam de largura visual nula a completa em 440 ms. A barra real assenta em 420 ms | Transformação CSS apenas ao compor o painel. A contagem vem do banco, sem contador fictício |
| Mudar de cena | Seleção sobe 3 px em 200 ms. Cor muda em 160 ms. A referência entra em 220 ms e acompanha a seleção | Próximo clique ou seta troca a classe e substitui a referência. Só o trecho escolhido e o inspetor mudam. A ficha abre sob demanda |
| Consultar camadas | Diálogo entra em 230 ms. Versão expande em 260 ms. Grupos comparados entram em 300 ms | Esc ou fechamento interrompe o painel. Nova comparação substitui os grupos |
| Acompanhar operações | Painel de tarefa entra em 230 ms. Progresso indeterminado enquanto o total é desconhecido. Aviso entra em 160 ms com ease-out | Resultado segue o estado retornado pela operação. A animação de atividade é restrita à espera |

O modo completo acrescenta abertura da faixa, cabeçalho e fundo de diálogo. O equilibrado preserva a orientação espacial. Econômico e reduzido desligam transições e animações, mantendo textos, seleção e progresso real. O pedido de redução do sistema prevalece. Nenhuma cena 3D, partícula ou renderização contínua foi necessária. A matriz validou as interações em Edge. Não houve medição por camada da GPU.
