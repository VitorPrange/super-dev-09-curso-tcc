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
