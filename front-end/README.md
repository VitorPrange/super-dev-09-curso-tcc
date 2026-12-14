# Pet Agro — front-end

Telas do Pet Agro em Angular 22. No TCC 1 eram só telas estáticas (dados fixos no HTML); no TCC 2 elas
consomem a API do back-end (`../back-end`), com um serviço por área. O back-end precisa estar rodando em
http://localhost:8000 (veja o README da raiz).

## Como rodar

```bash
npm install      # instala também as fontes (@fontsource)
npm start        # ng serve → http://localhost:4200
```

Abra **http://localhost:4200/telas** para ver o **Mapa de telas**: um link para cada tela e variação
(também há um atalho no rodapé da barra lateral). O login fica em `/login`.

Outros comandos: `npm run build` (gera `dist/`) e `npm test` (Vitest).

## Estrutura

```
src/
  styles.scss            tokens da direção "Saca & Nota" (cores, fontes Barlow e Saira Stencil, raios) e classes globais
  app/
    app.routes.ts        todas as rotas (com guarda de login)
    app.config.ts        provideRouter(..., withComponentInputBinding()), HttpClient com o token
    core/                api e auth (token JWT), e um serviço por área: notas, produtos, vendas,
                         financeiro, sefaz, acompanhamento (início, histórico, sino)
    layout/              shell (moldura), sidebar, topbar (caminho, selo X5), sino (X4)
    shared/              icon, steps (4 etapas da nota), total (quadro KPI), escolha (lista), data, busca-produto
    pages/
      sistema/           X1 login, cadastro, esqueci/redefinir senha, X3 404, mapa de telas (TCC 1)
      inicio/            Início, X2 primeiro acesso
      notas/             lista, N1, N5, N6/N4, etapa 2 (+N8, N11), etapa 3 (+N2, N7), N3, N10
      produtos/          P7 venda rápida, P1 lista, P2 detalhe, P3 formulário
      estoque/           P4 movimentações, P5 ajuste, P6 saída manual
      financeiro/        F1 contas (+F2), F3 fluxo de caixa, F4 lançamentos
      historico/         H1
      fornecedores/      S1, S2
      config/            C1, C2, C3, C4, C5, C6, C8
```

O padrão visual (títulos, voltar, KPIs, listas, controles) está em `docs/Pet-Agro-padronizacao-telas.md`.

## Pendências conhecidas

- D14 e D15 foram fechadas (ver `docs/Pet-Agro-mapa-de-telas.md`, seção 9). D16 (manifestação) segue em aberto.
- Prazo da manifestação final: 90 dias após a autorização usado como alerta (não verificado; as fontes divergem).
- Acessibilidade: falta uma auditoria AXE completa (muitos controles são `span` estáticos e os campos usam texto de rótulo sem `for`/`id`).
