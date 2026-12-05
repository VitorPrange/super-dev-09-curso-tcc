# PAM Agro — back-end (TCC 2)

FastAPI + SQLAlchemy + Alembic + MySQL. Plano por encontro em `../docs/PAM-Agro-sprints-backend.md`.

## Preparar a máquina (uma vez)

Nesta máquina isto já está feito:

- **MySQL 8.4**: programa em `C:\Program Files\MySQL\MySQL Server 8.4`. Configuração em
  `C:\ProgramData\MySQL\MySQL Server 8.4\my.ini`; dados na pasta `Data` ao lado; log em `mysql-erro.log`.
- Bancos `pam_agro` e `pam_agro_test` e o usuário `pam_agro`, criados com o `criar-bancos.sql`.
- `.env` preenchido (senha do banco e `JWT_SECRET`). Senha do root em `secrets/mysql-root.txt`. Os dois ficam fora do git.

O MySQL **não** é serviço do Windows (isso exige administrador), então ele não sobe sozinho com o PC:

```powershell
.\scripts\mysql-iniciar.ps1   # depois de ligar o PC
.\scripts\mysql-parar.ps1     # desligar (pede a senha do root)
```

Para subir junto com o Windows, rode **uma vez** num PowerShell como administrador:
`& "C:\Program Files\MySQL\MySQL Server 8.4\bin\mysqld.exe" --install MySQL84 --defaults-file="C:\ProgramData\MySQL\MySQL Server 8.4\my.ini"`
e depois `Start-Service MySQL84`. Não use o `mysql_configurator.exe`: ele criaria outra instalação em cima desta.

Em outra máquina: inicialize o MySQL, troque `TROQUE_A_SENHA` no `criar-bancos.sql`, rode
`mysql -u root -p < criar-bancos.sql` e copie `.env.example` para `.env`, preenchendo as chaves.

## Ambiente Python

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Migrações (Alembic)

A URL do banco vem do `.env`; o `alembic.ini` não guarda senha. Os modelos ficam em `app/models/`.

```powershell
alembic revision --autogenerate -m "descricao curta"   # gera a migração a partir dos modelos; revise antes de aplicar
alembic upgrade head                                   # aplica no pam_agro
alembic -x db=test upgrade head                        # aplica no pam_agro_test
```

## Usuário, certificado e demonstração

```powershell
python -m scripts.criar_usuario            # pelo terminal: cria uma conta ou troca a senha de uma
python -m scripts.verificar_certificado    # abre secrets\certificado.pfx com a senha do .env e mostra a validade
python -m scripts.seed_demo                # dados de demonstração para a banca (recusa se já houver notas)
python -m scripts.xml_exemplo              # grava os 10 XMLs de exemplo em exemplos\xml
python -m scripts.xml_exemplo --lote 1     # 9 notas com parcelas (vencimentos a partir de hoje) em exemplos\xml\lote-01; --lote 2, 3… geram notas novas
```

Contas pela tela, como em qualquer sistema: o Entrar tem sempre **Criar conta** e **Esqueci minha senha**. O "Esqueci"
manda um link por e-mail (vale 1 hora e uma vez). Configure `SMTP_*` no `.env` para mandar de verdade; sem `SMTP_HOST`,
cada e-mail vira um arquivo `.eml` em `back-end/emails/` (abre no Outlook, Thunderbird ou bloco de notas), bom para
desenvolver e para a banca. Trocar a senha encerra as outras sessões abertas.

O certificado também pode ser enviado pela tela (Configurações > Conexão com a SEFAZ). Ele fica em `secrets\`,
fora do git e do banco.

## Rodar

```powershell
fastapi dev app/main.py   # http://localhost:8000/api/health · docs em /docs
pytest                    # usa o pam_agro_test; cada teste é desfeito no fim
```

Com um certificado enviado, o back-end busca notas na SEFAZ (homologação) de hora em hora. Rode com um
worker só (padrão do `fastapi dev` e do `fastapi run`), senão cada worker teria o seu agendador.

## Rotas

Todas pedem login, menos `health`, `auth/login`, `auth/cadastro`, `auth/esqueci-senha` e `auth/redefinir-senha`. O login limita as tentativas erradas por IP (10 a cada 15 minutos); os pedidos de
link e os links inválidos, 5 a cada 15 minutos. A lista completa, com o formato de cada uma, está em http://localhost:8000/docs.

| Grupo | Prefixo | Telas |
|---|---|---|
| Contas | `/api/auth` (login, cadastro, esqueci-senha, redefinir-senha, eu, trocar-senha) | X1, C1 |
| Configurações | `/api/config` (loja, precos, estoque, notificacoes), `/api/categorias`, `/api/restritas`, `/api/sefaz` | C1–C8 |
| Produtos e preços | `/api/produtos`, `/api/precos-travados`, `/api/margens-individuais` | P1–P3 |
| Notas | `/api/notas` (importar, análise, decisão, aplicar, etiquetas, linha do tempo) | N1–N11 |
| SEFAZ | `/api/sefaz` (status, certificado, buscar, ciência, manifestação) | C5, X5, N1, N10 |
| Venda e estoque | `/api/vendas`, `/api/produtos/codigo/{codigo}`, `/api/estoque` | P4–P7 |
| Financeiro | `/api/financeiro` (contas, pagar, reabrir, lançamentos, fluxo) | F1–F4 |
| Fornecedores | `/api/fornecedores` | S1, S2 |
| Acompanhamento | `/api/historico`, `/api/inicio`, `/api/avisos` | H1, Início, X4 |

Dúvidas e placeholders deixados para conferir: `../docs/PAM-Agro-duvidas-tcc2.md`.
