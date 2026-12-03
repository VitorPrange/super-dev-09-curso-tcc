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
python -m scripts.criar_usuario            # emergência: cria o usuário ou troca a senha (e gera código de recuperação)
python -m scripts.verificar_certificado    # abre secrets\certificado.pfx com a senha do .env e mostra a validade
python -m scripts.seed_demo                # dados de demonstração para a banca (recusa se já houver notas)
python -m scripts.xml_exemplo              # grava os 10 XMLs de exemplo em exemplos\xml
```

O caminho normal é pela tela: com o banco sem usuário, `http://localhost:4200` abre o **cadastro** (usuário, senha e
dados da loja) e mostra um **código de recuperação** uma única vez. "Esqueci minha senha", no login, troca a senha com
esse código. O script `criar_usuario` fica para quem perdeu a senha e o código (precisa de acesso ao servidor).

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

Todas pedem login, menos `health`, `auth/login`, `auth/situacao`, `auth/cadastro`, `auth/recuperar` e a logomarca
(`GET /api/config/logo`). Login e recuperação limitam as tentativas erradas por IP (10 e 5 a cada 15 minutos). A lista completa, com o formato de cada uma, está em http://localhost:8000/docs.

| Grupo | Prefixo | Telas |
|---|---|---|
| Login e conta | `/api/auth` (login, situacao, cadastro, recuperar, codigo-recuperacao, eu, trocar-senha) | X1, X2, C1 |
| Configurações | `/api/config` (loja, logo, precos, estoque, notificacoes), `/api/categorias`, `/api/restritas`, `/api/sefaz` | C1–C8 |
| Produtos e preços | `/api/produtos`, `/api/precos-travados`, `/api/margens-individuais` | P1–P3 |
| Notas | `/api/notas` (importar, análise, decisão, aplicar, etiquetas, linha do tempo) | N1–N11 |
| SEFAZ | `/api/sefaz` (status, certificado, buscar, ciência, manifestação) | C5, X5, N1, N10 |
| Venda e estoque | `/api/vendas`, `/api/produtos/codigo/{codigo}`, `/api/estoque` | P4–P7 |
| Financeiro | `/api/financeiro` (contas, pagar, reabrir, lançamentos, fluxo) | F1–F4 |
| Fornecedores | `/api/fornecedores` | S1, S2 |
| Acompanhamento | `/api/historico`, `/api/inicio`, `/api/avisos` | H1, Início, X4 |

Dúvidas e placeholders deixados para conferir: `../docs/PAM-Agro-duvidas-tcc2.md`.
