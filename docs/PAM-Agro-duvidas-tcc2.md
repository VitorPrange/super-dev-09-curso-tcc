# PAM Agro — Dúvidas e decisões provisórias do TCC 2

Aqui estão as coisas que decidi sozinho durante os encontros. Cada item diz **como ficou** e, quando precisa, **o que eu pergunto**. Os números seguem os mesmos de antes, para você poder responder "a 12 está ok".

Legenda:
- ✅ **Respondida**: você já respondeu e o sistema está de acordo.
- ❓ **Falta responder**: preciso da sua resposta.
- ℹ️ **Só aviso**: não precisa responder, é só para você saber como ficou.

Os caminhos de tela são escritos como no menu. Exemplo: **Configurações > Vendas restritas > Mostrar itens de venda restrita** é o interruptor "Mostrar itens de venda restrita" dentro da aba "Vendas restritas" das Configurações.

---

## Entrar no sistema e conta

1. ✅ **Ver as telas sem login.** Você respondeu que não precisa: é só criar uma conta e entrar.

2. ✅ **Ficar conectado no computador.** Você perguntou se dava para deixar uma credencial salva. Agora dá:
   - Com a caixa **"Manter conectado neste computador (30 dias)"** marcada no Entrar, o PAM lembra de você por 30 dias, mesmo fechando o navegador ou desligando o computador.
   - Sem a caixa marcada, a sessão vale 8 horas e acaba ao fechar o navegador.
   - Clicar em **Sair** ou trocar a senha encerra antes do prazo.
   - Os 30 dias podem mudar no arquivo de configuração do back-end (`JWT_EXPIRA_DIAS_MANTER`).

3. ✅ **"Esqueci minha senha".** O texto antigo (dizia para trocar a senha por um script) estava desatualizado. Hoje o botão **Esqueci minha senha** do Entrar pede o seu e-mail e manda um link para criar uma senha nova. O link vale 1 hora e só pode ser usado uma vez. Veja também as dúvidas 77 a 83.

4. ✅ **Entrar com usuário ou e-mail.** Você marcou como relevante: os dois funcionam no Entrar. O e-mail agora é obrigatório ao criar a conta, porque é para ele que vai o link de "Esqueci minha senha".

5. ✅ **Telas de Preços e de Categorias.** Você marcou como relevante. As duas já estão ligadas ao banco: **Configurações > Preços** salva a margem e **Configurações > Categorias** cria, renomeia, desativa e exclui de verdade.

## Produtos

6. ✅ **Código de barras só com números** (de 8 a 14 dígitos). Você confirmou que é só número mesmo.

7. ✅ **Código interno: saiu.** Você explicou que não precisa: a ração a granel já sai da balança com etiqueta e código de barras, e o produto embalado na loja sem código é achado pela busca. O botão "Gerar código interno" foi tirado do cadastro do produto e da revisão da nota. Como fica na **Venda rápida**:
   - Clique em **"Buscar produto pelo nome"** e digite parte do nome.
   - Cada clique no produto achado soma 1 na venda (a busca fica aberta e mostra "2 na venda", "3 na venda"...).
   - Para kg ou litro, digite a quantidade direto na linha do item (ex.: 2,5).

8. ✅ **Estoque com casas decimais.** Você aprovou e pediu a opção de trocar para inteiro. Feito:
   - **Configurações > Estoque e vendas > Quantidades só em números inteiros.**
   - **Ligado:** Venda rápida, Saída manual e Ajuste de estoque só aceitam 1, 2, 3... (recusam 1,5).
   - **Exceção:** produtos vendidos por kg, g, litro, ml ou metro continuam aceitando decimais (ex.: 1,5 kg de milho a granel).
   - **Desligado (padrão):** aceita até 3 casas decimais em tudo.

9. ✅ **Selos de estoque.** "Estoque baixo" aparece quando o saldo é maior que zero e menor ou igual ao mínimo. "Sem estoque" aparece com saldo zero ou negativo. Você aprovou.

10. ✅ **Produto de venda restrita escondido.** Confirmado: com **Configurações > Vendas restritas > Mostrar itens de venda restrita** desligado, os restritos somem das listas e da busca, e o endereço da página do produto mostra "Produto não encontrado".

11. ✅ **Preço travado.** Confirmado: o cadeado só impede a sugestão da nota; mudar o preço à mão continua valendo.

12. ℹ️ **Último custo** fica vazio até a primeira nota com esse produto ser aplicada.

## Importar nota (XML)

13. ℹ️ **Campos da nota ainda não conferidos no manual oficial:** número, série, data de emissão, CNPJ/CPF e nome do fornecedor, CNPJ do destinatário e data de autorização. Usei os nomes que conheço do layout 4.00 da NF-e. Falta conferir no Manual do Contribuinte (está na sua lista de pendências).

14. ℹ️ **Fornecedor produtor rural (com CPF):** vira fornecedor do mesmo jeito; o CPF fica no campo onde fica o CNPJ.

15. ✅ **XML repetido ou com problema só avisa.** Agora o arquivo repetido (ou que não é uma NF-e válida) aparece só no resultado da tela **Notas fiscais > Importar XML** ("NF-e 107 já foi importada em 03/12/2026. Nada foi gravado de novo.", com o link "Ver nota"). Não cria mais nota "Com erro" na lista, e o filtro "Com erro" saiu.

16. ℹ️ **Parcelas da nota** entram como "previstas" e só viram contas a pagar quando você confirma a nota. Se rejeitar a nota, elas são canceladas.

17. ℹ️ **Nota de outra loja.** Se o CNPJ do destinatário for diferente do CNPJ da loja, a nota é importada mesmo assim, com um aviso. O aviso só funciona com o CNPJ preenchido em **Configurações > Loja**.

18. ✅ **XMLs de exemplo.** Você disse que é irrelevante por enquanto (o sistema ainda está em teste).

19. ℹ️ **Limites da importação:** até 50 arquivos por vez, 5 MB cada.

## Preço sugerido e vendas restritas

20. ❓ **Regra de NCM em Vendas restritas (explicação).** O NCM é o código de 8 números que vem em cada item da nota e diz o tipo de mercadoria (ex.: `3808.91.99` é um inseticida). Em **Configurações > Vendas restritas > NCM** você cadastra os NCMs dos produtos de venda restrita, e todo produto da nota com esse NCM é marcado como restrito sozinho.
    - **Como funciona hoje:** dá para cadastrar só o começo. Cadastrar `3808` pega **todos** os NCMs que começam com 3808: inseticidas (3808.91...), fungicidas (3808.92...), herbicidas (3808.93...) etc. Cadastrar `3808.93` pega só os herbicidas. Cadastrar os 8 números (`3808.93.24`) pega só aquele.
    - **Pergunta:** pode ser assim (começo do código), ou você prefere que só valha o NCM completo, de 8 números?

21. ℹ️ **Itens restritos numa nota**, com **Mostrar itens de venda restrita** desligado: não aparecem na lista da nota nem no contador de itens ocultos. Mesmo assim eles são cadastrados, recebem preço e entram no estoque.

22. ℹ️ **Produto novo usa a margem da nota ou a margem geral.** Ainda não existe produto para ter margem própria. Depois de cadastrado, você pode dar uma margem só para ele.

23. ℹ️ **Preço menor começa como "Manter".** Quando a sugestão é *menor* que o preço atual, o PAM deixa marcado "Manter o preço". Para baixar, você escolhe "Atualizar" e confirma.

24. ℹ️ **Lista de códigos restritos (arquivo CSV)**, em **Configurações > Vendas restritas > Lista importada**:
    - uma coluna com o código de barras;
    - separador `;` ou `,`;
    - o cabeçalho é ignorado.

    Importar uma lista nova **substitui** a anterior e liga essa regra.

25. ℹ️ **Regras de venda restrita.** "Palavra na descrição" e "Fornecedor" começam desligadas; as outras três começam ligadas. Mudar uma regra não remarca os produtos sozinho: aparece a pergunta "Reaplicar aos produtos cadastrados?", com uma prévia de quantos mudam.

26. ℹ️ **Escolhas da revisão salvas na hora.** Preço à mão, "terminar em" e "não é restrito" ficam guardados assim que você mexe, sem botão Salvar.

27. ✅ **Arredondamento automático + "Terminar em".** Entendi a intenção e mudei:
    - **Configurações > Preços > Arredondar preços sugeridos** agora vem **ligado**: o preço sugerido já sai arredondado (R$ 109,85 → R$ 109,90). Liguei também na sua loja.
    - Para outro final, use **"Terminar em…"** no menu ⋯ do item da nota (ex.: ,99 → R$ 109,99).
    - O "Terminar em" agora **sempre sobe**: R$ 109,85 terminar em ,50 vira R$ 110,50 (antes baixava para R$ 109,50).

## Revisar a nota e confirmar

28. ℹ️ **Nada se perde ao sair da revisão.** Cada clique já fica salvo, por isso não existe a janela "Você tem escolhas não salvas". **"Revisar depois"** só deixa a nota como Rascunho e volta para a lista.

29. ✅ **Quando o botão "Confirmar e aplicar" libera.** Confirmado: libera também quando a nota só tem entrada de estoque ou parcelas.

30. ℹ️ **Item reconhecido pelo código de barras:** ao confirmar, o PAM guarda o vínculo com o código daquele fornecedor, para reconhecer direto na próxima nota. O último custo do produto é atualizado em todo item confirmado (menos nos marcados "Não cadastrar").

31. ℹ️ **Item ligado a um produto que já existe:** o preço **não** muda, a menos que você marque "Atualizar também o preço". Baixar o preço pede confirmação.

32. ℹ️ **Cadastro rápido pela nota:**
    - **Preço:** o sugerido, ou o que você digitou.
    - **Unidade:** a da nota, quando 1 da nota = 1 na loja; senão, "UN".
    - **Código de barras:** o da nota, só nesse mesmo caso (1 para 1).

33. ℹ️ **Parcelas.** As que vieram no XML não podem ser apagadas; as que você adicionou podem, até confirmar a nota. Ao confirmar, viram contas a pagar "Em aberto"; ao rejeitar, "Canceladas".

34. ✅ **Aviso de nome parecido: feito.** Quando um item novo da nota tem nome parecido com um produto que já existe (ex.: "SAL MINERAL BOVINO 25KG" na nota e "Sal mineral 25 kg" no catálogo):
    - na etapa **Entender os itens**, o item mostra "Nome parecido com ...";
    - na etapa **Revisar e confirmar**, aparece o aviso "Já existe produto com nome parecido. É o mesmo?" com o botão **Vincular a "..."**, que liga o item ao produto existente em vez de cadastrar repetido.

35. ℹ️ **Erro ao confirmar.** Se der erro no meio, nada é gravado (nem os itens que já tinham passado). A tela mostra "Nada foi aplicado" e o botão "Tentar de novo".

## Etiquetas, histórico, Início e sino

36. ✅ **Atualizar etiquetas é só um lembrete.** Depois de confirmar uma nota, a etapa **Atualizar etiquetas** lista os produtos que mudaram de preço e os novos, para você trocar a etiqueta de preço na prateleira. Cada produto tem a caixa "Etiqueta trocada", e há "Marcar todas como trocadas" e "Concluir". O PAM não imprime nada e não pede quantidade.

37. ✅ **"Desfazer preços desta nota": feito.** Fica na **página da nota** (Notas fiscais > clicar na nota), no botão **"Desfazer preços desta nota"**, para notas já confirmadas. Exemplo de uso: você confirmou a nota e depois percebeu que esqueceu de trocar a margem.
    - Antes de desfazer, mostra a lista: produto, preço que a nota colocou e o preço que volta.
    - Volta só os produtos que já existiam (produto novo não tem "preço de antes").
    - Se você mudou o preço de algum produto de novo depois da nota, esse fica como está (e a lista avisa).
    - Fica registrado no histórico ("Preços da NF-e 107 desfeitos (2 produtos)"), com o antes e o depois.
    - Lembrete: depois de desfazer, as etiquetas da prateleira também precisam voltar.

38. ℹ️ **Histórico:**
    - Em linhas de nota, **"Ver detalhe"** abre a página da nota. Nas outras, abre o painel com o antes e o depois.
    - O filtro "Notas (todas)" junta importada, aplicada, concluída e rejeitada.
    - Existem dois registros separados: "Nota aplicada" (ao confirmar) e "Nota concluída" (ao terminar as etiquetas).

39. ℹ️ **Sino de avisos:**
    - Os avisos são calculados na hora.
    - "Marcar todos como lidos" guarda o horário; o que surgir depois volta a contar.
    - "Estoque baixo" e "contas" voltam a aparecer todo dia até resolver.
    - "Notas novas" são as que chegaram desde o seu acesso anterior.
    - Dá para desligar cada tipo em **Configurações > Notificações**.

40. ℹ️ **Cartão "Itens com preço sugerido" do Início** soma os itens novos, os aumentos e as reduções de todas as notas pendentes, e leva à lista de notas pendentes.

41. ✅ **Cartão de contas no Início.** Fica.

42. ℹ️ **Datas em português** ("3 de dezembro de 2026").

## Venda rápida e estoque

43. ✅ **Leitor e produto restrito.** Confirmado.

44. ✅ **Sem desconto na venda.** Confirmado.

45. ℹ️ Com **Configurações > Estoque e vendas > Pedir forma de pagamento** desligado, a venda fica sem forma de pagamento.

46. ℹ️ **Mesmo produto bipado duas vezes** vira uma linha só, com as quantidades somadas.

47. ✅ **Estorno da venda inteira.** Confirmado: não precisa estornar só alguns itens.

48. ✅ **Saída manual.** Confirmado.

49. ℹ️ **Ajuste de estoque:** só os produtos com diferença geram registro. Motivos: Contagem, Perda, Avaria, Vencimento, Outro.

50. ❓ **O que não foi feito (explicação).**
    - **"Som ao ler um código":** você disse que não precisa, porque o leitor já apita. ✅ Fica de fora.
    - **"Exportar" em Produtos > Movimentações:** um botão para baixar a lista de entradas e saídas do estoque como planilha (para abrir no Excel), por exemplo para mandar ao contador. **Precisa?**
    - **"Adicionar categoria inteira" no Ajuste de estoque:** em **Produtos > Ajuste de estoque**, você conta o que tem na prateleira e o PAM corrige o saldo. Hoje você adiciona os produtos um por um na lista da contagem. O botão colocaria de uma vez todos os produtos de uma categoria (ex.: todas as RAÇÕES), para fazer a contagem daquele corredor. **Precisa?**

51. ✅ **Telas de produto.** O cadastro, a edição e a página do produto já usam o banco. O botão **"Cadastrar produto com este código"** da Venda rápida já abre o cadastro com o código preenchido.

## Financeiro e fornecedores

52. ❓ **Pagar uma conta da nota com valor diferente (explicação).** Isso é em **Financeiro > Contas a pagar**, não na venda. Exemplo: a nota do fornecedor veio com um boleto de R$ 950,00 vencendo dia 10.
    - Se você paga atrasado, no dia 15, com juros: R$ 960,00. Ou paga adiantado com desconto: R$ 940,00.
    - Hoje, em "Registrar pagamento", você digita o valor que pagou de verdade (960 ou 940). A conta vira "Paga" e o fluxo de caixa mostra a saída real.
    - O que **não** existe é pagar só uma parte (ex.: pagar R$ 500 agora e deixar R$ 450 em aberto). **Precisa?**

    ✅ **Parcelas no crédito (o que você entendeu e achou interessante): feito.** Na Venda rápida, ao escolher **Cartão de crédito**, aparece "Parcelas no cartão" (à vista, 2x... 12x). Fica guardado na venda e aparece no histórico ("Crédito em 3x").

53. ❓ **Datas.** Duas coisas diferentes:
    - **Data do pagamento de uma conta** (Financeiro > Contas a pagar > Registrar pagamento): pode ser hoje ou um dia passado (ex.: pagou ontem e só registrou hoje), nunca no futuro. Ok?
    - **Data na Venda rápida e na Saída manual:** hoje a venda e a saída são sempre registradas com a data e a hora de agora. Você comentou que seria interessante ter data nelas. **Quer poder escolher outra data** (ex.: registrar hoje as vendas de ontem, que ficaram anotadas no papel)?

    ✅ **Fiado: feito.** Em **Venda rápida > Vendas de hoje**, o botão **"Venda só com valor"** registra uma venda só com o valor (ex.: R$ 200,00), sem passar os produtos e sem mexer no estoque, com forma de pagamento e o nome do cliente (ex.: "Fiado do seu Luiz"). Entra no financeiro como venda e no histórico como "Venda nº 5 só com valor — Fiado do seu Luiz — R$ 200,00 (Dinheiro)".

54. ❓ **Reabrir uma conta paga (explicação).** Em **Financeiro > Contas a pagar**, cada conta paga tem o link **"Reabrir"**, para quando você registrou um pagamento por engano (ex.: marcou a parcela de dezembro como paga, mas era a de novembro).
    - Ao reabrir, a conta volta para "Em aberto".
    - O pagamento errado não é apagado: o PAM lança uma devolução do mesmo valor no fluxo de caixa, com a data de hoje, e os dois ficam no histórico.

    Ok assim?

55. ✅ **Financeiro só das notas.** Você explicou que o Financeiro do PAM é só das contas das notas (e das vendas), sem aluguel, luz etc. Por isso saíram: o botão **"Nova conta"**, o formulário de **lançamento à mão** em Financeiro > Lançamentos e o filtro "Origem: da nota / manual" das contas. As perguntas sobre categoria de conta manual (55, 56 e 62) deixaram de existir.
    - **Atenção:** o seu handout (item 11, Financeiro) ainda diz "mais lançamento manual". Quer que eu ajuste o texto do handout, ou você ajusta?

56. ✅ **Categorias do financeiro.** Não se aplica mais (ver 55).

57. ℹ️ **Estornos no financeiro.** Venda se estorna na Venda rápida; pagamento de conta, reabrindo a conta (54).

58. ℹ️ **Fluxo de caixa** é calculado pelo back-end, não por uma "view" do banco (o volume da loja é pequeno). Contas atrasadas entram no previsto como "a pagar hoje". Se a banca pedir a view, eu faço.

59. ✅ **Fluxo de caixa com estornos.** Fica como está: a venda estornada continua aparecendo, e o estorno aparece como saída.

60. ❓ **Filtro por origem no fluxo de caixa (explicação).** Em **Financeiro > Fluxo de caixa**, a tabela "Movimento do caixa" lista tudo o que entrou e saiu no período, misturado: vendas, vendas estornadas e pagamentos das contas das notas. O filtro seria um seletor em cima dessa tabela para ver só um tipo. Exemplo: "Origem: só vendas" para somar quanto entrou de venda no mês, ou "só contas pagas" para ver quanto saiu para fornecedores. **Precisa?**

61. ℹ️ **Remover vínculo de produto com fornecedor** apaga o vínculo de verdade (fica registrado no histórico). É a única coisa que o sistema apaga, porque o vínculo é só um atalho para a próxima nota.

62. ✅ **Fornecedor em conta manual.** Não se aplica mais (ver 55).

## Busca automática de notas na SEFAZ (homologação)

> Nada aqui foi testado com a SEFAZ de verdade, porque ainda não tenho o certificado digital da loja. Quando você tiver o certificado de homologação (arquivo .pfx), o primeiro teste é o botão **"Buscar notas agora"** em **Configurações > Conexão com a SEFAZ**.

63. ❓ **Estado da loja.** A consulta à SEFAZ precisa do estado de quem consulta. Está fixo em Santa Catarina. Qual é o estado da loja? Ponho um campo "Estado" em **Configurações > Loja**?

64. ❓ **Senha do certificado.** Quando enviada pela tela, fica num arquivo separado no computador do back-end, fora do banco e do git. Se ela também estiver no arquivo de configuração (`CERTIFICADO_SENHA`), vale a do arquivo de configuração. Pode ser assim, ou prefere só pelo arquivo de configuração (aí a tela não pede senha)?

65. ℹ️ **Certificados da SEFAZ.** O Python pode recusar a conexão segura com a SEFAZ se os certificados do governo (ICP-Brasil) não estiverem instalados. Deixei uma opção no arquivo de configuração (`SEFAZ_CA_BUNDLE`) para apontar esse arquivo. Não verificado.

66. ❓ **Assinatura da ciência e da manifestação não foi feita.** É a parte mais arriscada.
    - Hoje a ciência e a manifestação ficam gravadas no PAM como "pendente de envio", e a tela avisa.
    - Consequência: a nota que chega só com o resumo **não traz os itens**, porque a SEFAZ só libera o XML completo depois da ciência.
    - **Pergunta:** para a banca, mostro o fluxo com "Importar XML" e explico a limitação, ou tento fazer a assinatura no tempo que sobrar?

67. ℹ️ **Endereços da SEFAZ** vieram da documentação e não foram testados.

68. ❓ **Produção bloqueada.** A tela só deixa usar homologação (o ambiente de teste da SEFAZ). Fica assim até você falar com o contador?

69. ℹ️ **Busca automática** a cada 61 minutos, só com o certificado instalado. Funciona com o back-end rodando normalmente (um processo só).

70. ℹ️ **CNPJ do certificado:** lido do nome do titular, como é o padrão do certificado de empresa. Se não der para ler, a busca usa o CNPJ de **Configurações > Loja**.

71. ❓ **Nota cancelada pelo fornecedor.** O aviso de cancelamento que vem da SEFAZ é ignorado; a nota continua aparecendo normal. Precisa tratar?

72. ℹ️ **Justificativa de "Operação não realizada":** de 15 a 255 letras (não conferido no manual).

73. ❓ **Manifestação de nota importada à mão.** Uma nota que você importou pelo XML (sem ter dado ciência) também pode receber a manifestação final pela página da nota. Ok?

## Telas ligadas ao banco depois do encontro 11

74. ✅ **Endereço e logomarca da loja.**
    - O endereço é salvo em **Configurações > Loja**.
    - A logomarca saiu, porque só servia para imprimir etiqueta.
    - Mudanças nos dados da loja e na sua conta ficam no histórico.

75. ❓ **Como salvar em Configurações > Vendas restritas.**
    - Ligar ou desligar uma regra só vale depois de clicar em **"Salvar regras"**.
    - Adicionar ou remover um valor (NCM, categoria, palavra, fornecedor, lista) salva na hora.
    - Depois de qualquer mudança aparece "Reaplicar aos produtos cadastrados?" com a prévia.

    Ok assim?

76. ✅ **Notificações e primeiro acesso.** **Configurações > Notificações** liga e desliga cada tipo de aviso do sino. O passo a passo do primeiro acesso no Início (Dados da loja, Defina sua margem, Crie suas categorias, Importe sua primeira nota) marca sozinho cada passo feito.

## Contas: Entrar, Criar conta e Esqueci minha senha

> O Entrar tem sempre **Criar conta** e **Esqueci minha senha**, como em qualquer sistema. Nada aparece "só uma vez" ou depende de haver usuário no banco.

77. ❓ **E-mail de verdade.**
    - Enquanto o servidor de e-mail não estiver configurado, o e-mail do "Esqueci minha senha" é salvo como arquivo na pasta `back-end/emails/` (dá para abrir e clicar no link).
    - Para mandar de verdade, preencha as opções `SMTP_*` no arquivo de configuração do back-end. No Gmail: `smtp.gmail.com`, porta 587, e uma **senha de app** (não a senha normal da conta).
    - **Pergunta:** qual e-mail a loja vai usar para enviar? Ainda não testei com um servidor de e-mail real.

78. ❓ **Quem pode criar conta.** Toda conta vê e mexe em tudo, porque é uma loja só. Não existe "funcionário que só faz venda". Se o PAM ficar aberto na rede da loja, qualquer pessoa da rede consegue criar conta. Ok para o TCC, ou o "Criar conta" precisa de algum controle (ex.: só quem já está logado cria contas)?

79. ℹ️ **Seu banco começou sem nenhuma conta** (por isso você não conseguia entrar). Use "Criar conta" na tela de Entrar.

80. ℹ️ **Proteções da conta:**
    - Depois de 10 senhas erradas, o login fica bloqueado por 15 minutos naquele computador.
    - Dá para pedir no máximo 5 links de senha nova a cada 15 minutos.
    - Pedir um link novo cancela o anterior.
    - Trocar a senha desconecta os outros computadores.

81. ✅ **Etiquetas são só lembrete** (mesma resposta da dúvida 36).

82. ❓ **Restos da demonstração do TCC 1.** O link "Mapa de telas (demonstração)" na barra lateral e as páginas de exemplo com dados fixos (tela de erro do login, lista de notas vazia, venda vazia...) ainda existem. Tiro antes da banca?

83. ❓ **Confirmar o e-mail ao criar a conta** (mandar um link para confirmar antes de liberar a conta) não existe. Precisa?

## Pedidos novos já feitos

84. ✅ **Categorias sempre em MAIÚSCULAS.** Tudo o que você digita em **Configurações > Categorias** (criar ou renomear) vira maiúscula. As categorias que já existiam foram convertidas. Como antes, não dá para ter "Pet" e "PET" ao mesmo tempo: as duas viram "PET" e o sistema avisa que já existe.

85. ✅ **Venda no histórico com número e cliente.** Antes o histórico dizia "Venda registrada — 1 item(ns), total 26,00" e depois "Venda nº 3 estornada", sem dizer qual era a venda nº 3. Agora:
    - **Na Venda rápida**, o campo "Cliente ou observação" fica ao confirmar a venda (ex.: "seu Luiz"). A lista "Vendas de hoje" mostra o número da venda, o cliente e a forma.
    - **No Histórico**, a venda aparece como "Venda nº 3 — Seu Luiz — 1 item — R$ 26,00 (Dinheiro)" e o estorno como "Estorno da venda nº 3 — Seu Luiz — ...". As vendas que você já tinha feito foram reescritas nesse formato.
    - **"Ver detalhe"** de uma venda no Histórico abre a venda inteira: cliente, produtos, quantidades, pagamento e se foi estornada.
    - **A busca do Histórico** acha pelo nome do cliente e pelo nome do produto vendido. Exemplo: buscar "Luiz" mostra as vendas do seu Luiz, a mais recente em cima, e o detalhe diz qual ração ele levou.

86. ✅ **Visual.** Os seletores ("Estado: todos", "Situação", "Fornecedor", "Tipo" etc.) perderam a caixa do Windows e ficaram com a mesma cara dos outros campos. O menu ⋯ dos itens da nota não é mais cortado no fim da tabela (nas últimas linhas ele abre para cima). A busca de produto do Ajuste e da Saída manual e as buscas dos filtros ficaram mais largas. Em **Configurações > Categorias**, "Nova categoria" e "Renomear" já põem o cursor no campo do nome.
