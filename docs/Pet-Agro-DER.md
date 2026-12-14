# Pet Agro — Diagrama do banco (DER)

Feito a partir dos modelos do SQLAlchemy em `back-end/app/models/` (24 migrações Alembic em `back-end/alembic/versions`). O GitHub e o VS Code (com extensão de Mermaid) desenham os diagramas abaixo.

São 22 tabelas, todas criadas. Os diagramas mostram as colunas principais; a lista completa, com tamanhos e padrões, está nos modelos.

Convenções: dinheiro de venda em centavos (`int`); custo, fator e quantidades em `DECIMAL`; datas em `DATETIME`. Nada é apagado: correções viram estorno ou novo lançamento (a única exceção é o vínculo fornecedor → produto, ver dúvida 61).

## 1. Cadastro: loja, produtos e fornecedores

```mermaid
erDiagram
    CATEGORIA ||--o{ PRODUTO : "agrupa"
    PRODUTO ||--o| PRECO_TRAVADO : "pode ter"
    PRODUTO ||--o| MARGEM_INDIVIDUAL : "pode ter"
    FORNECEDOR ||--o{ VINCULO : "tem"
    PRODUTO ||--o{ VINCULO : "é vinculado em"
    PRODUTO ||--o{ PRECO_HISTORICO : "teve"

    CONFIGURACAO {
        int id PK "sempre 1"
        string nome_loja
        string cnpj_loja
        string contato_loja
        string cep_loja
        string rua_loja
        string numero_loja
        string complemento_loja
        string bairro_loja
        string cidade_loja
        string uf_loja "SC; vai na busca de notas"
        decimal margem_global "30.00 = 30%"
        bool arredondar_precos
        bool margem_definida "primeiro acesso, passo 1"
        string avisos_desligados "tipos do sino desligados"
        string modo_entrada_estoque "AUTOMATICA, POR_ITEM, MANUAL"
        bool permitir_saldo_negativo
        bool pedir_forma_pagamento
        decimal estoque_minimo_padrao
        bool quantidade_inteira
        string documento_venda "NFCE, NFE"
        string modo_ciencia "MANUAL, AUTOMATICA"
        int dias_lembrete_manifestacao
        bool mostrar_restritos
        bool regra_ncm_ativa
        bool regra_categoria_ativa
        bool regra_lista_ativa
        bool regra_palavra_ativa
        bool regra_fornecedor_ativa
    }
    CATEGORIA {
        int id PK
        string nome UK "sempre MAIÚSCULAS"
        bool ativa
    }
    PRODUTO {
        int id PK
        string nome
        int categoria_id FK
        string unidade_venda
        int preco_venda "centavos"
        decimal ultimo_custo
        decimal estoque_atual
        decimal estoque_minimo
        string codigo_barras UK "pode ser nulo"
        int codigo_balanca UK "nº na balança, 1 a 9999; pode ser nulo"
        string ncm
        bool restrita
        string restrita_origem "AUTOMATICA, MANUAL"
        string restrita_motivo
        text observacoes
        bool ativo
    }
    PRECO_TRAVADO {
        int id PK
        int produto_id FK,UK
        int preco "centavos"
        datetime travado_em
    }
    MARGEM_INDIVIDUAL {
        int id PK
        int produto_id FK,UK
        decimal percentual
        datetime definida_em
    }
    PRECO_HISTORICO {
        int id PK
        int produto_id FK
        int preco_anterior "centavos"
        int preco_novo "centavos"
        decimal custo
        string margem_usada
        decimal margem_percentual
        string origem
        int nota_id FK
        int usuario_id FK
        datetime em
    }
    FORNECEDOR {
        int id PK
        string nome
        string apelido
        string cnpj UK "ou CPF do produtor rural"
    }
    VINCULO {
        int id PK
        int fornecedor_id FK
        string codigo_fornecedor "cProd; UK junto com fornecedor_id"
        int produto_id FK
        decimal fator_conversao "padrão 1"
        decimal ultimo_custo
    }
    REGRA_RESTRITA {
        int id PK
        string tipo "NCM, CATEGORIA, LISTA, PALAVRA, FORNECEDOR"
        string valor
    }
```

As regras de venda restrita guardam o valor como texto (o NCM, o nome da categoria, o código de barras da lista, a palavra ou o CNPJ do fornecedor). O liga/desliga de cada tipo fica na `CONFIGURACAO`.

## 2. Notas fiscais e SEFAZ

```mermaid
erDiagram
    FORNECEDOR ||--o{ NOTA : "emite"
    NOTA ||--|{ ITEM_NOTA : "contém"
    NOTA ||--o{ PARCELA : "gera"
    NOTA ||--o| RASCUNHO_NOTA : "tem"
    NOTA ||--o{ EVENTO_NOTA : "recebe"
    NOTA |o--o{ NOTA : "duplicada de"
    ITEM_NOTA }o--o| PRODUTO : "casa com"

    NOTA {
        int id PK
        string chave UK "44 dígitos"
        string numero
        string serie
        int fornecedor_id FK
        string emitente_documento "CNPJ ou CPF"
        string emitente_nome
        string destinatario_documento
        datetime emitida_em
        datetime autorizada_em
        string protocolo
        datetime recebida_em
        string origem "SEFAZ, MANUAL"
        string estado
        string manifestacao
        int valor_total "centavos"
        text xml "MEDIUMTEXT"
        string aviso "ex.: outro CNPJ"
        string erro_codigo
        string erro_detalhe
        int duplicada_de_id FK
        datetime cancelada_em "cancelada pelo fornecedor"
        decimal margem_nota "só desta nota"
        datetime ciencia_em
        datetime decidida_em
        datetime etiquetas_concluidas_em
        string nsu
    }
    ITEM_NOTA {
        int id PK
        int nota_id FK
        int n_item
        string c_prod
        string c_ean
        string x_prod
        string ncm
        string cfop
        string u_com
        decimal q_com
        decimal v_un_com
        int v_prod "centavos"
        int produto_id FK "nulo se Novo"
    }
    PARCELA {
        int id PK
        int nota_id FK
        int fornecedor_id FK
        string numero "nDup"
        date vencimento "dVenc"
        int valor "vDup, centavos"
        string situacao
        date paga_em
        int valor_pago "centavos; pagamento em partes"
        string forma_pagamento
        bool do_xml "veio em cobr/dup"
    }
    RASCUNHO_NOTA {
        int nota_id PK,FK
        json escolhas
        datetime salvo_em
    }
    EVENTO_NOTA {
        int id PK
        int nota_id FK
        string tipo "210210, 210200, 210220, 210240"
        int sequencia "nSeqEvento"
        string justificativa "só 210240"
        bool automatico
        string situacao "PENDENTE_ENVIO, REGISTRADO, REJEITADO"
        string cstat
        string motivo
        string protocolo
        int usuario_id FK
    }
    ESTADO_SEFAZ {
        int id PK "sempre 1"
        int ambiente "2 = homologação"
        string ult_nsu
        string max_nsu
        datetime ultima_consulta_em
        string ultimo_cstat
        datetime bloqueado_ate "depois do 137/656"
        string erro_conexao
        string certificado_titular
        string certificado_cnpj
        date certificado_validade
    }
```

`ESTADO_SEFAZ` não tem ligação com outras tabelas: guarda o ponto em que a busca automática parou (NSU) e os dados do certificado enviado. O arquivo `.pfx` e a senha ficam fora do banco, em `back-end/secrets/`.

## 3. Venda, estoque, financeiro, histórico e contas

```mermaid
erDiagram
    PRODUTO ||--o{ MOVIMENTO_ESTOQUE : "tem"
    NOTA ||--o{ MOVIMENTO_ESTOQUE : "origina"
    VENDA ||--o{ MOVIMENTO_ESTOQUE : "origina"
    VENDA ||--|{ ITEM_VENDA : "contém"
    ITEM_VENDA }o--|| PRODUTO : "de"

    VENDA ||--o{ LANCAMENTO : "gera receita"
    PARCELA ||--o{ LANCAMENTO : "gera despesa ao pagar"
    LANCAMENTO |o--o| LANCAMENTO : "estorno de"

    USUARIO ||--o{ REGISTRO_HISTORICO : "faz"
    USUARIO ||--o{ TOKEN_SENHA : "pede"

    MOVIMENTO_ESTOQUE {
        int id PK
        int produto_id FK
        string tipo
        decimal quantidade "+ entra, - sai"
        decimal saldo_apos
        string motivo "ajuste: Contagem, Perda..."
        string observacao
        int nota_id FK
        int venda_id FK
        int usuario_id FK
        datetime em
    }
    VENDA {
        int id PK
        int total "centavos"
        string forma_pagamento "PIX, DINHEIRO, DEBITO, CREDITO, OUTRO ou nulo"
        int parcelas "só no crédito"
        string documento "NFCE, NFE ou nulo (vendas antigas)"
        string observacao "cliente, fiado..."
        int usuario_id FK
        datetime em
        datetime estornada_em
        string estorno_motivo
    }
    ITEM_VENDA {
        int id PK
        int venda_id FK
        int produto_id FK
        decimal quantidade
        int preco_unitario "centavos"
        int subtotal "centavos"
    }
    LANCAMENTO {
        int id PK
        string tipo "RECEITA, DESPESA"
        int valor "centavos, sempre positivo"
        date data
        string descricao
        string categoria
        string forma_pagamento
        string origem "VENDA, PAGAMENTO, ESTORNO, MANUAL"
        int venda_id FK
        int parcela_id FK
        int estorno_de_id FK,UK
        int usuario_id FK
    }
    REGISTRO_HISTORICO {
        int id PK
        string tipo
        string descricao
        string entidade "nota, produto, venda..."
        int entidade_id
        json antes
        json depois
        int usuario_id FK
        datetime em
    }
    USUARIO {
        int id PK
        string usuario UK
        string nome
        string email UK
        string senha_hash "Argon2"
        datetime senha_alterada_em
        datetime ultimo_acesso
        datetime acesso_anterior
        datetime avisos_lidos_em "sino"
    }
    TOKEN_SENHA {
        int id PK
        int usuario_id FK
        string token_hash UK "link de Esqueci minha senha"
        datetime expira_em
        datetime usado_em
    }
```

O fluxo de caixa não tem tabela própria: é calculado na hora a partir de `LANCAMENTO` e das parcelas em aberto (dúvida 58). O histórico aponta para a coisa que mudou por `entidade` + `entidade_id`, sem chave estrangeira, porque pode ser de vários tipos.
