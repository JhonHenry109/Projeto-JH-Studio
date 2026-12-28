# Edição desktop

Esta versão abre em janela própria com Microsoft Edge WebView2 Runtime. A abertura aceita Esc. Ctrl+K localiza as seções. Fechar a janela encerra o aplicativo. Nenhuma instalação de Python é necessária. Consulte LEIA-ME.txt e o manifesto atual para os dados do pacote.

Os testes completos desta compilação ficam em build/desktop/REVISAO_CHATGPT. As medições de desempenho da distribuição original foram preservadas com aquela versão.

---

## Histórico da distribuição original antes da mudança para WebView2

# Relatório de desempenho — JH Studio 1.0.0

## Método

Medições feitas no executável empacotado, em ambiente isolado (ZIP
extraído, `LOCALAPPDATA` temporário, PATH mínimo sem Python/FFprobe).
O processo medido é o `JH-Studio.exe` (servidor Waitress + janela de
controle Tk + bibliotecas Python). O navegador não foi incluído nas
medições de RAM/CPU e seu consumo não foi medido separadamente.

- Máquina: Windows 11 Pro 10.0.26200, Intel Core i5-3470 3,20 GHz
  (4 núcleos/4 threads), 15,96 GB RAM, 7,47 GB livres no início.
- RAM: `GetProcessMemoryInfo` (working set e bytes privados).
- CPU: `GetProcessTimes` (tempo de CPU do processo). CPU ociosa = delta
  de CPU do processo por 5 s de relógio, em porcentagem de um núcleo.
- Páginas: tempo de resposta HTTP de `GET` nas 10 páginas HTML, medido
  no cliente de teste, em loopback.
- Inventário: 41 arquivos (1 arquivo de 64 MiB + 40 arquivos pequenos;
  64,7 MiB no total), escaneamento sem hash e depois hash SHA-256 de
  todos.
- A medição final está em `REVISAO_CHATGPT/002_JH_STUDIO_DISTRIBUICAO/resultados/testes_distribuicao.json`.
  Foram feitas execuções repetidas; a coluna “faixa observada” mostra a
  variação entre execuções válidas. Não é um benchmark científico.

## Tamanho e inicialização

| Item | Valor final medido | Faixa observada |
|---|---|---|
| ZIP portátil | 15.731.487 bytes (15,0 MiB) | — |
| Pasta extraída (`JH-Studio/`) | 33.904.237 bytes (32,3 MiB), 1.089 arquivos | — |
| `JH-Studio.exe` | 4.386.446 bytes (4,2 MiB) | — |
| Primeira execução (cópia da demo + banco + servidor + health) | 5,73 s | 4,71–8,53 s |
| Reinício com dados já existentes | 1,63 s | 1,61–1,63 s |
| Início com conflito de portas (perfil novo, portas 5000/5001 ocupadas) | 2,75 s | 2,75–3,50 s |
| Encerramento pelo botão/janela (WM_CLOSE) | 0,23 s | 0,19–0,27 s |
| Abertura de 3 páginas em Edge headless (cenas, visão geral, projetos) | 4,23 s | 3,54–4,23 s |

A primeira execução é mais lenta porque cria o banco, copia 18 arquivos
fictícios, calcula hashes da demonstração e executa a validação inicial.
No teste separado de abertura do navegador padrão na versão final
(Brave, com perfil temporário isolado), o servidor ficou pronto em 6,7 s
e a janela do navegador abriu com o título “Visão geral · JH Studio -
Brave”; o tempo inclui o carregamento do navegador pelo Windows, que não
é controlado pelo JH Studio. Parte dos 4–8 s iniciais inclui carregamento inicial de
arquivos pelo sistema operacional/antivírus; o reinício quente fica em
torno de 1,6 s.

## Memória e CPU

| Métrica | Valor final medido | Faixa observada |
|---|---|---|
| RAM em repouso — working set | 58,72 MB | 58,58–58,96 MB |
| RAM em repouso — bytes privados | 35,39 MB | 35,28–35,46 MB |
| RAM após inventário/hash — working set | 58,82 MB | 58,68–59,07 MB |
| RAM após inventário/hash — bytes privados | 35,39 MB | 35,28–35,46 MB |
| CPU ociosa (5 s, % de um núcleo) | 0,00% | 0,00–0,62% |
| CPU durante inventário de 41 arquivos | 0,062 s de CPU | 0,062–0,078 s |
| CPU durante hash de 64,7 MiB | 0,438 s de CPU | 0,391–0,453 s |

O processo inclui a janela de controle Tk e o servidor Waitress com
4 threads de trabalho. O consumo do navegador é adicional e não foi
medido. Não houve cálculo de hash na inicialização quente nem
reprocessamento automático de inventário: o hash só é feito sob demanda
ou quando solicitado no início de um fluxo (como a demonstração).

## Páginas e API

| Métrica | Valor final medido | Faixa observada |
|---|---|---|
| 10 páginas HTML — tempo médio | 16,0 ms | 15,1–25,9 ms |
| 10 páginas HTML — maior tempo | 38,2 ms | 37,5–116,3 ms |
| `/api/dashboard` — média de 5 chamadas | 11,1 ms | 11,0–11,5 ms |
| Página inicial na primeira execução | 38,2 ms | 38,2–52,6 ms |

Os tempos são de resposta do servidor local em loopback, sem contar o
download/renderização de CSS e JavaScript pelo navegador. O maior valor
observado (116,3 ms e 221,4 ms em execuções anteriores) ocorreu de forma
isolada, provavelmente por carga momentânea do ambiente de teste; não
representa uma página lenta de forma consistente.

## Inventário, hash e arquivos grandes

| Operação | Valor final medido | Faixa observada |
|---|---|---|
| Escanear 41 arquivos (64,7 MiB, sem hash) | 0,177 s | 0,138–0,392 s |
| Hash SHA-256 de 41 arquivos (64,7 MiB) | 0,469 s | 0,469–2,217 s |
| Taxa de hash observada | 137,8 MiB/s | 29,2–137,8 MiB/s |
| Maior arquivo do teste | 64 MiB (67.108.864 bytes) | — |

A variação do hash (0,49 s a 2,22 s) mostra que o resultado depende de
cache de disco, carga da máquina e do ambiente. O hash lê o conteúdo
inteiro do arquivo, em blocos de 1 MiB, e não é recalculado sem
necessidade. O teste cobre um arquivo de 64 MiB; arquivos únicos de
vários gigabytes não foram medidos. Como o cálculo é sequencial e usa
SHA-256 em Python, espere alguns segundos por gigabyte em discos lentos
(estimativa, não medição).

## Requisitos de recursos — o que foi comprovado

- **Comprovado:** o processo do aplicativo funciona com menos de 60 MB de
  working set em repouso nesta máquina, sem uso relevante de CPU ociosa.
- **Estimado:** 4 GB de RAM totais são suficientes para o sistema, o
  aplicativo e um navegador comum com poucas abas. Não medimos o
  navegador nem testamos uma máquina com 4 GB.
- **Comprovado:** 32,3 MiB de pasta extraída + 15,0 MiB de ZIP.
- **Estimado:** reservar cerca de 150 MB livres para ZIP, extração, banco
  e demonstração, além do espaço dos projetos do usuário (os arquivos
  não são copiados pelo JH Studio).

## Limitações das medições

- Uma única máquina física, sem VM limpa e sem disco lento simulado.
- O navegador não foi incluído nas medições de RAM/CPU.
- As páginas foram medidas em loopback; não há medição de renderização
  completa no navegador nem de computadores antigos com 2 núcleos.
- A carga do ambiente de testes (incluindo antivírus e outros processos)
  não foi isolada; as faixas mostram essa variação.
- Operações de hash de arquivos únicos muito grandes e inventários com
  milhares de arquivos não foram medidos nesta missão.
