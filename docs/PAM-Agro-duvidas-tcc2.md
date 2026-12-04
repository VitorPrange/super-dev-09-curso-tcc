# PAM Agro — Dúvidas e decisões provisórias do TCC 2

Aqui estão as coisas que decidi sozinho durante os encontros. Cada item diz **como ficou** e, quando precisa, **o que eu pergunto**. Os números seguem os mesmos de antes, para você poder responder "a 12 está ok".

Legenda:
- ✅ **Respondida**: você já respondeu e o sistema está de acordo.
- ❓ **Falta responder**: preciso da sua resposta.
- ℹ️ **Só aviso**: não precisa responder, é só para você saber como ficou.

**Falta você responder:** 55, 64, 66, 68, 71, 73, 75, 77, 78, 82 e 83.

Os caminhos de tela são escritos como no menu. Exemplo: **Configurações > Vendas restritas > Mostrar itens de venda restrita** é o interruptor "Mostrar itens de venda restrita" dentro da aba "Vendas restritas" das Configurações.

### Palavras que aparecem aqui

- **Arquivo da nota (XML):** é o arquivo que o fornecedor manda junto com a nota fiscal eletrônica. Dentro dele está tudo da nota: fornecedor, produtos, quantidades, preços e boletos. É esse arquivo que você usa em **Notas fiscais > Importar XML**.
- **SEFAZ:** o site do governo (Secretaria da Fazenda) onde ficam guardadas todas as notas fiscais eletrônicas. O PAM pode perguntar para ele "tem nota nova para a minha loja?".
- **Certificado digital:** um arquivo (termina em .pfx) com uma senha, que o contador costuma ter. Ele funciona como a "identidade" da loja na internet. Sem ele, o site do governo não conversa com o PAM.
- **Homologação e produção:** o site do governo tem duas versões. A de **homologação** é a de teste: as notas de lá são de mentira e nada vale de verdade. A de **produção** é a de verdade, com as notas reais da loja.
- **NCM:** um código de 8 números que vem em cada produto da nota e diz que tipo de mercadoria é (ex.: 3808.91.99 é um inseticida).

---

## Entrar no sistema e conta

1. ✅ **Ver as telas sem login.** Você respondeu que não precisa: é só criar uma conta e entrar.

2. ✅ **Ficar conectado no computador.** Você perguntou se dava para deixar uma credencial salva. Agora dá:
   - Com a caixa **"Manter conectado neste computador (30 dias)"** marcada no Entrar, o PAM lembra de você por 30 dias, mesmo fechando o navegador ou desligando o computador.
   - Sem a caixa marcada, você fica conectado por 8 horas, e fechar o navegador já desconecta.
   - Clicar em **Sair** ou trocar a senha desconecta antes do prazo.

3. ✅ **"Esqueci minha senha".** O botão **Esqueci minha senha** do Entrar pede o seu e-mail e manda um link para criar uma senha nova. O link vale 1 hora e só pode ser usado uma vez. Veja também as dúvidas 77 a 83.

4. ✅ **Entrar com usuário ou e-mail.** Os dois funcionam no Entrar. O e-mail é obrigatório ao criar a conta, porque é para ele que vai o link de "Esqueci minha senha".

5. ✅ **Telas de Preços e de Categorias.** As duas já salvam de verdade: **Configurações > Preços** guarda a margem e **Configurações > Categorias** cria, renomeia, desativa e exclui.

## Produtos

6. ✅ **Código de barras só com números** (de 8 a 14 números). Você confirmou.

7. ✅ **Código interno: saiu.** Você explicou que não precisa: a ração a granel já sai da balança com etiqueta e código de barras, e o produto embalado na loja sem código é achado pela busca. Como fica na **Venda rápida**:
   - Clique em **"Buscar produto pelo nome"** e digite parte do nome.
   - Cada clique no produto achado soma 1 na venda (a busca fica aberta e mostra "2 na venda", "3 na venda"...).
   - Para kg ou litro, digite a quantidade direto na linha do item (ex.: 2,5).

8. ✅ **Estoque com vírgula.** Você aprovou e pediu a opção de trocar para número inteiro. Feito:
   - **Configurações > Estoque e vendas > Quantidades só em números inteiros.**
   - **Ligado:** Venda rápida, Saída manual e Ajuste de estoque só aceitam 1, 2, 3... (recusam 1,5).
   - **Exceção:** produtos vendidos por kg, g, litro, ml ou metro continuam aceitando vírgula (ex.: 1,5 kg de milho a granel).
   - **Desligado (como vem):** aceita até 3 casas depois da vírgula em tudo.

9. ✅ **Selos de estoque.** "Estoque baixo" aparece quando o saldo é maior que zero e chegou no mínimo ou abaixo dele. "Sem estoque" aparece com saldo zero ou negativo.

10. ✅ **Produto de venda restrita escondido.** Com **Configurações > Vendas restritas > Mostrar itens de venda restrita** desligado, os restritos somem das listas e da busca, e se alguém abrir o endereço da página do produto aparece "Produto não encontrado".

11. ✅ **Preço travado.** O cadeado só impede que a nota sugira preço novo; mudar o preço à mão continua valendo.

12. ℹ️ **"Último custo" vazio.** Na página do produto, o "Último custo" é quanto você pagou nele na última nota. Um produto cadastrado à mão, que ainda não veio em nenhuma nota, fica com esse campo vazio. Exemplo: você cadastra "Coleira P" à mão hoje; o último custo só aparece quando chegar uma nota com coleira e você confirmar a nota.

## Importar nota (arquivo da nota)

13. ℹ️ **Algumas informações da nota foram lidas "de memória".** O governo tem um manual oficial que diz onde fica cada informação dentro do arquivo da nota. Eu ainda não conferi nesse manual o lugar de: número da nota, série, data em que foi feita, CNPJ (ou CPF) e nome do fornecedor, CNPJ da loja que comprou e data em que o governo aprovou a nota. Usei o que eu conheço e funcionou com os arquivos de teste.
    - **O que pode acontecer se eu errei algum:** aquela informação aparece em branco na nota (ex.: a nota fica sem número). Os produtos, quantidades e preços não são afetados.
    - **O que falta:** eu conferir no manual. Está na minha lista de pendências, você não precisa fazer nada.

14. ℹ️ **Fornecedor que é produtor rural (com CPF em vez de CNPJ).** A nota é importada normalmente e o fornecedor é cadastrado do mesmo jeito. O CPF dele fica guardado no mesmo campo do CNPJ. Exemplo: uma nota de milho do seu João, que vende como pessoa física, aparece com o fornecedor "João da Silva" e o CPF dele.

15. ✅ **Arquivo repetido ou com problema só avisa.** O arquivo repetido (ou que não é uma nota válida) aparece só no resultado de **Notas fiscais > Importar XML** ("NF-e 107 já foi importada em 03/12/2026. Nada foi gravado de novo.", com o link "Ver nota"). Não cria nota "Com erro" na lista.

16. ℹ️ **Boletos da nota só viram conta depois de confirmar.** Quando a nota tem boletos (ex.: 3 boletos de R$ 300,00), eles ficam guardados na nota, mas **ainda não aparecem** em Financeiro > Contas a pagar. Só aparecem lá quando você confirma a nota. Se você rejeitar a nota (ex.: a mercadoria veio errada e voltou), os boletos são cancelados e nunca viram conta. Assim o financeiro só mostra o que você realmente vai pagar.

17. ℹ️ **Nota de outra loja.** Toda nota diz para qual CNPJ ela foi feita. Se esse CNPJ for diferente do CNPJ da sua loja, o PAM importa a nota mesmo assim, mas mostra o aviso "Esta nota foi feita para outro CNPJ (...), não o da loja". Exemplo: o fornecedor mandou por engano a nota de outro cliente. Esse aviso só funciona se o CNPJ estiver preenchido em **Configurações > Loja**.

18. ✅ **Arquivos de exemplo.** Você disse que é irrelevante por enquanto.

19. ℹ️ **Limite da importação.** Dá para importar até 50 arquivos de uma vez, de até 5 MB cada. Um arquivo de nota normal tem bem menos que isso (uns 20 KB). Se você arrastar 60 arquivos, o PAM pede para mandar em duas vezes.

## Preço sugerido e vendas restritas

20. ✅ **Regra de NCM em Vendas restritas: só o código completo.** Como você pediu, agora só vale o NCM inteiro, com os 8 números. Exemplo: cadastrar `3808.93.24` marca como restrito só o produto com esse código. Se você digitar só o começo (ex.: `3808`), a tela avisa "Digite o NCM completo, com os 8 números" e não salva.

21. ℹ️ **Itens restritos numa nota com "Mostrar itens de venda restrita" desligado.** Eles não aparecem na lista de itens da nota (nem no aviso de "itens escondidos"), para não ficarem à vista. Mesmo assim, ao confirmar a nota, eles são cadastrados, recebem preço e entram no estoque normalmente. Exemplo: uma nota com 10 rações e 2 venenos mostra só as 10 rações, mas os 2 venenos entram no estoque. Ligando o interruptor, eles aparecem de novo.

22. ℹ️ **Produto novo recebe a margem geral.** Quando a nota traz um produto que você ainda não tem, o preço sugerido usa a margem geral de **Configurações > Preços** (ou a margem que você escolheu só para aquela nota). Ele não tem margem própria porque ainda não existia. Depois de cadastrado, você pode dar uma margem só para ele na página do produto. Exemplo: margem geral 30%, custo R$ 10,00 → sugere R$ 13,00.

23. ℹ️ **Preço que baixaria começa como "Manter".** Se o custo caiu e a nota sugere um preço *menor* que o de hoje, o PAM deixa marcado "Manter o preço", para você não perder dinheiro sem querer. Exemplo: a ração custa R$ 120,00 na prateleira e a nota sugere R$ 115,00; fica R$ 120,00, a não ser que você escolha "Atualizar" e confirme.

24. ℹ️ **Lista de códigos restritos (planilha).** Em **Configurações > Vendas restritas > Lista importada** dá para mandar uma planilha com os códigos de barras dos produtos restritos (por exemplo, uma lista que a cooperativa ou a vigilância passou).
    - A planilha precisa ter os códigos de barras na primeira coluna.
    - A primeira linha (o título da coluna) é ignorada.
    - Mandar uma lista nova **troca** a anterior inteira (não soma) e liga essa regra.

25. ℹ️ **Regras de venda restrita: como começam.** São 5 jeitos de o PAM saber que um produto é restrito: NCM, categoria, lista de códigos, palavra no nome e fornecedor. "Palavra no nome" e "Fornecedor" começam desligadas, porque pegam produtos demais por engano (ex.: a palavra "veneno" pegaria "Ração anti-veneno"). As outras três começam ligadas. Mudar uma regra não muda os produtos que já estão cadastrados: aparece a pergunta "Reaplicar aos produtos cadastrados?", mostrando antes quantos produtos vão mudar.

26. ℹ️ **Escolhas na revisão da nota salvam sozinhas.** Preço digitado à mão, "Terminar em" e "Não é restrito" ficam guardados no momento em que você clica, sem botão Salvar. Exemplo: você muda o preço de 3 itens, fecha o navegador e volta amanhã: os 3 preços continuam lá.

27. ✅ **Arredondamento automático + "Terminar em".**
    - **Configurações > Preços > Arredondar preços sugeridos** vem **ligado**: o preço sugerido já sai arredondado (R$ 109,85 → R$ 109,90). Liguei também na sua loja.
    - Para outro final, use **"Terminar em…"** no menu ⋯ do item da nota (ex.: ,99 → R$ 109,99).
    - O "Terminar em" **sempre sobe**: R$ 109,85 terminar em ,50 vira R$ 110,50.

## Revisar a nota e confirmar

28. ℹ️ **Nada se perde ao sair da revisão.** Como cada clique já fica salvo (ver 26), não existe aquela janela "Você tem alterações não salvas". O botão **"Revisar depois"** só deixa a nota como "Rascunho" na lista, para você continuar depois de onde parou.

29. ✅ **Quando o botão "Confirmar e aplicar" libera.** Também quando a nota só tem entrada de estoque ou só boletos.

30. ℹ️ **O PAM aprende o código de cada fornecedor.** Cada fornecedor usa o próprio código para o mesmo produto. Quando você liga um item da nota a um produto seu e confirma, o PAM guarda essa ligação. Na próxima nota desse fornecedor, o item já vem reconhecido. Exemplo: a Cooperativa chama a ração de "RAC BOV 25" com o código 4410; você liga a "Ração bovina 25 kg" uma vez, e nas próximas notas ela já vem ligada sozinha. Em todo item confirmado (menos os marcados "Não cadastrar"), o "Último custo" do produto é atualizado.

31. ℹ️ **Item ligado a um produto que já existe: o preço não muda sozinho.** O estoque soma, mas o preço de venda só muda se você marcar "Atualizar também o preço". Se o preço novo for menor, o PAM pede confirmação antes. Exemplo: chegam 10 sacos de ração que você já vende a R$ 120,00; o estoque soma 10 e o preço fica R$ 120,00.

32. ℹ️ **Cadastro rápido de produto novo pela nota.** Quando você escolhe "Cadastrar" num item novo:
    - **Preço:** o sugerido, ou o que você digitou.
    - **Unidade:** a mesma da nota, quando 1 unidade da nota = 1 unidade na loja. Se não for (ex.: a nota vem em "caixa com 12" e você vende por unidade), fica "UN".
    - **Código de barras:** o que veio na nota, só nesse mesmo caso (1 para 1), porque o código da caixa não é o código da unidade.

33. ℹ️ **Boletos na revisão da nota.** Os boletos que vieram no arquivo da nota não podem ser apagados (são do fornecedor). Os que você adicionou à mão (ex.: a nota veio sem boleto e você combinou de pagar em 30 dias) podem ser apagados até confirmar a nota. Ao confirmar, todos viram contas "Em aberto"; ao rejeitar, "Canceladas" (ver 16).

34. ✅ **Aviso de nome parecido.** Quando um item novo da nota tem nome parecido com um produto que já existe (ex.: "SAL MINERAL BOVINO 25KG" na nota e "Sal mineral 25 kg" no catálogo), o PAM mostra "Nome parecido com ..." e o botão **Vincular a "..."**, para não cadastrar repetido.

35. ℹ️ **Erro ao confirmar a nota: ou entra tudo, ou nada.** Se acontecer algum problema no meio (ex.: a internet cai bem na hora), o PAM não grava pela metade: nenhum item entra no estoque e nenhum preço muda. A tela mostra "Nada foi aplicado" e o botão "Tentar de novo". Assim nunca fica uma nota com metade do estoque lançado.

## Etiquetas, histórico, Início e sino

36. ✅ **Atualizar etiquetas é só um lembrete.** Depois de confirmar a nota, a etapa **Atualizar etiquetas** lista os produtos que mudaram de preço e os novos, para você trocar a etiqueta na prateleira. O PAM não imprime nada.

37. ✅ **"Desfazer preços desta nota".** Fica na página da nota já confirmada. Mostra antes a lista (produto, preço que a nota colocou e preço que volta), volta só os produtos que já existiam, não mexe em produto que você mudou de novo depois, e fica no histórico.

38. ℹ️ **Histórico: como ler.**
    - **"Ver detalhe"** numa linha de nota abre a página da nota. Numa venda, abre a venda inteira. Nas outras, abre um painel com "como era" e "como ficou" (ex.: preço de R$ 120,00 para R$ 125,00).
    - O filtro "Notas (todas)" junta tudo de nota: importada, confirmada, concluída e rejeitada.
    - Uma nota gera dois registros: **"Nota aplicada"** quando você confirma (estoque e preços mudam) e **"Nota concluída"** quando você termina a etapa das etiquetas.

39. ℹ️ **Sino de avisos (no alto da tela).**
    - Ele mostra: notas novas, nota esperando ciência, prazo de manifestação perto, estoque baixo, conta vencendo, conta atrasada, etiquetas para trocar e erro na busca automática de notas.
    - **"Marcar todos como lidos"** zera o número; o que acontecer depois volta a contar.
    - "Estoque baixo" e "Contas" voltam a aparecer todo dia enquanto não forem resolvidos. Exemplo: a ração está com estoque baixo hoje; amanhã o aviso volta, até você repor.
    - "Notas novas" são as que chegaram desde a última vez que você entrou.
    - Dá para desligar cada tipo em **Configurações > Notificações**.

40. ℹ️ **Cartão "Itens com preço sugerido" do Início.** Mostra quantos produtos estão esperando você decidir o preço, somando todas as notas que ainda não foram confirmadas: produtos novos, os que subiriam e os que baixariam. Exemplo: 2 notas pendentes, uma com 3 produtos novos e outra com 4 aumentos → o cartão mostra 7. Clicar nele abre a lista dessas notas.

41. ✅ **Cartão de contas no Início.** Fica.

42. ℹ️ **Datas em português.** Todas as datas aparecem do jeito brasileiro: "03/12/2026" nas tabelas e "3 de dezembro de 2026" nos títulos.

## Venda rápida e estoque

43. ✅ **Leitor e produto restrito.** Confirmado.

44. ✅ **Sem desconto na venda.** Confirmado.

45. ℹ️ **Venda sem forma de pagamento.** Em **Configurações > Estoque e vendas** existe "Pedir forma de pagamento". Ligado, a venda só fecha depois de escolher Dinheiro, Pix, Cartão etc. Desligado, o botão de pagamento some e a venda é registrada sem forma de pagamento (o valor entra no financeiro do mesmo jeito, só sem dizer se foi Pix ou dinheiro).

46. ℹ️ **Mesmo produto passado duas vezes no leitor** vira uma linha só, com a quantidade somada. Exemplo: passar o mesmo sal mineral 3 vezes mostra "Sal mineral — 3", e não três linhas de 1.

47. ✅ **Estorno da venda inteira.** Confirmado.

48. ✅ **Saída manual.** Confirmado.

49. ℹ️ **Ajuste de estoque só registra o que mudou.** Em **Produtos > Ajuste de estoque** você conta a prateleira e digita quanto tem. Só os produtos em que o número contado é diferente do sistema geram registro. Exemplo: você conta 20 produtos e 3 estão diferentes; o histórico mostra só esses 3. Os motivos para escolher são: Contagem, Perda, Avaria, Vencimento e Outro.

50. ✅ **O que não tinha sido feito.**
    - **Som ao ler um código:** fica de fora (o leitor já apita).
    - **Adicionar categoria inteira no Ajuste:** fica de fora.
    - **Exportar planilha: feito.** Em **Produtos > Movimentações** há o botão **"Exportar planilha"**: baixa um arquivo que abre no Excel com todas as entradas e saídas, respeitando os filtros da tela. Exemplo: filtrar de 01/11 a 30/11 e exportar para mandar ao contador. Colunas: data, produto, unidade, tipo, quantidade, saldo depois, origem (nota ou venda), motivo, observação e quem fez.
    - **Junto, arrumei o "Exportar lista" de Produtos**, que estava só de enfeite: agora baixa o catálogo inteiro em planilha (nome, categoria, código de barras, estoque, mínimo, preço, último custo, travado, margem, restrito, ativo), também respeitando os filtros (ex.: só "Estoque baixo", para levar na compra).

51. ✅ **Telas de produto.** Cadastro, edição e página do produto já salvam de verdade. O botão **"Cadastrar produto com este código"** da Venda rápida abre o cadastro com o código preenchido.

## Financeiro e fornecedores

52. ✅ **Pagar uma conta em partes: feito.** Em **Financeiro > Contas a pagar > Registrar pagamento**, o valor já vem preenchido com o que falta. Se você digitar um valor **menor**, o PAM pergunta:
    - **"Pagar só uma parte (o resto fica em aberto)"**: exemplo, boleto de R$ 950,00, você paga R$ 500,00 hoje. A conta continua na lista como **"Paga em parte · R$ 500,00"**, mostrando "falta R$ 450,00". Depois você registra os R$ 450,00 e ela vira "Paga".
    - **"Quitar a conta (ganhei desconto)"**: exemplo, pagou R$ 940,00 adiantado e o fornecedor deu desconto. A conta vira "Paga" com R$ 940,00.
    - Pagar com juros (valor maior, ex.: R$ 960,00) continua quitando a conta direto.
    - Cada parte aparece como uma saída separada no Fluxo de caixa ("Pagamento NF 107 (parte)"). Os totais do topo (vence hoje, atrasadas), o Início e a página do fornecedor contam só o que falta.

    ✅ **Parcelas no cartão de crédito: feito** (Venda rápida, "Parcelas no cartão", de à vista a 12x).

53. ✅ **Datas.**
    - **Data do pagamento de uma conta:** pode ser hoje ou um dia que já passou, nunca no futuro. Você achou bom, fica assim.
    - **Venda rápida e Saída manual:** ficam com a data e hora de agora, como você pediu.

    ✅ **Fiado: feito** (Venda rápida > Vendas de hoje > **"Venda só com valor"**).

54. ✅ **Reabrir uma conta paga.** Fica como está: o link **"Reabrir"** desfaz um pagamento registrado por engano; a conta volta para "Em aberto" e o PAM lança uma devolução do mesmo valor no Fluxo de caixa, sem apagar nada. Com o pagamento em partes (52), a conta paga em parte ganhou o link **"Desfazer"**, que faz o mesmo com todas as partes.

55. ❓ **Financeiro só das notas.** Já está feito: saíram o botão "Nova conta", o lançamento à mão e o filtro de origem das contas.
    - **Falta só isto:** o seu handout (item 11, Financeiro) ainda diz "mais lançamento manual", que não existe mais. **Quer que eu corrija o texto do handout, ou você corrige?**

56. ✅ **Categorias do financeiro.** Não se aplica mais (ver 55).

57. ℹ️ **Onde se desfaz cada coisa no financeiro.** Em **Financeiro > Lançamentos** não dá para estornar direto o que veio de venda ou de conta, para não ficar desencontrado:
    - **Venda errada:** estorne na **Venda rápida > Vendas de hoje** (o estoque volta junto).
    - **Pagamento errado:** use "Reabrir" ou "Desfazer" na conta (54).

58. ℹ️ **Como o Fluxo de caixa é calculado.** O PAM soma as vendas e os pagamentos na hora em que você abre a tela; não existe uma "tabela pronta" guardada para isso, porque a loja tem pouco movimento e a conta é rápida. As contas atrasadas entram no "previsto" como se fossem pagas hoje. Exemplo: uma conta de R$ 300,00 que venceu dia 1º aparece em "Saídas previstas" no dia de hoje. Se a banca perguntar por que não tem essa "tabela pronta" (os professores chamam de *view*), a resposta é essa; se pedirem, eu faço.

59. ✅ **Fluxo de caixa com estornos.** Fica como está.

60. ✅ **Filtro "De onde veio" no Fluxo de caixa: feito.** Em **Financeiro > Fluxo de caixa**, ao lado do período, há o seletor **"De onde veio"**: Tudo, Só vendas ou Só contas pagas. Muda os totais, o gráfico e a tabela. Exemplo: "Só vendas" em "Este mês" mostra quanto entrou de venda no mês (com os estornos de venda descontados). Com "Só vendas", as contas a pagar previstas somem, porque não são venda.

61. ℹ️ **Remover o vínculo de um produto com um fornecedor apaga de verdade.** O vínculo é aquela ligação "código do fornecedor → produto seu" (ver 30). Se ficou errado, na página do fornecedor dá para remover, e ele some de vez (o histórico registra quem removeu). É a única coisa que o PAM apaga, porque é só um atalho: na próxima nota você liga de novo. Notas, vendas, produtos e pagamentos nunca são apagados.

62. ✅ **Fornecedor em conta manual.** Não se aplica mais (ver 55).

## Busca automática de notas no site do governo

> **O que é isto:** em vez de você pedir o arquivo de cada nota ao fornecedor, o PAM pode perguntar direto ao site do governo "tem nota nova para a minha loja?" e trazer sozinho. Para isso precisa do **certificado digital** da loja. **Nada desta parte foi testado de verdade**, porque ainda não tenho o certificado. Quando você tiver o certificado de teste (arquivo .pfx), o primeiro teste é o botão **"Buscar notas agora"** em **Configurações > Conexão com a SEFAZ**.

63. ✅ **Estado da loja: feito.** Em **Configurações > Loja** há o campo **"Estado"** (SC, PR, RS...). O site do governo pede o estado de quem está perguntando; o PAM usa o que você escolher. Se ficar em branco, usa Santa Catarina.

64. ❓ **Onde fica guardada a senha do certificado.** O certificado digital tem uma senha, e o PAM precisa dela toda vez que fala com o site do governo. Há dois jeitos:
    - **Jeito A (como está hoje):** você manda o certificado em **Configurações > Conexão com a SEFAZ** e digita a senha ali mesmo. O PAM guarda a senha num arquivo separado no computador onde o sistema roda. Ela **não** fica no banco de dados e **não** vai junto quando o código é enviado para o GitHub. É o mais fácil: você resolve tudo pela tela.
    - **Jeito B:** a tela não pede senha. Quem instala o sistema escreve a senha no arquivo de configuração do sistema, à mão. É um pouco mais protegido (a senha nunca passa pela tela), mas toda troca de certificado depende de alguém mexer nesse arquivo.
    - Hoje, se a senha estiver nos dois lugares, vale a do arquivo de configuração.
    - **Pergunta:** fica o Jeito A (minha sugestão) ou prefere o B?

65. ℹ️ **O computador precisa "confiar" no site do governo.** Quando o PAM se conecta ao site do governo, ele confere se o site é verdadeiro (é o mesmo que o cadeado do navegador faz). Os sites do governo usam um "selo" próprio do Brasil, que alguns computadores não conhecem. Se for o caso, a busca dá um erro de segurança. Deixei pronto um jeito de informar esse selo no arquivo de configuração do sistema. Só vou saber se precisa quando testar com o certificado.

66. ❓ **A "ciência" e a manifestação não chegam ao governo (a parte mais difícil).** Explicando do começo:
    - Quando um fornecedor faz uma nota para a loja, o site do governo primeiro mostra só um **resumo** dela: fornecedor, valor total e data. **Sem a lista de produtos.**
    - Para liberar a nota completa (com os produtos), a loja precisa avisar o governo: **"estou ciente desta nota"**. Isso se chama **ciência**. Depois, a loja ainda diz o que aconteceu com a nota (recebi, não conheço, não aconteceu); isso se chama **manifestação**.
    - Esses avisos precisam ir **assinados** com o certificado digital, como uma assinatura de cartório, só que digital. **Essa assinatura eu não fiz.** É a parte mais complicada e não dá para testar sem o certificado.
    - **Como está hoje:** quando você clica em "Dar ciência", o PAM grava "ciência pendente de envio" e a tela avisa que ainda não foi para o governo. Por isso, a nota que chegou só como resumo **fica sem os produtos**.
    - **O caminho que funciona 100% hoje:** pedir o arquivo da nota ao fornecedor (ou ao contador) e usar **Notas fiscais > Importar XML**. Aí vem tudo: produtos, preços e boletos.
    - **Pergunta:** para a banca, eu mostro o "Importar XML" funcionando e explico que a busca automática ficou pela metade por falta do certificado? Ou tento fazer a assinatura no tempo que sobrar (sabendo que não vai dar para testar e pode não funcionar)?

67. ℹ️ **Endereços do site do governo.** O PAM precisa saber o endereço exato do serviço do governo que entrega as notas. Copiei os endereços do manual oficial, mas ainda não testei se respondem. Se algum estiver errado, a busca mostra "não foi possível falar com a SEFAZ" e eu corrijo.

68. ❓ **Só a versão de teste do governo está liberada.** Como explicado no topo, o site do governo tem a versão de **teste** (homologação, notas de mentira) e a **de verdade** (produção, as notas reais da loja). O PAM só deixa usar a de teste. Liberar a de verdade significa que a ciência e a manifestação (66) passariam a valer oficialmente para as notas reais da loja, e manifestar errado (ex.: dizer "não conheço" para uma nota que você comprou) pode dar dor de cabeça com o fornecedor e com o fisco.
    - **Pergunta:** fica bloqueado na versão de teste até você conversar com o contador? (Minha sugestão: sim.)

69. ℹ️ **De quanto em quanto tempo o PAM procura notas.** Com o certificado instalado e o sistema ligado, o PAM pergunta ao governo a cada 61 minutos se tem nota nova. Não pode ser mais rápido, porque o governo bloqueia por um tempo quem pergunta mais de uma vez por hora. O botão "Buscar notas agora" faz a pergunta na hora (respeitando esse limite). Sem certificado, nada disso roda.

70. ℹ️ **De onde vem o CNPJ usado na busca.** O certificado digital de empresa tem o nome e o CNPJ da loja dentro dele. O PAM lê o CNPJ de lá. Se não conseguir ler, usa o CNPJ de **Configurações > Loja**. Se os dois estiverem vazios, a busca avisa "CNPJ da loja não encontrado".

71. ❓ **Nota cancelada pelo fornecedor.** Às vezes o fornecedor faz a nota e depois cancela (ex.: errou o valor e vai fazer outra). O governo avisa a loja desse cancelamento junto com as notas novas. Hoje o PAM **ignora** esse aviso: a nota cancelada continua aparecendo normal na lista, e se você já tinha confirmado, o estoque e os boletos continuam lá.
    - **Opção 1:** deixar como está (você fica sabendo pelo fornecedor e rejeita a nota à mão).
    - **Opção 2 (minha sugestão):** marcar a nota com o selo **"Cancelada pelo fornecedor"** e mostrar um aviso no sino, sem mexer sozinho no estoque nem nas contas (você decide o que fazer).
    - **Pergunta:** qual das duas? (Lembrando que esse aviso só chega pela busca automática, que depende do certificado.)

72. ℹ️ **Justificativa de "Operação não realizada".** Uma das respostas da manifestação (66) é "Operação não realizada" (ex.: você pediu, mas a mercadoria nunca chegou). Para essa resposta, o governo exige que você escreva o motivo, com no mínimo 15 e no máximo 255 letras. Exemplo de motivo aceito: "Mercadoria não foi entregue". Ainda vou conferir esses números no manual.

73. ❓ **Manifestação de uma nota que você importou à mão.** A manifestação é dizer oficialmente ao governo o que aconteceu com a nota: **"Confirmo"** (recebi a mercadoria), **"Desconheço"** (nunca comprei isso) ou **"Operação não realizada"** (comprei, mas não veio ou voltou). Normalmente ela vem depois da ciência, para as notas trazidas pela busca automática. Hoje, numa nota que você trouxe pelo **Importar XML**, a página da nota também mostra os botões de manifestação.
    - **Pergunta:** pode deixar esses botões também nas notas importadas à mão? (Minha sugestão: sim, porque a obrigação de manifestar é a mesma, não importa como a nota entrou no PAM. Lembrando que hoje a manifestação fica "pendente de envio", ver 66.)

## Configurações e contas

74. ✅ **Endereço e logomarca da loja.** O endereço é salvo em **Configurações > Loja**; a logomarca saiu. Mudanças nos dados da loja e na sua conta ficam no histórico.

75. ❓ **Dois jeitos de salvar em Configurações > Vendas restritas.** Nessa tela existem duas coisas diferentes:
    - **Ligar ou desligar uma regra** (os interruptores "NCM", "Categoria", "Lista", "Palavra no nome", "Fornecedor"): só vale depois de clicar em **"Salvar regras"**. Exemplo: você liga "Palavra no nome" e sai da tela sem salvar; ela continua desligada.
    - **Adicionar ou tirar um item de uma regra** (um NCM, uma categoria, uma palavra, um fornecedor, uma lista): salva na hora, sem botão. Exemplo: você digita o NCM 3808.93.24 e clica em "Adicionar"; ele já está salvo.
    - Depois de qualquer mudança aparece "Reaplicar aos produtos cadastrados?" com quantos produtos vão mudar.
    - **Pergunta:** pode ficar assim, ou prefere que tudo (interruptores e itens) só valha depois de clicar em "Salvar regras"?

76. ✅ **Notificações e primeiro acesso.** **Configurações > Notificações** liga e desliga cada tipo de aviso do sino. O passo a passo do primeiro acesso no Início marca sozinho cada passo feito.

> O Entrar tem sempre **Criar conta** e **Esqueci minha senha**, como em qualquer sistema.

77. ❓ **De qual e-mail sai o "Esqueci minha senha".** Para o PAM mandar o e-mail com o link de senha nova, ele precisa de uma conta de e-mail para enviar (como um Gmail da loja).
    - **Hoje:** como ainda não tem essa conta configurada, o e-mail não é enviado; ele é salvo como um arquivo numa pasta do sistema. Dá para abrir esse arquivo e clicar no link, então dá para testar e mostrar na banca.
    - **Para enviar de verdade com Gmail:** a dona da conta entra nas configurações de segurança do Google e cria uma **"senha de app"** (é uma senha especial só para programas, diferente da senha normal). Eu coloco o e-mail e essa senha no arquivo de configuração do sistema. Nunca testei com um e-mail de verdade.
    - **Pergunta:** a loja tem um e-mail para isso (Gmail ou outro)? Ou fica salvando em arquivo até a banca?

78. ❓ **Qualquer pessoa pode criar conta.** No PAM, toda conta pode ver e mexer em tudo, porque é uma loja só e não existe "funcionário que só faz venda". E o botão **"Criar conta"** fica aberto para quem abrir o PAM.
    - Se o PAM rodar só no computador da loja, tudo bem: só quem está na loja chega nele.
    - Se ele ficar acessível na rede da loja (ex.: o Wi-Fi que os clientes usam) ou na internet, uma pessoa de fora poderia criar uma conta e ver preços, vendas e o financeiro.
    - **Opção 1:** deixar como está (serve para o TCC).
    - **Opção 2:** a primeira conta se cria livre; depois disso, só quem já está conectado cria contas novas (em Configurações), e o "Criar conta" some do Entrar.
    - **Pergunta:** qual das duas?

79. ℹ️ **O seu banco começou sem nenhuma conta**, por isso você não conseguia entrar no começo. Use "Criar conta" na tela de Entrar; a primeira conta criada já pode tudo.

80. ℹ️ **Proteções da conta (contra quem tenta adivinhar a senha):**
    - Depois de 10 senhas erradas seguidas, o Entrar fica bloqueado por 15 minutos naquele computador.
    - Dá para pedir no máximo 5 links de "Esqueci minha senha" a cada 15 minutos.
    - Pedir um link novo faz o anterior parar de funcionar.
    - Trocar a senha desconecta a conta dos outros computadores. Exemplo: você esqueceu o PAM aberto no computador do caixa; ao trocar a senha em casa, o caixa é desconectado.

81. ✅ **Etiquetas são só lembrete** (mesma resposta da 36).

82. ❓ **Sobras da apresentação do TCC 1.** No fim da barra da esquerda ainda existe o link **"Mapa de telas (demonstração)"**. Ele abre uma página com atalhos para as telas de exemplo do TCC 1, que têm dados inventados e não salvam nada (ex.: a tela de erro do Entrar, a lista de notas vazia, a venda vazia). Na banca, alguém pode clicar ali e achar que é o sistema de verdade.
    - **Pergunta:** tiro o link e essas páginas de exemplo antes da banca? (Minha sugestão: tirar.)

83. ❓ **Confirmar o e-mail ao criar a conta.** Alguns sistemas, ao criar a conta, mandam um e-mail "clique aqui para confirmar o seu e-mail" e só liberam a conta depois do clique. O PAM não faz isso: a conta já funciona na hora.
    - **O risco de não ter:** se a pessoa digitar o e-mail errado ao criar a conta (ex.: "gmial.com"), tudo funciona, mas o "Esqueci minha senha" nunca vai chegar para ela.
    - Depende da 77: sem uma conta de e-mail configurada, essa confirmação não teria como ser enviada.
    - **Pergunta:** precisa? (Minha sugestão: não para o TCC.)

## Pedidos novos já feitos

84. ✅ **Categorias sempre em MAIÚSCULAS.** Tudo o que você digita em **Configurações > Categorias** vira maiúscula; as que já existiam foram convertidas.

85. ✅ **Venda no histórico com número e cliente.** O histórico mostra "Venda nº 3 — Seu Luiz — 1 item — R$ 26,00 (Dinheiro)" e o estorno como "Estorno da venda nº 3 — Seu Luiz — ...". "Ver detalhe" abre a venda inteira, e a busca do Histórico acha pelo nome do cliente e do produto.

86. ✅ **Visual.** Os seletores ficaram com a mesma cara dos outros campos, o menu ⋯ dos itens da nota não é mais cortado, as buscas ficaram mais largas e "Nova categoria"/"Renomear" já põem o cursor no nome.
