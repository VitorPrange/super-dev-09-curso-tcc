# Instalador do Pet Agro: plano

**Objetivo:** um `Instalar-PAM-Agro-X.Y.Z.exe` que instala tudo na loja e se atualiza pelo GitHub.
**Spec:** [desenho](../specs/2026-12-12-instalador-windows-design.md), incluindo a tabela de casos de falha.
**Arquitetura:** o FastAPI serve as telas; o PyInstaller gera dois programas (servidor sem janela e suporte no
terminal); um módulo cuida do MySQL próprio; o Inno Setup instala, e o GitHub Actions publica.

## Regras para todas as tarefas

- Em desenvolvimento nada muda: `iniciar-pam.ps1`, `pytest` e `ng serve`.
- Nada de novo em `requirements.txt` só por causa do empacotamento (vai em `instalador/requirements.txt`).
- Instalado: dados só em `%ProgramData%\PAM Agro`; servidor e banco só em `127.0.0.1`.
- Textos para a loja em português simples. Arquivos gerados fora do git.

## Tarefas

| # | Entrega | Arquivos | Prova |
|---|---|---|---|
| 1 | Telas pelo FastAPI, caminhos e versão | `app/caminhos.py`, `config.py`, `main.py`, `email.py`, `sefaz.py`, `core/api.ts`, `proxy.conf.json`, `angular.json` | `tests/test_instalado.py`; `ng build`; `ng test` |
| 2 | Backup e restauração | `app/servicos/backup.py` | `tests/test_backup.py` com MySQL real: ida e volta, arquivo cortado, limite de 30 |
| 3 | Busca e download de atualização | `app/servicos/atualizacao.py`, `app/routers/sistema.py` | `tests/test_atualizacao.py`: versões, sem internet, download cortado, hash errado, permissão negada |
| 4 | Aviso e tela Sistema | `core/sistema.ts`, `layout/`, `pages/config/sistema.ts` | `ng test`, `ng build`, navegador |
| 5 | Banco próprio | `instalador/banco.py` | `preparar` de verdade numa pasta com espaços, rodado duas vezes e com falhas provocadas |
| 6 | Programas | `instalador/servidor.py`, `instalador/suporte.py`, `instalador/pam.spec` | `.exe` sobe, duplo clique, porta ocupada, parar |
| 7 | Instalador | `instalador/PAM-Agro.iss`, `instalador/empacotar.ps1` | compila; instalar, atualizar, falhar e desinstalar |
| 8 | Publicação | `.github/workflows/versao.yml`, `instalador/testar.ps1` | roda no GitHub |

## Pontos de atenção na revisão

1. Migração quebrada: a loja tem que amanhecer com a versão antiga e os dados certos.
2. Queda de energia entre trocar o programa e migrar.
3. `preparar` nunca pode criar um banco vazio por cima de um com dados.
4. Um backup ruim nunca pode apagar um bom.
5. Nenhuma senha em log, linha de comando ou instalador.
