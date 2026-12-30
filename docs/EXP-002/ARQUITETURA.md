# Arquitetura do produto

A versão 1.1.0 já distribuía uma janela nativa com pywebview 6.2.1, WebView2, serviço Waitress em loopback e Flask. Páginas Jinja e scripts por seção conversavam por JSON com serviços Python e repositórios SQLite. O trabalho preservou essa cadeia, o formato dos registros, as dez páginas, o modo local, a demonstração e a inspeção opcional por FFprobe.

## Organização da edição 1.2

1. O lançador identifica a instância local, escolhe uma porta livre e abre a janela. A identificação de uma sessão anterior reconstrói o endereço local. A configuração empacotada guarda os dados no perfil do Windows.
2. `base.html`, `app.js` e `desktop.js` fornecem navegação, atalhos, diálogos e controles de página. O navegador recebe HTML local e usa elementos de texto para o conteúdo variável. Não há API remota nova.
3. `app/routes` valida a requisição. `app/services` decide regras, recuperação de contexto e cancelamento. `app/repositories/overview.py` complementa a visão do projeto com dados persistidos. SQLite mantém o esquema 1 e a API continua na versão 1.
4. `preferences.py` lê até 1 KiB ao lado do banco. Aceita enumerações conhecidas e um identificador de projeto. Serializa gravações em arquivo temporário, sincroniza e substitui o destino. Dados inválidos permitem voltar à configuração padrão.
5. O inventário em segundo plano limita a concorrência global a três operações e rejeita sobreposição no mesmo escopo. A interrupção é cooperativa. Há verificações no percurso, nos blocos de hash e antes da confirmação. Uma solicitação aceita ainda depende da confirmação do estado final. Ao cancelar em transação, o banco desfaz as alterações.
6. A interface pagina a renderização local de listas. Cenas, arquivos e renderizações usam 60 itens, seleções de arquivos usam 80, trechos e validação usam 50 e versões usam 20. As listas ainda podem ser transferidas inteiras. Ao abrir a ficha, os vínculos são carregados conforme a necessidade.

## Dados e limites da interpretação

A produção é um conjunto de registros locais com referências para arquivos da pasta autorizada. A última cena é determinada pela atualização registrada, com desempate por identificador. Atividades externas não gravadas ficam desconhecidas. A indicação de arquivo ausente depende do último inventário. Metadados de arquivos sem mudança podem ser reaproveitados. Tamanho e data de modificação não provam igualdade de conteúdo.

O trilho ordena o recorte atual por início. Os blocos têm largura de leitura constante. Os tempos escritos informam a duração. Versões distinguem inclusão, remoção, mudança, igualdade e conteúdo não comparável quando falta hash. Renomear pode aparecer como remoção e inclusão. Checkpoints conservam o contexto. A validação vinculada observa o estado atual. A entrega produz relatórios locais e o usuário decide se copia o texto.

Não houve migração. O teste de transição abriu o mesmo perfil sintético em 1.1.0 e 1.2.0. Após fechar cada janela, verificou a integridade e as chaves estrangeiras e comparou por hash todas as linhas ordenadas de projects, scenes, files, versions, checkpoints, renders e activities. Houve igualdade nas sete tabelas. Não houve ensaio sobre produções particulares.
