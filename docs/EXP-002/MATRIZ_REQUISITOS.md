# EXP-002 — Reformulação e segurança do JH Studio

Em 29 de dezembro de 2026, João Victor definiu o escopo do JH Studio, os limites de uso dos dados e a direção inicial em violeta. O executor foi o Codex (GPT-6). O objetivo foi reduzir o trabalho necessário para reencontrar uma produção, organizar os registros e revisar uma entrega. A avaliação artística cabe ao autor.

## Ponto de partida e recuperação

O histórico local continha a edição desktop 1.1.0 em `1a4927f` e ajustes até `9d5881aadd34f58726cd4a79e9e99fe4ac1a42ba` na main. O guia mais antigo descrevia a edição 1.0. A janela real já usava WebView2. Dois PNGs de demonstração e uma pasta de revisão da edição desktop estavam fora do índice. Foram preservados. O pacote anterior foi mantido separado, assim como os dados locais. O bundle Git verificado cobre referências versionadas e não contém esses arquivos soltos ou o banco pessoal.

A pasta interna `REVISAO_CHATGPT/004_EXP-002/` reúne o texto integral em `COMANDO.txt`, o bundle em `antes.bundle`, as capturas, medições e rotinas de reprodução. Manter fora do Git e do ZIP. Para examinar o código anterior, clonar o bundle em diretório vazio e consultar o commit de base nessa cópia. Com o Studio fechado, conservar separadamente uma cópia dos dados, configurações e originais antes de mudar de edição. Nunca restaurar por cima do único exemplar.

## Rastreabilidade

| Unidade | Necessidade e resultado implementado | Evidência da revisão local |
|---|---|---|
| U01 | Entrada curta, pulável e sem espera pelo desenho. Projeto recente quando válido | Abertura 00, atalhos e reinício do portátil |
| U02 | Encontrar, abrir, cadastrar e arquivar projetos. Busca pela produção e ordem de atualização | Projetos 02, criação e reinício EXE-03/04 |
| U03 | Orientar a troca de área. Busca, indicador e barra recolhível | Ctrl+K, Ctrl+B, Esc e 20 alternâncias |
| U04 | Navegar do roteiro à entrega com seis grupos de informações reais | Visão geral 01, banco fictício com problemas conhecidos |
| U05 | Localizar trechos por texto, número ou tempo. Manter importação de cópia | Roteiros 05, captura referencias, rejeição de SRT inválido |
| U06 | Examinar duração, estado e vínculos de uma cena e abrir a ficha | Cenas 03 e 04, teclado e paginação. Teste de volume com 600 cenas |
| U07 | Inventariar, filtrar disponibilidade, inspecionar e cancelar antes de gravar | Arquivos 06, acervo, teste de cancelamento em transação |
| U08 | Comparar dois marcos por caminho e hash, consultar checkpoints e pendências | Versões 07, checkpoints 08–09 e captura diferenca |
| U09 | Distinguir estados, arquivos, falhas e saída de renderização | Renderizações 10, filtro de falha. Registro manual |
| U10 | Filtrar pendências pela regra, navegar ao registro e revisar o texto antes de copiar | Validação 11, relatórios 12, navegação até o último trecho |
| U11 | Retomar pelo projeto, cena atualizada, inventário e pendências | Painel 01, restauração de preferências. Próxima ação é uma sugestão |
| U12 | Ajustar movimento, densidade e espaço de trabalho | Captura prefs, quatro modos, erro de gravação e JSON ilegível |
| U13 | Primeiro uso, vazio, operação em curso, conclusão, cancelamento e erro | Capturas vazio e erro, testes de permissão simulada e operação cancelada |

As imagens 00–13 correspondem aos 14 pares da galeria. A imagem 13 exercita a janela estreita. O conjunto adicional mostra dez detalhes. As comparações usam a demonstração ou dados gerados. As ausências e falhas de produção na demonstração são deliberadas.

## Etapas verificadas

| Etapa | Situação | Critério de saída |
|---|---|---|
| G0 | Executada | Base identificada, cópia Git, 14 capturas, inspeção local, 66 testes aprovados e um ignorado |
| G1 | Executada | Identidade, arquitetura e unidades documentadas |
| G2 | Executada | Abertura, preferências e navegação integradas. Persistência retestada |
| G3 | Executada | Dez ambientes e treze unidades. Regressão do rodapé corrigida |
| G4 | Executada com limites | Código, histórico, dependências e ameaças revisados. Correções e retestes locais |
| G5 | Executada com limites | Comparação, volume, regressão e autorrevisão. Restam ambientes e uso prolongado |
| G6 | Preparada para revisão local | Executável, ZIP, verificação, documentos e checksums. Sem publicação, certificado ou aprovação artística |
