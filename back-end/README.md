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

## Usuário e certificado

```powershell
python -m scripts.criar_usuario            # cria o usuário único (ou troca a senha dele)
python -m scripts.verificar_certificado    # abre secrets\certificado.pfx com a senha do .env e mostra a validade
```

## Rodar

```powershell
fastapi dev app/main.py   # http://localhost:8000/api/health · docs em /docs
pytest                    # usa o pam_agro_test; cada teste é desfeito no fim
```

Rotas prontas (todas pedem login, menos `health` e `login`): `POST /api/auth/login` (formulário `username`/`password`),
`GET /api/auth/eu`, `POST /api/auth/trocar-senha`, `GET/PUT /api/config/precos`, `GET/PUT /api/config/loja`,
`GET/POST /api/categorias`, `PUT/DELETE /api/categorias/{id}`. Detalhes em http://localhost:8000/docs.
