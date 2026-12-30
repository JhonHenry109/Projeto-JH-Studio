# Mudanças de 1.1.0 para 1.2.0

## Adições
- Identidade de claquete, marcador de navegação, controle de densidade e quatro opções de movimento.
- Retomada do projeto com referência à última cena registrada, estado da pasta e acesso às etapas da produção.
- Trilho de cenas com teclado e inspetor, busca em trechos, comparação entre dois marcos e navegação por regras de validação.
- Cancelamento cooperativo do inventário e dos hashes antes da confirmação da transação.

## Ajustes
- Paginação nas listas maiores, carregamento de associações sob demanda e reaproveitamento de inspeções de mídia.
- Indicação da disponibilidade conforme o último exame e leitura explícita dos estados manuais de renderização.
- Navegação no relatório, revisão de privacidade e apresentação de erros e estados vazios.
- Validação de origem, dados, referências de pasta e processo de mídia. Atualizações de Flask e ferramentas auxiliares.
- Pacote portátil em diretório próprio, documentação de verificação e separação do material interno.

## Compatibilidade
O banco e a API continuam na versão 1. As preferências da interface usam um arquivo adicional. A comparação depende dos hashes existentes e não restaura arquivos. A nova política de leitura pode recusar vínculos e pastas que antes passavam pela verificação. O FFprobe opcional precisa aceitar fd.
