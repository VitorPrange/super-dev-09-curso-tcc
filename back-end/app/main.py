from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import agendador
from app.config import get_settings
from app.routers import (
    abreviacoes, auth, categorias, config, estoque, etiquetas, financeiro, fornecedores, historico, inicio, notas, precos, produtos,
    restritas, revisao, sefaz, vendas,
)


@asynccontextmanager
async def ciclo_de_vida(_: FastAPI) -> AsyncIterator[None]:
    if get_settings().sefaz_agendador:
        agendador.iniciar()
    yield
    agendador.parar()


app = FastAPI(title="PAM Agro API", lifespan=ciclo_de_vida)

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


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
