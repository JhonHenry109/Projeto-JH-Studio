# Decisões e método

Foi recuperada a Base Universal v1.0.0 pela biblioteca local. A consulta foi somente para leitura. EXP-002 é o identificador seguinte ao experimento encontrado no histórico consultado. Não houve alteração do portfólio para este registro.

| Fonte consultada | Critério aproveitado | Aplicação ou descarte |
|---|---|---|
| M01 e M02, P1 | Definir a intenção antes da técnica e correlacionar com referências | Continuidade por posição e seleção. Violeta reservado à ação |
| M05 e M06 | Usar representação gráfica e sequência de produção quando trazem informação | Trilho de cenas, seis etapas, estados e comparação. Dispensados 3D e vídeo de fundo |
| M07 e estudo de caso 08 | Preservar o contexto de uma ferramenta desktop | Inspeção junto ao trilho, atalhos, preferências e validação ligada aos registros |
| M08 | Medir o custo da apresentação e a convivência com outros programas | Comparação com dados fixos, poucos elementos por página, redução de efeitos e limite de operações |
| M09 e M10, P2 | Distribuir a atenção e testar em quatro escalas | Pares de capturas, estados alternativos, critérios separados para movimento e integridade |
| M11, P3 e P4 | Produção por unidade, registro recuperável e evidência de saída | Estado em JSON, gates, novos testes, materiais privados isolados da documentação de referência |

## Alternativas técnicas

- **Manter Python e a janela web existente.** Escolhida por preservar banco, empacotamento e suporte ao Windows. Permitiu usar CSS, SVG e animações da plataforma sem incluir um segundo motor gráfico.
- **Alterar apenas a camada visual.** Deixaria sem suporte os dados de retomada, o cancelamento no limite da transação e as novas validações de caminhos. Foram ajustadas partes específicas do núcleo.
- **Migrar para React, Qt ou Tauri.** Além de reescrever componentes e testar novas pontes entre processos, seria necessário trocar o fluxo de distribuição. As medições de DOM justificaram paginar o conteúdo antes de considerar essa migração.
- **Adotar GSAP, Motion, WebGL ou virtualização contínua.** Os movimentos dependem de troca discreta de estado. A paginação manteve o custo observável da lista baixo e a navegação por teclado previsível. Reavaliar o transporte paginado pelo servidor se o volume de JSON passar a dominar a latência.
- **Persistir a interface fora do esquema.** A preferência é descartável. Uma falha de leitura não deve impedir o acesso ao projeto. Mantém-se o banco v1 e os originais permanecem separados do catálogo.
- **Entregar a próxima versão secundária.** As funções novas são compatíveis com a edição 1.1.0. A numeração 1.2.0 distingue esta edição de uma correção pontual. Uma nova licença do código próprio ou a publicação pública exigem decisão do autor.
