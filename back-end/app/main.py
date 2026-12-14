from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware

from app import agendador
from app.caminhos import INSTALADO, PASTA_TELAS, VERSAO
from app.config import get_settings
from app.routers import (
    abreviacoes, auth, categorias, config, estoque, etiquetas, financeiro, fornecedores, historico, inicio, notas, precos, produtos,
    restritas, revisao, sefaz, sistema, vendas,
)
from app.servicos import atualizacao
from app.servicos.sefaz import limpar_temporarios


@asynccontextmanager
async def ciclo_de_vida(_: FastAPI) -> AsyncIterator[None]:
    if get_settings().sefaz_agendador:
        agendador.iniciar()
    if INSTALADO:
        limpar_temporarios()
        atualizacao.limpar_instalados()
        agendador.iniciar_manutencao()
    yield
    agendador.parar()


app = FastAPI(title="Pet Agro API", lifespan=ciclo_de_vida)

if INSTALADO:
    # Telas e API no mesmo endereço: sem CORS. Só o endereço local é aceito, para um site qualquer aberto no
    # navegador da loja não conseguir se passar pelo Pet Agro (DNS rebinding).
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
else:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:4200"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

app.include_router(auth.router)
app.include_router(config.router)
app.include_router(categorias.router)
app.include_router(produtos.router)
app.include_router(precos.router)
app.include_router(notas.router)
app.include_router(revisao.router)
app.include_router(restritas.router)
app.include_router(etiquetas.router)
app.include_router(historico.router)
app.include_router(inicio.router)
app.include_router(vendas.router)
app.include_router(estoque.router)
app.include_router(financeiro.router)
app.include_router(fornecedores.router)
app.include_router(sefaz.router)
app.include_router(abreviacoes.router)
app.include_router(sistema.router)


@app.get("/api/health")
def health() -> dict[str, str | None]:
    """`app`: o programa confere se quem responde na porta é mesmo o Pet Agro. `versao` e `nova_versao`: a tela recarrega
    depois de atualizar e avisa que saiu versão nova, sem depender do login."""
    nova = atualizacao.estado.disponivel
    return {"status": "ok", "app": "pam-agro", "versao": VERSAO, "nova_versao": nova.numero if nova else None}


def servir_telas(api: FastAPI, pasta: Path) -> None:
    """Entrega as telas do Angular (`ng build`) no mesmo endereço da API. Em desenvolvimento quem faz isso é o `ng serve`."""

    @api.api_route("/api/{resto:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"], include_in_schema=False)
    def rota_inexistente(resto: str) -> None:
        raise HTTPException(404, "Rota não encontrada")  # sem isto, viria a página inicial no lugar do erro

    @api.middleware("http")
    async def sem_cache_na_pagina(request: Request, call_next) -> Response:
        # O index.html aponta para arquivos com nome novo a cada versão: guardado no navegador, quebraria ao atualizar.
        resposta = await call_next(request)
        if resposta.headers.get("content-type", "").startswith("text/html"):
            resposta.headers["Cache-Control"] = "no-cache"
        return resposta

    api.frontend("/", directory=pasta, fallback="index.html")


if PASTA_TELAS.is_dir():
    servir_telas(app, PASTA_TELAS)
