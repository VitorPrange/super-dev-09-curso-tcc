# Pet Agro

Sistema de gestão para uma loja agropecuária: entrada de notas fiscais (XML ou SEFAZ), preço pela margem,
estoque, venda rápida com leitor de código de barras, contas a pagar e fluxo de caixa. TCC.

| Pasta | O quê |
|---|---|
| `front-end/` | Angular 22 (telas) |
| `back-end/` | FastAPI + SQLAlchemy + Alembic + MySQL 8 |
| `instalador/` | Gera o instalador para o computador da loja |
| `docs/` | Mapa do sistema, plano de encontros do back-end e **dúvidas para responder** (`Pet-Agro-duvidas-tcc2.md`) |

## Instalar na loja

Baixe o `Instalar-PAM-Agro-X.Y.Z.exe` da página de **Releases** do GitHub e abra. Não precisa de Python, Node, MySQL nem
internet na hora de instalar; só de Windows 10 ou 11 de 64 bits e da permissão de administrador.

- **Endereço:** http://127.0.0.1:8420, só no próprio computador. O ícone "Pet Agro" abre a tela.
- **Dados:** `C:\ProgramData\PAM Agro` (banco, `.env`, certificado, backups e logs). Atualizar e desinstalar não apagam.
- **Suporte:** "Pet Agro - Suporte", no menu Iniciar: trocar senha, backup, restaurar, consertar.
- **Backup:** um por dia, em `C:\ProgramData\PAM Agro\backups`. Copie a pasta para fora do computador de vez em quando.

### Publicar uma versão

Com tudo na `main`, crie uma tag maior que a última e envie:

```powershell
git tag v1.0.1
git push origin v1.0.1
```

O GitHub Actions testa, gera o instalador e publica. O Pet Agro da loja avisa em até 6 horas (ou em **Configurações >
Sistema > Procurar atualização**) e atualiza com um clique. Se um teste falhar, nada é publicado.

Para gerar aqui, com o Inno Setup 6 instalado: `.\instalador\empacotar.ps1 -Versao 1.0.1`. Os casos de falha previstos
estão em `docs/superpowers/specs/2026-12-12-instalador-windows-design.md`.

## Preparar uma máquina para desenvolver (Windows)

Precisa ter instalado antes: **Git**, **Python 3.12+** (marque "Add to PATH"), **Node 22+** e **MySQL 8** rodando
(guarde a senha do root). Depois, num PowerShell:

```powershell
git clone https://github.com/VitorPrange/super-dev-09-curso-tcc.git pam-agro
cd pam-agro
.\instalar-pam.ps1
```

O `instalar-pam.ps1` faz tudo de uma vez: cria o ambiente Python e instala as bibliotecas (nas versões travadas em
`back-end/constraints.txt`), pede a senha do root do MySQL, cria os bancos `pam_agro` e `pam_agro_test` e o usuário
`pam_agro` com uma senha aleatória, gera o `back-end/.env`, cria as tabelas e roda o `npm install` do front-end.
Pode rodar de novo sem estragar nada. Se o Windows recusar o script ("execução de scripts foi desabilitada"), rode
antes, no mesmo PowerShell: `Set-ExecutionPolicy -Scope Process Bypass`.

## Subir tudo (todo dia)

Na pasta do projeto: `.\iniciar-pam.ps1`. Ele sobe o MySQL (se não estiver rodando), aplica as migrações, abre o
back-end e o front-end em janelas próprias e abre o navegador em http://localhost:4200. Rodar de novo não duplica
nada. Na primeira vez, clique em **Criar conta**.

À mão, é o mesmo que:

1. **Banco:** `cd back-end; .\scripts\mysql-iniciar.ps1` (nesta máquina o MySQL não é serviço do Windows; em outra,
   ele tenta iniciar o serviço "MySQL...").
2. **Back-end:**
   ```powershell
   cd back-end; .venv\Scripts\Activate.ps1
   alembic upgrade head
   fastapi dev app/main.py              # http://localhost:8000/docs
   ```
3. **Front-end:** `cd front-end; npm start` (http://localhost:4200)
4. **Conta:** "Esqueci minha senha" manda um link para o e-mail; sem SMTP no `.env`, o e-mail vira um arquivo `.eml`
   em `back-end/emails/`. Dados de demonstração (opcional, depois de ter uma conta): `python -m scripts.seed_demo` na
   pasta back-end.

Testes do back-end: `cd back-end; pytest` (usa o banco `pam_agro_test`).
Build do front-end: `cd front-end; npx ng build`.

## Dia da apresentação

- **`Iniciar Pet Agro.bat`** (duplo clique): o mesmo que `.\iniciar-pam.ps1`, sem precisar liberar scripts no PowerShell.
- **`Resetar demo.bat`** (duplo clique) ou `.\resetar-demo.ps1`: apaga notas, produtos, vendas, financeiro e
  histórico e monta de novo o cenário do `seed_demo`. As contas ficam (mesmo login e senha). Use depois de ensaiar,
  para a banca ver tudo do começo.

- **Popular com os produtos reais:** **Configurações > Testes > Popular** cadastra os produtos da planilha de mercadorias
  (`back-end/demonstracao/mercadorias.xlsx`). Pelo terminal, na pasta back-end: `python -m scripts.popular_mercadorias`.
  Só acrescenta e não duplica. A planilha tem custos e estoque da loja, por isso fica **fora do git**: em outro computador
  (ou no Pet Agro instalado), o botão pede o arquivo na primeira vez e guarda.
- **Limpar:** na mesma tela, apaga tudo menos as contas e volta as configurações ao padrão. Antes, faz um backup
  (`back-end/backups`, ou a pasta de backups do Pet Agro instalado).

## Fluxo para a apresentação

1. Notas fiscais > Importar XML: os arquivos de `back-end/exemplos/xml` (gerados por `python -m scripts.xml_exemplo`).
2. Analisar a nota (etapa 2: preço sugerido pela margem), decidir (etapa 3: cadastrar, vincular, parcelas) e aplicar.
3. Etiquetas (etapa 4) e concluir.
4. Venda rápida: ler o código de barras, confirmar com a forma de pagamento.
5. Financeiro: a parcela da nota virou conta a pagar; registrar o pagamento e ver o fluxo de caixa.
6. Histórico e Início mostram tudo o que aconteceu.

A SEFAZ funciona só em homologação. A ciência e a manifestação vão assinadas com o certificado da loja; nada disso
foi testado com o certificado de verdade ainda (veja as dúvidas 63 a 73).
