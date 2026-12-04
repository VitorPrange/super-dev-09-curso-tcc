# PAM Agro — Dúvidas e decisões provisórias do TCC 2

Tudo o que decidi sozinho enquanto fazia os encontros. Cada item diz **o que ficou no código** e **o que preciso que você confirme**. Responda embaixo de cada um (ou só "ok") que eu corrijo.

Para achar no código, procure por `PLACEHOLDER` ou pelo arquivo citado.

## Encontro 2 — Login e configurações

1. **As telas de demonstração do TCC 1 agora pedem login.** A guarda `exigeLogin` protege todas as rotas dentro do layout. A rota `/login/erro` continua mostrando a variação estática do erro. Quer uma forma de ver as telas sem login (para a banca do TCC 1)?
2. **Sessão de 8 horas, sem renovação.** `JWT_EXPIRA_MINUTOS=480` no `.env`. Depois disso a tela volta ao login. "Manter conectado" guarda o token no `localStorage` (sobrevive a fechar o navegador); desmarcado, no `sessionStorage`. Está bom?
3. **"Esqueci minha senha" virou um texto** dizendo para trocar a senha pelo script `criar_usuario` do back-end, porque não há e-mail no sistema. Ok?
4. **Login aceita usuário ou e-mail.** O e-mail é opcional no cadastro do usuário.
5. **Configurações de preço e categorias:** a API está pronta, mas as telas C2 (aba 1) e C3 ainda mostram dados fixos. Ficou para depois porque cada encontro só exigia uma tela.

## Encontro 3 — Produtos

6. **Código de barras aceita só dígitos, de 8 a 14** (EAN-8, EAN-13, GTIN-14). Algum produto seu usa código com letras?
7. **Código interno:** EAN-13 começando com `2` (faixa de uso interno das lojas), em sequência: `2000000000015`, `2000000000022`… Ok?
8. **Estoque com casas decimais (até 3)**, para vender por kg ou litro. Se tudo for vendido por unidade, dá para trocar para inteiro.
9. **Baixo estoque:** saldo maior que 0 e menor ou igual ao mínimo. **Sem estoque:** saldo 0 ou negativo. (O mapa diz "saldo menor ou igual ao mínimo"; separei o zero para os dois selos não aparecerem juntos.)
10. **Produto restrito com a opção de C8 desligada:** além de sumir das listas, o detalhe dele (`/produtos/{id}`) responde "não encontrado". É isso que "não podem ser vistos de forma nenhuma" quer dizer?
11. **Preço travado e edição manual:** se você muda à mão o preço de um produto travado, o valor travado acompanha (o cadeado só impede a *sugestão* nas notas). Ok?
12. **Último custo:** fica vazio até a primeira nota aplicada com o produto.

## Encontro 4 — Importar XML

13. **Campos do cabeçalho ainda "não verificados" no layout:** usei `ide/nNF` (número), `ide/serie`, `ide/dhEmi` (emissão; `dEmi` nas versões antigas), `emit/CNPJ` ou `emit/CPF`, `emit/xNome`, `dest/CNPJ` e `protNFe/infProt/dhRecbto` (autorização). Os nomes são os do layout 4.00 que eu conheço, mas a sua lista de pendências pede conferir no Manual do Contribuinte. Está em `back-end/app/servicos/nfe.py` (procure `PLACEHOLDER`).
14. **Fornecedor produtor rural (CPF):** se o emitente tiver CPF em vez de CNPJ, ele vira fornecedor do mesmo jeito; a coluna se chama `cnpj`, mas guarda os 11 dígitos do CPF.
15. **Cada tentativa duplicada vira uma nota "Com erro"**, como manda o plano (N6). Se você importar o mesmo XML 5 vezes, aparecem 5 linhas de erro. Elas podem ser descartadas (somem da lista, mas ficam no banco). Prefere só mostrar o aviso na tela de importação, sem gravar?
16. **Parcelas da nota entram como "previstas"** e só viram contas a pagar quando a nota é aplicada (encontro 6). Se a nota for rejeitada, ficam canceladas.
17. **Destinatário diferente da loja** só gera aviso (a nota é importada). O aviso só aparece se o CNPJ da loja estiver preenchido em Configurações → Loja.
18. **XMLs de exemplo** ficam em `back-end/exemplos/xml/` (gerados por `python -m scripts.xml_exemplo`). São fictícios, com CNPJs e chaves inventados. Não procurei exemplos oficiais (o mapa pedia conferir se existem antes de inventar): se você achar os da SEFAZ, troco.
19. **Limites:** até 50 arquivos por envio e 5 MB por arquivo.

## Encontro 5 — Motor de preço e vendas restritas

20. **NCM restrito casa pelo começo:** cadastrar `3808` pega todo NCM que começa com 3808 (3808.91.99, 3808.93.24…). Para pegar só um NCM, cadastre os 8 dígitos. Ok?
21. **Opção de C8 desligada (não mostrar restritos):** os itens restritos da nota não aparecem nem na lista nem no contador "X ocultos". Eles continuam sendo cadastrados, precificados e entrando no estoque.
22. **Produto novo ignora margem individual:** item novo ainda não tem produto, então usa a margem da nota (se houver) ou a global. Depois de cadastrado, você pode dar margem individual.
23. **Redução começa como "Manter":** quando o preço sugerido é menor que o atual, a decisão inicial é manter o preço; para reduzir, é preciso escolher "Atualizar" e confirmar (Dec-11). Ao mudar o preço do item pelo menu ⋯, a confirmação é pedida de novo.
24. **Lista importada (CSV):** uma coluna com o código de barras; separador `;` ou `,`; a primeira linha é ignorada se não tiver número (cabeçalho). Importar uma lista nova **substitui** a anterior e liga a regra A3.
25. **Regras "palavra na descrição" e "fornecedor" começam desligadas** (as outras três, ligadas). Mudar regras não remarca produtos sozinho: é preciso "Reaplicar" (há uma prévia de quantos mudam).
26. **Rascunho da revisão:** as escolhas por item (preço manual, terminar em, marca "não é restrito" de item novo) ficam salvas no banco desde já, sem botão "Salvar". O estado da nota só vira "Rascunho" quando você salvar a decisão (encontro 6).
27. **"Terminar em" usa o preço calculado (sem arredondamento):** R$ 109,85 terminar em ,90 → R$ 109,90. Se o calculado for R$ 109,95 e você escolher ,50, fica R$ 109,50 (pode ser menor). Ok, ou deve sempre subir?

## Encontro 6 — Você decide e aplicar

28. **Escolhas salvas na hora:** cada clique da etapa 3 (cadastrar, vincular, manter, quantidade…) já fica no rascunho do banco. Por isso a janela "Você tem escolhas não salvas" (N7) não existe: nada se perde ao sair. "Revisar depois" só muda o estado para Rascunho e volta à lista com o aviso. Ok?
29. **Quando "Confirmar e aplicar" habilita:** o mapa diz "pelo menos 1 alteração" (cadastro, vínculo ou preço). Uma nota em que nada muda de preço mas a mercadoria entra no estoque ficaria presa. Deixei habilitar também quando há **entrada de estoque ou parcelas**. O número do botão continua contando só cadastros + vínculos + preços. (`app/servicos/aplicar.py`, procure `PLACEHOLDER`.)
30. **Item casado pelo código de barras:** ao aplicar, o sistema cria o vínculo fornecedor + código do fornecedor, para a próxima nota casar pelo vínculo. O último custo do produto é atualizado em todo item aplicado (exceto "Não cadastrar").
31. **Item vinculado a produto existente:** o preço **não** muda por padrão; há uma caixa "Atualizar também o preço". Reduzir exige confirmação, como nos outros.
32. **Cadastro rápido:** o preço do produto novo é o sugerido (ou o manual, se você editar pelo menu ⋯ na etapa 2). A unidade de venda vem da unidade da nota quando o fator é 1; com outro fator vem "UN". O código de barras da nota só é usado sozinho com fator 1 (N2).
33. **Parcelas:** as que vieram no XML não podem ser removidas; as adicionadas à mão podem, até aplicar. Ao aplicar viram contas "Abertas"; ao rejeitar, "Canceladas".
34. **Aviso de "nome parecido"** do N2 (já existe "Sal mineral 25 kg") ainda **não** foi feito. Precisa?
35. **Falha ao aplicar:** a transação é desfeita inteira (testado: erro no 2º item desfaz o preço do 1º). A tela mostra "Nada foi aplicado" com "Tentar de novo".

## Encontro 7 — Etiquetas, detalhe, histórico, início e sino

36. **Etiquetas:** entram os produtos cujo preço mudou pela nota e os novos (mesmo um produto novo com o preço sugerido). A marcação "atualizada" e a quantidade ficam guardadas por nota. A impressão usa a impressão do navegador (Ctrl+P), uma etiqueta por unidade pedida; o tamanho da etiqueta não foi definido (hoje 190 px de largura). Tem impressora de etiquetas específica?
37. **"Desfazer preços desta nota"** (N4, P3) **não** foi feito.
38. **Histórico:** "Ver detalhe" de nota leva ao detalhe da nota; os outros abrem o painel com antes/depois. O filtro "Notas (todas)" junta importada, aplicada, concluída e rejeitada. Coloquei também o tipo "Nota aplicada" (quando você confirma), além de "Nota concluída" (quando fecha as etiquetas).
39. **Sino:** os avisos são calculados na hora (não são gravados). "Marcar todos como lidos" guarda a hora; avisos que surgirem depois voltam a contar. "Estoque baixo" e "contas" contam como novos a cada dia, até resolver. "Notas novas" = notas pendentes recebidas depois do **acesso anterior** (o login guarda o anterior para o aviso não sumir na hora de entrar). Erro da busca na SEFAZ entra no encontro 10.
40. **Cartão "Itens com preço sugerido"** do Início soma novos + aumentos + reduções de todas as notas pendentes e leva à lista de notas pendentes (o mapa deixou o destino em aberto, I-1).
41. **Contas no Início:** coloquei um cartão de contas atrasadas / que vencem em 7 dias (não estava no Figma). Quer manter?
42. **Datas em português:** registrei o idioma pt-BR no Angular (as datas viram "3 de dezembro de 2026").

## Encontro 8 — Venda rápida e estoque

43. **Leitor e produto restrito (D14, detalhe):** com a opção de C8 desligada, o leitor responde "Código não cadastrado" para o produto restrito (ele some de tudo). Com a opção ligada, vende normalmente. Confirma? (`app/routers/vendas.py`, `PLACEHOLDER`.)
44. **Desconto na venda (D15, detalhe):** não existe. A venda usa o preço de venda atual.
45. **"Pedir forma de pagamento" desligado:** a venda grava a forma vazia, mesmo que a tela mande uma.
46. **Mesmo produto em linhas diferentes** na venda vira uma linha só (as quantidades somam).
47. **Estorno de venda:** devolve tudo ao estoque (movimento "Estorno") e lança uma **despesa** de estorno no financeiro, com o mesmo valor. Não há estorno parcial (só alguns itens). Precisa?
48. **Saída manual com tipo "Perda"** vira movimento "Perda"; os outros tipos (uso interno, devolução, avaria, vencimento, outro) viram "Saída manual" com o motivo. A data é sempre a de hoje (o Figma tinha campo de data; deixei de fora para não registrar saída no passado). Ok?
49. **Ajuste:** só as linhas com diferença geram movimento. Motivos: Contagem, Perda, Avaria, Vencimento, Outro (todos viram "Ajuste" com o motivo).
50. **Ainda não feitos:** "Exportar" movimentações (P3), "Som ao ler um código" (P3), "Adicionar categoria inteira" no ajuste.
51. **Telas de produto ainda estáticas:** o formulário de produto (P3) e o detalhe (P2) ainda não chamam a API (a lista P1 chama). O botão "Cadastrar produto com este código" da venda manda o código na URL (`?codigo=`), mas o formulário ainda não lê. Faço no fechamento se der tempo.

## Encontro 9 — Financeiro e fornecedores

52. **Valor pago diferente do valor da conta** (juros, desconto): aceito, a conta vira "Paga" mesmo assim e a saída no caixa é o valor pago. Não existe pagamento parcial (a conta continua aberta com o resto). Precisa?
53. **Data do pagamento:** pode ser no passado, não no futuro. Ok?
54. **Reabrir conta paga** gera um estorno (receita) do pagamento, com a data de hoje, e a conta volta a "Em aberto". Ok?
55. **Categoria do pagamento:** "Fornecedores" se a conta tem nota ou fornecedor; "Outros" se é conta manual sem fornecedor. A conta manual deveria ter campo de categoria (Energia, Aluguel…)?
56. **Categorias financeiras** são texto livre: as padrão (Vendas, Fornecedores, Energia, Água, Aluguel, Salários, Impostos, Outros) mais as que você digitar. Precisa de uma tela para gerenciar (renomear, juntar)?
57. **Estorno de lançamento** só vale para os manuais. Venda se estorna na Venda rápida; pagamento, reabrindo a conta.
58. **Fluxo de caixa:** calculado em Python, sem view no MySQL (o .md dizia "pode ser uma view"). O volume da loja é pequeno; se a banca pedir a view, faço. Contas atrasadas entram no previsto como "a pagar hoje".
59. **Fluxo com estornos:** estorno de venda aparece como saída e estorno de pagamento como entrada (valores brutos). Prefere mostrar o líquido (venda estornada some das entradas)?
60. **Filtro "Origem" do fluxo** existe no back (`origem=`), mas não coloquei na tela. Precisa?
61. **Remover vínculo** apaga o vínculo de verdade (fica no histórico com o antes). É a única exclusão do sistema: o vínculo é só um atalho para a próxima nota. Ok?
62. **Conta manual sem fornecedor** aparece com "—" na coluna Fornecedor. Fornecedor de conta manual só pode ser um dos fornecedores de nota (não dá para cadastrar fornecedor à mão, ex.: Celesc). Precisa?

## Encontro 10 — SEFAZ (homologação)

> Nada aqui foi testado contra a SEFAZ de verdade: não tenho o certificado da loja. Os testes usam um certificado autoassinado gerado na hora e respostas de exemplo no formato da NT 2014.002. Quando você tiver o .pfx de homologação, o primeiro teste real é o botão "Buscar notas agora" em Configurações > Conexão com a SEFAZ.

63. **UF de quem consulta (`cUFAutor`)** está fixa em 42 (Santa Catarina) em `app/servicos/sefaz.py`. Qual é a UF da loja? Coloco um campo UF em Configurações > Loja?
64. **Senha do certificado:** quando enviada pela tela, fica no arquivo `back-end/secrets/certificado.senha` (fora do git e do banco). Se `CERTIFICADO_SENHA` estiver no `.env`, ela vence. Pode ser assim ou prefere só pelo `.env` (aí a tela não pede senha)?
65. **Cadeia de certificados da SEFAZ (ICP-Brasil):** o Python pode recusar o HTTPS da SEFAZ se a cadeia ICP-Brasil não estiver instalada. Deixei `SEFAZ_CA_BUNDLE` no `.env` para apontar o arquivo .pem da cadeia. Não verificado.
66. **Assinatura dos eventos (ciência e manifestação):** **não implementada** (é o risco do .md). A ciência e a manifestação ficam gravadas no PAM como "pendente de envio" e a tela avisa. Isso também significa que, em homologação, a nota que chegou só com resumo **não recebe os itens** (a SEFAZ só libera o XML completo depois da ciência aceita). Para a banca: mostrar o fluxo com "Importar XML" e explicar a limitação, ou tento a assinatura com a biblioteca `signxml` no tempo que sobrar?
67. **Endereços da SEFAZ** (`hom1.nfe.fazenda.gov.br/NFeDistribuicaoDFe/...` e `.../NFeRecepcaoEvento4/...`) vieram da documentação, não testados.
68. **Produção** está bloqueada na tela (só homologação). Ok até falar com o contador (D16)?
69. **Agendador:** busca a cada 61 minutos dentro do processo do FastAPI (APScheduler), só se houver certificado. Funciona com um worker só (`fastapi run` padrão). Ok?
70. **CNPJ do certificado:** lido do nome do titular (`RAZÃO SOCIAL:CNPJ`), padrão do e-CNPJ. Se o seu certificado vier diferente, a busca usa o CNPJ de Configurações > Loja.
71. **Eventos de cancelamento** que chegam pela distribuição (`resEvento`, `procEventoNFe`) são ignorados por enquanto. A nota cancelada pelo fornecedor continua aparecendo normal. Precisa tratar?
72. **Justificativa da "Operação não realizada":** 15 a 255 caracteres (NT 2020.001, não conferido).
73. **Nota importada à mão** (sem ciência) também pode receber manifestação final pela tela `/notas/:id/manifestacao`. Ok?

## Telas ligadas à API depois do encontro 11

74. **Endereço e logomarca da loja** (Configurações > Loja) não têm campo no banco: a tela mostra os campos, mas eles não são salvos (PLACEHOLDER em `config/loja.ts`). Crio as colunas (endereço em texto, logomarca como arquivo em `uploads/`)? Alterar nome/CNPJ da loja e o perfil (nome, e-mail) também não grava no histórico. Deveria?
75. **Vendas restritas (C8):** ligar/desligar regra só vale depois de "Salvar regras"; adicionar ou remover um valor (NCM, categoria, palavra, fornecedor, lista CSV) salva na hora. Depois de qualquer mudança aparece o "Reaplicar aos produtos cadastrados?" com a prévia. Ok assim? O NCM vale pelo começo do código ("3808" pega todos os 3808.xx.xx).
76. **Telas que continuam estáticas (só o desenho):** Configurações > Notificações e o primeiro acesso (assistente). O back não tem rotas para elas ainda. Precisam funcionar para a banca?

## Contas: Entrar, Criar conta e Esqueci minha senha

> Feito: o Entrar tem sempre **Criar conta** e **Esqueci minha senha**, como em qualquer sistema. Nada depende de haver ou não usuário no banco e nada "aparece uma vez só". O "Esqueci" manda um link por e-mail (vale 1 hora e uma vez). Também ficaram prontos: endereço da loja, Configurações > Notificações, checklist real do primeiro acesso e a caixa de conexão da barra lateral. Isso responde a dúvida 74 e parte da 76.

77. **E-mail de verdade:** sem `SMTP_HOST` no `.env`, o e-mail do "Esqueci minha senha" vira arquivo `.eml` em `back-end/emails/`. Para mandar de verdade, preencha `SMTP_*` (Gmail: `smtp.gmail.com`, porta 587 e uma **senha de app**, não a senha da conta). Qual conta de e-mail a loja vai usar para enviar? Não testei com um servidor SMTP real.
78. **Contas e dados da loja:** qualquer conta criada vê e mexe em tudo (mesmo catálogo, notas e financeiro), porque é uma loja só. Não há papéis (ex.: funcionário que só faz venda rápida). Se o cadastro ficar aberto na rede da loja, qualquer pessoa na rede pode criar conta. Ok para o TCC, ou o "Criar conta" precisa de algum controle (ex.: só alguém logado cria contas, ou aprovação)?
79. **Seu banco `pam_agro` não tem nenhuma conta** (por isso você não conseguia entrar). Abra o PAM e use "Criar conta".
80. **Limites:** 10 senhas erradas no login e 5 pedidos de link a cada 15 minutos, por IP, na memória do servidor (reiniciar o back-end zera). O link vale 1 hora; pedir outro invalida o anterior. Trocar a senha derruba as outras sessões abertas. Ok?
81. **Etiquetas (N3) são só lembrete:** a etapa 4 lista os produtos com preço novo (e os produtos novos) para trocar a etiqueta de preço na prateleira, com "trocada" em cada um, "Marcar todas" e "Concluir". Saíram "Imprimir etiquetas", a prévia de impressão, "Qtd. de etiquetas" e a logomarca da loja (que só existia para a impressão). O mapa de telas (N3) foi atualizado.
82. **Ainda de demonstração (TCC 1):** o link "Mapa de telas (demonstração)" na barra lateral e as rotas de variação estática (`/login/erro`, `/notas/vazio`, `/venda/vazio` etc.). Funcionam, mas mostram dados fixos. Tiro antes da banca?
83. **Confirmação de e-mail no cadastro** (mandar um link para confirmar antes de liberar a conta) não existe. Precisa?
