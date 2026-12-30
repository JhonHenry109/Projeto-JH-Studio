# Revisão final em quatro escalas

**Revisor e independência.** A segunda passagem foi executada pelo mesmo modelo e na mesma sessão, com ferramentas complementares. A revisão foi separada por objetivo e método, sem um auditor externo. A direção artística definitiva permanece em avaliação humana.

- **Macro.** Foram comparados o primeiro acesso, a estrutura das dez áreas, a hierarquia, a leitura em janela estreita e o destaque dado à produção ativa. O comparativo tem 14 pares e dez detalhes. O conjunto usa a mesma hierarquia visual na abertura e nas áreas operacionais.
- **Meso.** A revisão percorreu busca, troca rápida de ambientes, cenas, referências, versões, falhas, validação e relatório. O uso do fragmento sem recarregar exigiu correção. A seleção e a folha de detalhes passaram por novo teste.
- **Micro.** Foram examinados o alinhamento de códigos e tempos, os controles de página, os estados de foco, ausência e erro, a barra recolhida e os painéis. Uma transição global interferia nas ações rápidas. A solução final move apenas o indicador de navegação entre páginas.
- **Sistêmica.** A revisão saiu do servidor de desenvolvimento para o ZIP extraído. Exercitou outra instância na porta padrão, perfil novo, reinício, fechamento, conflito de escrita, erro de mídia e comparação com o banco criado pela versão anterior. Conferiu os módulos empacotados e os bytes do programa. A segunda passagem identificou limitações do teste de assinatura e o índice histórico de licenças.

## Autoavaliação ancorada

Escala aplicada por dimensão. 0 indica ausência ou quebra, 1 falha incapacitante, 2 cobertura parcial com problemas, 3 atendimento verificável do mínimo, 4 atendimento refinado e coerente, 5 excelência demonstrada com comparação apropriada. NE identifica itens sem exame e NA os que não se aplicam. Não há média nem nota de segurança.

| Dimensão | Nível proposto | Evidência e limite |
|---|---:|---|
| Identidade visual | 4 | Marca, seleção, paleta e trilho recorrentes nos pares de capturas |
| Originalidade | 4 | Composição própria de etapas, cortes e retomada. Juízo de autoria visual ainda humano |
| Composição | 4 | Comparação entre abertura, tela de trabalho, diálogo e estado vazio |
| Legibilidade | 4 | Tipos para texto e tempo, foco visível e 50 combinações de página e largura. Sem certificação de acessibilidade |
| Animações | 4 | Sequências interrompíveis, mudança rápida e redução. A amostra de quadros não cobre todas as GPUs |
| Experiência de utilização | 4 | Retomada, teclado, filtros e revisão de registros. Sem estudo com usuários externos |
| Integridade funcional | 4 | Persistência, comparação de sete tabelas e transação revertida. Um caso de link ignorado |
| Desempenho | 3 | Páginas de volume mais rápidas, varredura mais lenta e custo de memória a observar |
| Manutenibilidade | 4 | Serviço, repositório, comportamentos por tela, testes e documentação atualizados |
| Consistência entre ambientes | 3 | Janela e Edge no Windows 11, cinco larguras. Compatibilidade em outras instalações segue sem comprovação |

**A meta 4 ficou pendente em desempenho e consistência entre ambientes.** Métricas foram observadas na máquina atual. As hipóteses sobre percepção de fluidez, produtividade e reação do usuário exigem validação em uso real. O controle de segurança é avaliado separadamente.

## Pendências antes de considerar publicação

- Testar Windows limpo, Windows 10 se fizer parte do alvo, um segundo perfil real, diferentes escalas do Windows e ambiente desconectado. AMB-04 trata da alternativa de navegador padrão herdada da edição antiga. A janela nativa atual foi reconhecida e fechada em ensaio separado.
- Repetir o caso de link simbólico em ambiente que permita criá-lo. Conferir mídia representativa, custos de GPU e uma sessão de várias horas em paralelo com aplicativos audiovisuais.
- Revisar a privacidade do histórico, a versão do Pillow de build, componentes nativos e licenças. Definir a licença própria e a estratégia de assinatura. O executável atual não está assinado.
- Avaliar com o autor a clareza da retomada, a densidade de leitura e o ritmo da navegação. O vídeo mostra um percurso real com registros fictícios. A aprovação estética e a autorização para publicar continuam em aberto.
