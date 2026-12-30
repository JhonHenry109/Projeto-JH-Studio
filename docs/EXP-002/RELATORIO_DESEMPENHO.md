# Desempenho e compatibilidade

O ensaio local comparou a edição 1.1.0 com a 1.2.0 em Windows 11 x64 e Edge. Os números são amostras de engenharia, sujeitas a cache, agendamento, carga concorrente e resolução dos contadores. Os ambientes de teste usaram dados sintéticos. Não há projeção para outras máquinas.

## Tempo de navegação

Mediana de três visitas, em milissegundos. Na carga extensa, o relógio começou antes da navegação e parou quando o primeiro elemento da lista ficou visível. A contagem de elementos usa o documento inteiro após breve acomodação. A carga de demonstração e o cenário de volume têm massas de dados diferentes.

| Ambiente | 1.1.0 | 1.2.0 | Observação |
|---|---:|---:|---|
| Visão geral | 257,8 | 147,2 | Demonstração |
| Projetos | 291,6 | 152,2 | Página de produções, sem medir o tempo de decisão do usuário |
| Cenas | 208,7 | 156,2 | Demonstração |
| Arquivos | 338,6 | 193,8 | Demonstração |
| 600 cenas | 833 | 351 | 16.518 para 2.171 elementos |
| 1.200 arquivos | 1.071 | 321 | 10.282 para 1.644 elementos. A tela antiga truncava em 500 registros |
| 90 versões | 436 | 204 | 2.036 para 881 elementos |

**Piora observada.** A primeira varredura de 1.200 textos em 40 pastas levou 912 ms na base e 1.307 ms na edição atual, cerca de 43% a mais. O tempo de criação da aplicação Python passou de 161,3 para 227,5 ms. Houve uma medição de cada cenário por edição. A validação mais cuidadosa de caminhos pode contribuir, mas o teste não isolou a causa. Preservar essas verificações ao investigar o custo de chamadas de sistema e acesso ao disco.

## Inicialização e recursos

- No ensaio sequencial dos dois executáveis, 1.1.0 abriu em 6,28 s e 1.2.0 em 4,54 s. A segunda execução reutilizou a base sintética criada pela primeira, com vantagem potencial de cache. A memória residente do processo principal foi de 113,54 e 113,29 MiB. Depois de aguardar seis segundos, o tempo de CPU registrado durante oito segundos foi equivalente a 0,00% de um núcleo em ambas, dentro da resolução do contador.
- Em outro ensaio, o ZIP definitivo levou 6,77 s para iniciar com perfil novo, 1,05 s para reiniciar e 2,22 s para fechar na primeira execução. Memória residente de 108,67 MiB na amostra de repouso e 113,37 MiB após inventário. A amostra de cinco segundos próxima à atividade registrou 11,25% de um núcleo. Não se afirma CPU nula ou constante. Esses valores não somam os subprocessos gráficos do WebView2.
- Nesse pacote, 41 arquivos com 67.798.266 bytes foram inventariados em 0,437 s. O cálculo de hashes demorou 0,657 s, cerca de 98,4 MiB/s. A resposta das dez páginas teve média de 91,4 ms no teste HTTP. Essa medida exclui a composição da interface.
- No servidor Python dos testes de volume, o repouso passou de 50,3 a 50,7 MiB e o tempo de CPU de 0 para 0,0156 s em dois segundos. Após doze visitas na demonstração, o heap JavaScript observado passou de 19.571.668 a 24.291.668 bytes, sem alteração na janela de observação de dois segundos.

## Navegação repetida, movimento e concorrência

Foram percorridos 60 ciclos de Cenas, Arquivos e Versões em 125,2 s, com seleção de cenas e três inventários com hash em segundo plano. Em 180 visitas não houve erro de página registrado. Mediana de 325 ms, percentil 95 por posto de 539 ms e máximo de 819 ms. A memória residente do processo de teste passou de 51,2 a 55,9 MiB. O heap reportado pelo navegador cresceu de 7,17 a 86,43 MiB sem coleta forçada.

Em um segundo ensaio, 36 ciclos e 108 navegações em 77,5 s, solicitou-se a coleta de objetos temporários apenas no navegador de laboratório em dez pontos de controle. Após o aquecimento o heap medido depois da coleta ficou em 2,17 MiB. As dez amostras após coleta tiveram 2.682 nós, 41 ouvintes de eventos e um documento. Os resultados sugerem memória temporária recuperável. Não descartam retenção de longo prazo ou em outros ambientes. O aplicativo distribuído não força coletas.

Na matriz de interação, 64 intervalos de requestAnimationFrame durante trocas de cenas corresponderam a cerca de 75 chamadas por segundo com pior intervalo de 13,5 ms. A amostra de Edge sem janela visível não mede quadros efetivamente apresentados, carga de GPU ou fluidez com o Blender renderizando. Também foram testadas vinte alternâncias da barra, dez setas à direita, seis à esquerda e os quatro modos de movimento.

## Critérios para a próxima comparação

Com os mesmos dados e método, manter as medianas de listas abaixo das referências de 833, 1.071 e 436 ms, o total de elementos abaixo do observado na versão anterior e uma única página ativa após coleta. Repetir as varreduras de forma alternada para investigar a distância até 912 ms. Tratar estes números como referência dessa máquina. O custo de GPU, várias horas de uso, múltiplas escalas nativas e renderização externa simultânea permanecem sem medição.

Fontes internas de reprodução — antes/perf.json, final/perf.json, volumeAntes.json, volumeFinal.json, matriz.json, serie.json, limpeza.json, ab.json e resultados/testes_distribuicao.json.
