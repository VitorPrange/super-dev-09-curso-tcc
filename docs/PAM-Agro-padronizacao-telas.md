# PAM Agro — auditoria de consistência das telas

Branch: `refactor/consistencia-telas`. Análise feita tela por tela no `front-end/src/app/pages`.

## 1. Como cada tela está montada hoje

| Tela | Título (h1) | Quadro de totais (KPI) | KPI clicável? | Abas | Botão de voltar |
|---|---|---|---|---|---|
| Início | "Olá, fulano…" | 4 | **sim** (links) | — | — |
| Notas fiscais (lista) | Notas fiscais | 4 (com ícone) | **não** (mas os chips abaixo fazem o mesmo filtro) | — | — |
| Importar XML | Importar XML | — | — | — | "← Notas fiscais" (botão) |
| Detalhe da nota | NF-e 123 · Fornecedor | — | — | botões **dentro** da coluna, dentro de card | "← Notas fiscais" |
| Entenda os itens (etapa 2) | Entenda os itens da nota | — | — | etapas 1–4 | "← Notas fiscais" |
| Você decide (etapa 3) | Você decide o que vai mudar | — | — | etapas 1–4 | "← Voltar aos itens" |
| Etiquetas (etapa 4) | Atualize as etiquetas na loja | — | — | etapas 1–4 | **nenhum** |
| Manifestações pendentes | Manifestações pendentes | — | — | — | "← Notas fiscais" |
| Manifestação final | Manifestação final | — | — | — | "← Pendentes" |
| Venda rápida | Venda rápida | — | — | — | — |
| Produtos (catálogo) | Produtos | **nenhum** | — | abas escritas **à mão** (sem `aria-current`) | — |
| Movimentações | Movimentações de estoque | — | — | componente `app-abas-estoque` | — |
| Ajuste de estoque | Ajuste de estoque | — | — | componente | — |
| Saída manual | Saída manual | — | — | componente | — |
| Fornecedores (lista) | Fornecedores | — | — | abas escritas **à mão** de novo | — |
| Detalhe do fornecedor | apelido | 3 (sem ícone) | não | botões **dentro de um card** | "← Fornecedores" |
| Detalhe do produto | nome do produto | 3, **só na aba Estoque** | não | links (rotas), **fora** de card | **nenhum** |
| Novo/Editar produto | Novo produto / Editar produto | — | — | — | "Cancelar" |
| Contas a pagar | **Financeiro** | 4 (sem ícone) | não (o filtro "Situação" faz o mesmo) | `app-abas-financeiro` | — |
| Fluxo de caixa | **Financeiro** | 3–4 (sem ícone) | não | `app-abas-financeiro` | — |
| Lançamentos | **Financeiro** | — | — | `app-abas-financeiro` | — |
| Histórico | Histórico | — | — | — | — |
| Configurações (7 telas) | **Configurações** (igual em todas) | — | — | menu lateral próprio; **Preços tem abas a mais dentro** | — |

## 2. Diferenças estruturais (têm motivo, ficam)

Essas diferenças vêm do tipo de tela, não de descuido:

- **Barra de etapas 1→4** só no fluxo da nota (itens → decisão → etiquetas). É um passo a passo, as outras telas não são.
- **Menu lateral das Configurações** no lugar de abas: são 7 páginas, abas não caberiam.
- **Coluna de margem à direita (`split`)** em formulários e telas de ação (Venda, Ajuste, Importar, Decisão, Novo produto): o resumo e o botão final ficam sempre visíveis.
- **Início** é painel: KPIs + nota em destaque + avisos. Ele é diferente de propósito.
- **Histórico** é linha do tempo agrupada por dia, não tabela. Combina com o conteúdo.
- **Login, cadastro e senha** ficam fora da moldura (sem barra lateral).
- **Ter ou não ter KPI** depende de existir um número que valha olhar (Histórico e Lançamentos não têm; tudo bem).

## 3. Diferenças por descuido (é aqui que entra a padronização)

### 3.1 Quadro de totais (KPI)
- Clicável no Início, não clicável no resto, **mesmo quando existe filtro igual logo abaixo** (Notas: "Aguardando você", "Concluídas" etc. já são chips; Contas: "Atrasadas" já é opção do filtro "Situação").
- Markup diferente: Início e Notas usam rótulo + ícone; Contas, Fluxo, Fornecedor e Produto só rótulo.
- Mesmo assunto com ícone e cor diferentes: "manifestação pendente" é `clock` amarelo no Início e `alert` vermelho em Notas; "notas novas" é `file` azul no Início e `clock` amarelo em Notas.
- Valor carregando: Notas mostra "…" em cada número; Contas e Fluxo escondem o quadro inteiro.

### 3.2 Abas
- Produtos e Fornecedores escrevem as abas à mão em vez de usar `app-abas-estoque`. Resultado: `<div>` num, `<nav>` noutro, `aria-current` faltando, e qualquer mudança precisa ser feita em 3 lugares.
- Telas de detalhe põem as abas em lugares diferentes: no Produto, logo abaixo do cabeçalho; no Fornecedor, dentro de um card abaixo dos KPIs; na Nota, dentro da coluna esquerda.
- Configurações → Preços tem abas dentro de uma tela que já tem menu lateral (navegação dentro de navegação).

### 3.3 Título nas seções com abas
- Produtos/Estoque: cada aba tem título próprio ("Movimentações de estoque", "Ajuste de estoque"…), mas a aba Catálogo se chama "Produtos" e a aba Fornecedores, "Fornecedores".
- Financeiro: as 3 abas têm o mesmo título "Financeiro" e a mesma descrição.
- Configurações: as 7 telas têm o mesmo título "Configurações" e a mesma descrição "Ajuste o PAM ao jeito da sua loja".

### 3.4 Botão de voltar
- Às vezes existe, às vezes não (Detalhe do produto e Etiquetas não têm).
- O texto muda: "Notas fiscais", "Voltar aos itens", "Pendentes", "Fornecedores", "Cancelar".
- Aparece no meio dos botões de ação, antes do botão principal.

### 3.5 Busca e filtros
- **Comportamento diferente**: em Notas, Produtos, Fornecedores e Itens a busca filtra **enquanto digita**; em Movimentações, Contas, Lançamentos e Histórico só filtra **quando sai do campo ou aperta Enter**. O usuário não tem como saber qual é qual.
- Filtro de data: em Notas o "De/até" fica fora da caixa; nas outras telas fica dentro.

### 3.6 Estado vazio e carregando
- Quatro jeitos de mostrar "não tem nada": bloco `.empty` dentro de card; bloco `.empty` dentro de uma linha da tabela; só uma linha cinza na tabela; `h2` numas, `h3` noutras.
- `style="color:var(--ink)"` repetido em 15 lugares, porque a regra `.empty h3` não existe.
- "Carregando…" aparece em algumas tabelas; em outras, a tabela fica vazia sem aviso.

### 3.7 Selos, cores e textos
- Produto desligado: selo **verde** "Desativado" na lista; selo cinza "Inativo" no detalhe.
- Quantidade que entra: **verde** em Movimentações; **azul** no Detalhe do produto, no Ajuste, nos Lançamentos e no Fluxo.
- Sinal de menos: "−" (sinal de menos de verdade) em Movimentações e Ajuste; "-" (hífen) no Detalhe do produto.
- Separador: "NF-e 123 **•** Fornecedor" no Início, Itens, Decisão e Etiquetas; "NF-e 123 **·** Fornecedor" em Notas, Detalhe e Manifestação.
- Formatos de data: `dd/MM · HH:mm`, `dd/MM/yyyy • HH:mm`, `dd/MM/yyyy 'às' HH:mm` e `dd/MM`, misturados sem regra.

### 3.8 Ações na linha da tabela
- Produtos: botões pequenos ("Editar", "Desativar").
- Categorias, Fornecedor, Lançamentos, Contas: links de texto separados por "·".
- Notas, Manifestações, Contas: botão `sm` para o próximo passo (esse caso está certo).

### 3.9 Avisos de erro
- A mesma situação ("não deu certo") aparece às vezes como aviso amarelo (`alert warn`) e às vezes como vermelho (`alert err`).

### 3.10 Pequenos defeitos achados no caminho
- `Lançamentos`: sobrou uma `<div>` vazia envolvendo o card (resto de uma coluna lateral que foi tirada).
- `Detalhe do produto` → "Ajustar estoque" abre o Ajuste **sem o produto escolhido**.
- A classe `menu-cell` (feita para o botão "⋯", com 44px) está sendo usada para a coluna de ações de Produtos, que tem dois botões.

## 4. Regras adotadas (o padrão do sistema daqui para frente)

### Navegação e títulos
- **Menu**: o item "Produtos" virou **"Produtos e estoque"**. As 5 abas continuam juntas (Catálogo, Movimentações, Ajuste de estoque, Saída manual, Fornecedores), todas pelo componente `app-abas-estoque`. O caminho do topo segue o mesmo nome ("Produtos e estoque / Ajuste de estoque").
- **Título (h1) = nome da página**, com uma frase própria explicando a página. O grupo aparece no menu e no caminho do topo.
  - Antes: "Financeiro" nas 3 abas → agora "Contas a pagar", "Fluxo de caixa", "Lançamentos".
  - Antes: "Configurações" nas 7 telas → agora "Loja e conta", "Preços", "Categorias", "Estoque e vendas", "Vendas restritas", "Conexão com a SEFAZ", "Notificações".
  - Antes: "Produtos" na aba Catálogo → agora "Catálogo de produtos".
- **Botão de voltar**: toda tela que não está no menu tem, no cabeçalho, o botão "← Nome da tela de cima", sempre o primeiro da fileira. Formulário continua com "Cancelar".
  - Detalhe do produto → "← Catálogo" (não tinha). Etiquetas → "← Notas fiscais" (não tinha). Decisão: "Voltar aos itens" → "← Itens da nota". Manifestação: "Pendentes" → "← Manifestações pendentes".
- **Abas de tela de detalhe**: sempre logo abaixo do cabeçalho (ou do quadro de totais), fora de card.

### Quadro de totais (KPI): componente `appTotal`
- Todo total tem rótulo, ícone, número e legenda (`shared/total.ts`).
- **Clicável quando existe um filtro que mostra exatamente aquele número.** Clicar liga o filtro e marca o total; clicar de novo desliga.
  - Notas fiscais: os 4 totais ligam os chips "Pendentes", "Etiquetas pendentes", "Manifestação pendente" e "Concluídas".
  - Contas a pagar: "A vencer (7 dias)", "Vencem hoje" e "Atrasadas" filtram a lista; "Pagas no mês" abre o Fluxo de caixa só com as contas pagas do mês.
  - Detalhe do fornecedor: cada total abre a aba correspondente.
  - Início: todos levam para a tela certa, já filtrada.
- Total só informativo (Fluxo de caixa, saldo e mínimo do produto) não reage ao mouse.
- Trocas decididas:
  - Detalhe do produto: "Saídas nas últimas movimentações" (sem período) → **"Saídas nos últimos 30 dias"** (venda + saída manual + perda − estorno de venda, campo novo `saidas_30_dias` na API). Clicar abre Movimentações desse produto desde 30 dias atrás.
  - Início: "Itens com preço sugerido" (levava ao mesmo lugar que "Novas notas") → **"Contas a vencer em 7 dias"**, que abre Contas a pagar já filtrada. O aviso de contas abaixo dos totais ficou só para contas atrasadas.

### Cores, textos e símbolos
- **Verde = entra, vermelho = sai** (estoque e dinheiro), em todas as telas.
- Produto desligado: selo cinza **"Desativado"** em todo lugar.
- Número negativo com o sinal de menos de verdade ("−"), não hífen.
- Separador "·" (não "•").
- Aviso **vermelho** = algo falhou; **amarelo** = atenção, nada falhou.

### Listas
- Busca filtra **enquanto digita** em todas as telas.
- Filtro de data com o rótulo dentro da caixa ("De", "Até").
- Filtro de estado/tipo é um campo de escolha na linha da busca, não uma fileira de botões (Notas fiscais: os 9 botões de estado viraram o campo "Estado", com a contagem de cada um; os KPIs acima são os atalhos dos mais usados).
- Lista vazia: bloco `.empty` (ícone + título + texto + ações); enquanto carrega, "Carregando…".
- Ação de linha: botão pequeno só para o próximo passo principal (Analisar, Manifestar, Registrar pagamento); o resto é link de texto separado por "·".

### Controles de formulário (nada com a cara do navegador)
- **Lista de escolha**: `<app-escolha>` com `<app-opcao>` no lugar de todo `<select>` (19 campos). A lista aberta tem o estilo do sistema e funciona pelo teclado (setas, Enter, Esc, primeira letra).
- **Data**: `<app-data>` no lugar de todo `<input type="date">` (13 campos). Dá para digitar dd/mm/aaaa (as barras entram sozinhas) ou escolher no calendário do sistema, com "Hoje" e "Limpar". `max` bloqueia dias futuros (data do pagamento).
- **Checkbox**: caixa do sistema (azul quando marcada). Nas configurações que ligam/desligam algo ("Permitir saldo negativo", "Arredondar preços"), vira **chave** (`class="switch"`).
- Arquivo (.xml, .pfx, .csv): o campo do navegador fica escondido atrás de um botão do sistema.

### Defeitos corrigidos no caminho
- "Ajustar estoque" no detalhe do produto agora abre o Ajuste já com o produto.
- "Ver todas →" das movimentações do produto não filtrava pelo produto (parâmetro com nome errado).
- Lançamentos: `<div>` sobrando em volta do card.
- Fluxo de caixa: regra de CSS das barras repetida.
- Avisos do sino de contas atrasadas/vencendo agora abrem Contas a pagar já filtrada.

### Fica para depois (não mexido)
- Configurações → Preços ainda tem abas dentro de uma tela que já tem menu lateral.
- O campo `propostas_preco` continua na API do Início, mas a tela não usa mais.
- O Catálogo de produtos não tem quadro de totais (poderia ter: total, baixo estoque, sem estoque, venda restrita, todos clicáveis).
