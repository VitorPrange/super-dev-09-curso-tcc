# PAM Agro

Sistema de gestão para uma loja agropecuária: entrada de notas fiscais (XML ou SEFAZ), preço pela margem,
estoque, venda rápida com leitor de código de barras, contas a pagar e fluxo de caixa. TCC.

| Pasta | O quê |
|---|---|
| `front-end/` | Angular 22 (telas) |
| `back-end/` | FastAPI + SQLAlchemy + Alembic + MySQL 8 |
| `docs/` | Mapa do sistema, plano de encontros do back-end e **dúvidas para responder** (`PAM-Agro-duvidas-tcc2.md`) |

## Subir tudo (Windows, PowerShell)

**Atalho (depois de ligar o PC):** na pasta do projeto, rode `.\iniciar-pam.ps1`. Ele sobe o MySQL, aplica as migrações,
abre o back-end e o front-end em janelas próprias e abre o navegador. Rodar de novo não duplica nada. Os passos abaixo
são o mesmo, à mão.

1. **Banco.** O MySQL desta máquina não é serviço do Windows; depois de ligar o PC:
   ```powershell
   cd back-end; .\scripts\mysql-iniciar.ps1
   ```
   Em outra máquina: siga "Preparar a máquina" em `back-end/README.md` (criar os bancos e o `.env`).

2. **Back-end** (primeira vez: `python -m venv .venv` e `pip install -r requirements.txt`):
   ```powershell
   cd back-end; .venv\Scripts\Activate.ps1
   alembic upgrade head
   fastapi dev app/main.py              # http://localhost:8000/docs
   ```

3. **Front-end** (primeira vez: `npm install`):
   ```powershell
   cd front-end; npm start              # http://localhost:4200
   ```

4. **Conta:** abra http://localhost:4200 e use **Criar conta** (nome, e-mail, usuário e senha). "Esqueci minha senha"
   manda um link para o e-mail; sem SMTP no `.env`, o e-mail vira um arquivo `.eml` em `back-end/emails/`.
   Dados de demonstração (opcional, depois de ter uma conta): `python -m scripts.seed_demo` na pasta back-end.

Testes do back-end: `cd back-end; pytest` (usa o banco `pam_agro_test`).
Build do front-end: `cd front-end; npx ng build`.

## Fluxo para a apresentação

1. Notas fiscais > Importar XML: os arquivos de `back-end/exemplos/xml` (gerados por `python -m scripts.xml_exemplo`).
2. Analisar a nota (etapa 2: preço sugerido pela margem), decidir (etapa 3: cadastrar, vincular, parcelas) e aplicar.
3. Etiquetas (etapa 4) e concluir.
4. Venda rápida: ler o código de barras, confirmar com a forma de pagamento.
5. Financeiro: a parcela da nota virou conta a pagar; registrar o pagamento e ver o fluxo de caixa.
6. Histórico e Início mostram tudo o que aconteceu.

A SEFAZ funciona só em homologação e a assinatura dos eventos (ciência e manifestação) ainda não está pronta:
veja as dúvidas 63 a 73.
