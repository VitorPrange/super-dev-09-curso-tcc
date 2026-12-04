# PAM Agro — Diagrama do banco (DER)

Feito a partir da seção 6 do [mapa de telas](PAM-Agro-mapa-de-telas.md). O GitHub e o VS Code (com extensão de Mermaid) desenham os diagramas abaixo.

- **Criadas** (migração `8f7c93641ae9`, encontro 1): configuracao, categoria, produto, fornecedor, vinculo, preco_travado, margem_individual.
- **Planejadas**: entram nas migrações dos encontros seguintes; os campos ainda podem mudar.

Convenções: dinheiro de venda em centavos (`int`); custo, fator e quantidades em `DECIMAL`; datas em `DATETIME`. Nada é apagado: correções viram estorno ou novo lançamento.

## 1. Tabelas criadas

```mermaid
erDiagram
    CATEGORIA ||--o{ PRODUTO : "agrupa"
    PRODUTO ||--o| PRECO_TRAVADO : "pode ter"
    PRODUTO ||--o| MARGEM_INDIVIDUAL : "pode ter"
    FORNECEDOR ||--o{ VINCULO : "tem"
    PRODUTO ||--o{ VINCULO : "é vinculado em"

    CONFIGURACAO {
        int id PK "sempre 1"
        string nome_loja
        string cnpj_loja
        decimal margem_global "30.00 = 30%"
        bool arredondar_precos
        string modo_entrada_estoque "AUTOMATICA, POR_ITEM, MANUAL"
        bool permitir_saldo_negativo
        bool pedir_forma_pagamento
        decimal estoque_minimo_padrao
        string modo_ciencia "MANUAL, AUTOMATICA"
        int dias_lembrete_manifestacao
        bool mostrar_restritos
    }
    CATEGORIA {
        int id PK
        string nome UK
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
        string ncm
        bool restrita
        string restrita_origem "AUTOMATICA, MANUAL"
        string restrita_motivo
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
    FORNECEDOR {
        int id PK
        string nome
        string apelido
        string cnpj UK
    }
    VINCULO {
        int id PK
        int fornecedor_id FK
        string codigo_fornecedor "cProd; UK junto com fornecedor_id"
        int produto_id FK
        decimal fator_conversao "padrão 1"
        decimal ultimo_custo
    }
```

## 2. Modelo completo (com as planejadas)

```mermaid
erDiagram
    CATEGORIA ||--o{ PRODUTO : agrupa
    PRODUTO ||--o| PRECO_TRAVADO : "pode ter"
    PRODUTO ||--o| MARGEM_INDIVIDUAL : "pode ter"
    FORNECEDOR ||--o{ VINCULO : tem
    PRODUTO ||--o{ VINCULO : "vinculado em"

    FORNECEDOR ||--o{ NOTA : emite
    NOTA ||--|{ ITEM_NOTA : contém
    NOTA ||--o{ PARCELA : "gera"
    NOTA ||--o| RASCUNHO_DECISAO : "tem"
    NOTA ||--o{ MANIFESTACAO : "recebe"
    ITEM_NOTA }o--o| PRODUTO : "casa com"

    PRODUTO ||--o{ MOVIMENTO_ESTOQUE : "tem"
    NOTA ||--o{ MOVIMENTO_ESTOQUE : "origina"
    VENDA ||--o{ MOVIMENTO_ESTOQUE : "origina"
    VENDA ||--|{ ITEM_VENDA : contém
    ITEM_VENDA }o--|| PRODUTO : "de"

    VENDA ||--o{ LANCAMENTO : "gera receita"
    PARCELA ||--o{ LANCAMENTO : "gera despesa ao pagar"
    REGRA_RESTRITA }o--o| CATEGORIA : "pode apontar"
    REGRA_RESTRITA }o--o| FORNECEDOR : "pode apontar"
    USUARIO ||--o{ REGISTRO_HISTORICO : "faz"
    NOTA ||--o{ REGISTRO_HISTORICO : "aparece em"

    USUARIO {
        int id PK
        string usuario UK
        string senha_hash "Argon2"
        datetime ultimo_acesso
    }
    NOTA {
        int id PK
        string chave UK "44 dígitos"
        string numero
        string serie
        int fornecedor_id FK
        datetime emitida_em
        datetime recebida_em
        string origem "SEFAZ, MANUAL"
        string estado
        int valor_total "centavos"
        string manifestacao
        text xml "MEDIUMTEXT"
        string erro_detalhe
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
        int nota_id FK "nulo se manual"
        string numero "nDup"
        date vencimento "dVenc"
        int valor "vDup, centavos"
        string situacao
        datetime paga_em
        string forma
    }
    RASCUNHO_DECISAO {
        int nota_id PK,FK
        json escolhas
        datetime salvo_em
    }
    MANIFESTACAO {
        int id PK
        int nota_id FK
        string tipo "210210, 210200, 210220, 210240"
        string justificativa
        datetime registrada_em
    }
    MOVIMENTO_ESTOQUE {
        int id PK
        int produto_id FK
        string tipo
        decimal quantidade "+/-"
        decimal saldo_apos
        int nota_id FK
        int venda_id FK
        datetime em
        string observacao
    }
    VENDA {
        int id PK
        datetime em
        int total "centavos"
        string forma_pagamento "PIX, DINHEIRO, DEBITO, CREDITO, OUTRO ou nulo"
        bool estornada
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
        string categoria_financeira
        int valor "centavos"
        date data
        string descricao
        string origem "VENDA, PARCELA, MANUAL, ESTORNO"
        int venda_id FK
        int parcela_id FK
    }
    REGRA_RESTRITA {
        int id PK
        string tipo "NCM, CATEGORIA, LISTA, PALAVRA, FORNECEDOR"
        string valor
        bool ativa
    }
    REGISTRO_HISTORICO {
        int id PK
        string tipo
        int nota_id FK
        json antes
        json depois
        int usuario_id FK
        datetime em
    }
```
