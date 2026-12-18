# Instalador do Pet Agro para Windows: desenho

Situação: **aprovado pelo Vitor em 12/12/2026**, com o pedido de prever todos os casos de falha (seção própria abaixo).

## Por quê

Hoje, para usar o Pet Agro no computador da loja, é preciso instalar Git, Python, Node e MySQL, clonar o projeto e rodar
scripts. A meta é levar **um arquivo só** (`Instalar-PAM-Agro-1.0.0.exe`), instalar e usar.

## O que vai acontecer na loja

**Primeira vez:** duplo clique no instalador > "Sim" na permissão de administrador > Avançar > Concluir. O Pet Agro abre no
navegador e a pessoa clica em **Criar conta**. O sistema começa vazio, sem dados de demonstração.

**Todo dia:** o Pet Agro sobe sozinho, escondido, quando a pessoa entra no Windows. O ícone da área de trabalho só abre a
tela. Fechar o navegador não desliga o Pet Agro, então a busca de hora em hora na SEFAZ continua.

**Atualizar:** o Pet Agro vê no GitHub que saiu versão nova e mostra um aviso com o botão **Atualizar agora**. Um clique e
um "Sim" na permissão do Windows: ele baixa, faz um backup, troca os programas, aplica as migrações e abre de novo. Os
dados ficam. Ninguém precisa ir à loja. Sem internet, rodar o instalador novo por cima (pen drive) faz o mesmo.

**Desinstalar:** remove programa e serviço do banco. **Os dados e backups ficam**; apagar é manual.

## Objetivos

- Instalar sem internet e sem baixar nada na loja.
- Publicar uma versão do computador do Vitor e atualizar a loja à distância.
- Não perder dados ao atualizar, reinstalar ou desinstalar.
- Conviver com outro MySQL que já exista no computador.
- Continuar desenvolvendo como hoje (`iniciar-pam.ps1`, `pytest`, `ng serve`).

## Fora desta versão

Acesso por outros computadores ou celular, atualização sem nenhum clique, assinatura digital do instalador,
janela própria sem navegador e levar para a loja os dados do computador de desenvolvimento.

## Alternativas consideradas

| Caminho | Troca | Decisão |
|---|---|---|
| **Instalador com PyInstaller + MySQL + Inno Setup** | Mantém a stack do TCC; a parte do MySQL dá mais trabalho | **Escolhido pelo Vitor** |
| Instalador com SQLite | Mais leve; troca o banco do TCC e exige refazer migrações e retestar | Não |
| Pasta portátil | Sem instalação; fácil mover ou apagar com os dados junto | Não |

## Como é montado

```
C:\Program Files\PAM Agro\programa\  programa (trocado a cada atualização; a versão anterior fica em
                                    programa.anterior até a nova funcionar)
  PAMAgro.exe, PAMAgro-Suporte.exe, _internal\
                                    Python + FastAPI + telas do Angular + migrações
  mysql\                            só o necessário do MySQL 8.4, com a licença dele
C:\ProgramData\PAM Agro\            dados (nunca apagados pelo instalador)
  .env, secrets\, emails\, backups\, logs\
  mysql\                            banco e senha do root (só administradores)
```

1. **Telas servidas pelo FastAPI.** `app.frontend()` entrega o resultado do `ng build`. No Angular, `API_URL` vira
   `/api`; no desenvolvimento, um proxy do `ng serve` manda `/api` para a porta 8000. Uma rota `/api` inexistente deve
   continuar respondendo 404, não a página do Angular.
2. **Pasta de dados separada.** Uma `PASTA_DADOS` no `config.py`: `back-end/` no desenvolvimento, `ProgramData` quando
   instalado. Passam a usá-la o `.env`, o certificado e a senha dele (`servicos/sefaz.py`) e os e-mails
   (`servicos/email.py`).
3. **`PAMAgro.exe`** sobe o uvicorn com um worker, só em `127.0.0.1`, e tem estes comandos:
   - sem nada: sobe o servidor se preciso, espera o `/api/health` e abre o navegador;
   - `--segundo-plano`: sobe sem abrir o navegador (usado na entrada do Windows).

   Como não há janela, erros vão para `logs\`, e uma falha ao abrir mostra uma mensagem simples. Um segundo programa,
   **`PAMAgro-Suporte.exe`**, abre no terminal e é para quem cuida do sistema: `preparar` (passo do instalador,
   abaixo), `parar`, `remover-servico`, `situacao`, `backup`, `restaurar <arquivo>` e `trocar-senha` (reaproveita `scripts/criar_usuario.py`).
4. **MySQL próprio.** Serviço do Windows `PAMAgroMySQL`, porta **3307**, só em `127.0.0.1`, iniciando com o Windows.
   Porta e nome são diferentes do padrão para não mexer em outro MySQL.
5. **`preparar`**, que pode rodar de novo sem estragar nada: cria o `my.ini` e os dados (`mysqld
   --initialize-insecure`), instala e inicia o serviço, troca na hora a senha vazia do root por uma aleatória, cria o
   banco e o usuário `pam_agro`, gera o `.env` com senha e `JWT_SECRET` novos e roda as migrações. Se já houver dados,
   faz backup e só migra. Nenhuma senha do computador de desenvolvimento vai no instalador.
6. **Inno Setup** junta tudo num `.exe`, instala antes o Visual C++ Redistributable (exigência do MySQL), chama o
   `preparar` e cria os atalhos. Se o `preparar` falhar, o instalador avisa e mostra onde está o log.
7. **`empacotar.ps1`** gera o instalador com um comando: `ng build`, PyInstaller, cópia do MySQL e Inno Setup. Roda
   igual no computador do Vitor e no GitHub. O resultado fica fora do git.

## Atualização pelo GitHub

1. O Vitor faz commits e push normalmente. **Isso não mexe na loja.**
2. Quando quer liberar, cria e envia uma tag de versão: `git tag v1.0.1` e `git push origin v1.0.1`.
3. O GitHub Actions, numa máquina Windows, roda o `pytest` e o `empacotar.ps1` e publica o instalador numa *Release*, com um `versao.json` (número, tamanho e SHA-256).
   Se algum teste falhar, nada é publicado.
4. O Pet Agro da loja consulta o `versao.json` da última *Release* ao abrir e a cada 6 horas. Sem internet, segue funcionando sem aviso.
5. No "Atualizar agora", baixa o instalador, confere o tamanho e o SHA-256 do `versao.json` e o executa em modo
   silencioso. Se o download falhar ou não conferir, nada é trocado.

**Por que tag, e não todo commit:** um commit pela metade iria parar no caixa da loja. Com a tag, só sai o que foi
liberado de propósito.

**Por que um clique, e não sozinho:** para não reiniciar o Pet Agro no meio de uma venda, e porque trocar arquivos em
`Program Files` pede permissão de administrador.

**Se a versão nova der problema:** instalar a versão anterior, que continua na página de *Releases*, e restaurar o
backup feito antes da atualização. O que foi lançado depois desse backup se perde.

**Depende de:** o repositório continuar **público** (a loja baixa sem senha, e o GitHub Actions é grátis). E a conta do
GitHub passa a ser a chave do computador da loja: quem publicar uma versão lá instala programa nele. Por isso, manter a
verificação em duas etapas ligada.

## Casos de falha previstos

**Instalar**

| Caso | O que o Pet Agro faz |
|---|---|
| Windows de 32 bits ou anterior ao 10 | O instalador recusa e explica |
| Pouco espaço em disco (menos de 2 GB) | Recusa antes de copiar qualquer coisa |
| Outro MySQL no computador | Usa serviço, porta e pasta próprios; o `mysqlx` (porta 33060) fica desligado |
| Porta 3307 ou 8420 ocupada ou reservada pelo Windows | Escolhe a próxima livre e guarda a escolha |
| Visual C++ já instalado, mais novo, ou pedindo reinício | Não conta como erro; o que vale é o `mysqld --version` funcionar |
| Energia cai no meio da criação do banco | O banco é criado numa pasta provisória e só depois renomeado; rodar de novo recomeça do ponto certo |
| Windows em português ou inglês | Permissões por SID, não pelo nome do grupo |
| Instalado com a senha de outro administrador | Pasta de dados liberada aos usuários do computador; Pet Agro abre na conta de quem está usando |
| Serviço preso em "marcado para exclusão" | Tenta de novo e, se não der, pede para reiniciar |
| Antivírus apagou um arquivo | O `preparar` confere os arquivos e diz qual falta |

**Usar todo dia**

| Caso | O que o Pet Agro faz |
|---|---|
| Duplo clique repetido, ou dois usuários do Windows | Um servidor só; os outros cliques só abrem a tela |
| Banco ainda subindo, ou se recuperando de queda de energia | Espera; se não subir, oferece "consertar" |
| Outro programa ocupou a porta do Pet Agro | Usa a próxima livre e abre no endereço certo |
| Variável de ambiente de outro programa com o mesmo nome (`DATABASE_URL`) | Ignorada: instalado, só vale o `.env` do Pet Agro |
| Antivírus que inspeciona HTTPS | A busca de atualização aceita também os certificados do Windows |
| Computador dormiu na hora do backup | Faz quando acordar |
| Disco enchendo | Logs com tamanho máximo, log binário do MySQL desligado, backups antigos apagados só depois de um novo dar certo |
| Site malicioso aberto no mesmo navegador | Só aceita pedidos para o endereço local do Pet Agro; sem CORS |
| `.env` apagado | `preparar` recria, sem perder dados |
| Senha do root do banco perdida | `preparar` redefine |

**Atualizar**

| Caso | O que o Pet Agro faz |
|---|---|
| Sem internet ou GitHub fora do ar | Continua normal; tenta depois |
| Vários clientes do provedor com o mesmo endereço de internet | Não usa a API do GitHub, que bloqueia depois de 60 consultas por hora |
| Download cortado, corrompido ou trocado | Confere tamanho e SHA-256; se não bater, apaga e não instala |
| "Não" na permissão do Windows | Nada muda; dá para tentar de novo |
| Clicar no ícone durante a atualização | Espera terminar |
| Backup de antes da atualização falha | Para ali e volta para a versão anterior |
| Migração falha no meio | Restaura o backup e volta para a versão anterior |
| Energia cai no meio da atualização | `programa.anterior` continua no disco; rodar o instalador de novo parte dela |
| Pular versões (1.0 para 1.5) | As migrações rodam em ordem |
| Instalar versão mais antiga sobre dados mais novos | Recusa abrir e explica: restaurar o backup daquela versão |
| Tela antiga aberta no navegador | Recarrega sozinha quando a versão muda |

**Backup e restauração**

| Caso | O que o Pet Agro faz |
|---|---|
| Backup incompleto | Só ganha o nome final se terminar com "Dump completed" |
| Restaurar o arquivo errado | Antes, faz um backup do estado atual |
| Restauração falha no meio | Volta o estado de antes |

**Não dá para prever daqui:** Windows em modo S (só aceita programas da loja da Microsoft), antivírus bloqueando o
instalador e defeito físico do disco. O último pede cópia dos backups fora do computador.

## Backup

Uma vez por dia com o Pet Agro ligado, e antes de cada atualização, via `mysqldump`. Guarda os 30 últimos. Inclui só o
banco: o certificado precisa ser guardado à parte. Esses backups ficam **no mesmo computador**, então não protegem
contra roubo ou defeito do disco; copiar a pasta `backups` para um pen drive ou nuvem continua manual.

## Limites conhecidos

- O Windows deve mostrar aviso de editor desconhecido, porque o instalador não é assinado. O antivírus também pode
  reclamar. Só dá para confirmar testando.
- Precisa de Windows 64 bits (exigência do MySQL) e da permissão de administrador na instalação.
- Outra pessoa com conta no mesmo Windows conseguiria ler a pasta de dados, porque o Pet Agro roda na conta de quem o usa.
- Sem SMTP, o "Esqueci minha senha" só grava um arquivo. Na loja, o caminho é o `trocar-senha`.
- A SEFAZ continua em homologação; este trabalho não muda isso.

## Como saber que ficou pronto

Num Windows 64 bits limpo, sem Python, Node nem MySQL, e **sem internet**:

1. Instalar, criar conta, importar um XML de exemplo e fazer uma venda.
2. Reiniciar: o Pet Agro volta sozinho e os dados estão lá.
3. Instalar uma versão nova por cima, com uma migração a mais: dados mantidos e backup criado.
4. Restaurar um backup e conferir os dados.
5. Desinstalar e reinstalar: os dados voltam.
6. Repetir a instalação num computador que já tem MySQL na porta 3306.
7. Com internet: publicar uma tag, ver o aviso, atualizar pelo botão e conferir os dados. Cortar a internet no meio do
   download e ver que a versão antiga continua funcionando.

No desenvolvimento, `pytest`, `ng build` e `iniciar-pam.ps1` continuam funcionando.

## Decisões minhas, para conferir

Porta 3307 do banco; porta do Pet Agro **8420** (a 8000 é comum em outros programas); iniciar junto com o Windows; 30
backups; manter os dados ao desinstalar; começar sem dados de demonstração.

## Ordem de construção

1. Telas pelo FastAPI e pasta de dados separada (dá para testar sem instalador).
2. `PAMAgro.exe` e `PAMAgro-Suporte.exe` com o PyInstaller.
3. `preparar`, backup e restauração.
4. Inno Setup e `empacotar.ps1`.
5. GitHub Actions, aviso e botão Atualizar agora.
6. Teste no Windows limpo e, depois, na loja.

## Fontes

- MySQL 8.4: [criar a pasta de dados](https://dev.mysql.com/doc/refman/8.4/en/data-directory-initialization.html),
  [serviço do Windows](https://dev.mysql.com/doc/refman/8.4/en/windows-start-service.html),
  [requisitos](https://dev.mysql.com/doc/refman/8.4/en/windows-installation.html)
- PyInstaller: [caminhos dentro do programa](https://pyinstaller.org/en/stable/runtime-information.html)
- Inno Setup: [[Files]](https://jrsoftware.org/ishelp/topic_filessection.htm),
  [[UninstallDelete]](https://jrsoftware.org/ishelp/topic_uninstalldeletesection.htm)
- GitHub: [última Release e digest](https://docs.github.com/en/rest/releases/releases),
  [limites das Releases](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases),
  [programas na máquina Windows do Actions](https://raw.githubusercontent.com/actions/runner-images/main/images/windows/Windows2025-Readme.md)
- `app.frontend()`: conferido no FastAPI 0.165.1 instalado em `back-end/.venv`
