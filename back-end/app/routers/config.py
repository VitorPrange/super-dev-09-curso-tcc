from fastapi import APIRouter, Depends

from app.database import DbSession
from app.models import Configuracao
from app.schemas import ConfigLoja, ConfigPrecos
from app.seguranca import usuario_atual

router = APIRouter(
    prefix="/api/config", tags=["configurações"], dependencies=[Depends(usuario_atual)]
)


def _config(db: DbSession) -> Configuracao:
    # A linha id = 1 é criada pela primeira migração.
    config = db.get(Configuracao, 1)
    if config is None:
        raise RuntimeError("Linha de configuração ausente: rode `alembic upgrade head`")
    return config


@router.get("/precos")
def ler_precos(db: DbSession) -> ConfigPrecos:
    return ConfigPrecos.model_validate(_config(db))


@router.put("/precos")
def salvar_precos(dados: ConfigPrecos, db: DbSession) -> ConfigPrecos:
    """Muda o preço sugerido das próximas notas; os preços atuais não mudam."""
    config = _config(db)
    config.margem_global = dados.margem_global
    config.arredondar_precos = dados.arredondar_precos
    db.commit()
    return ConfigPrecos.model_validate(config)


@router.get("/loja")
def ler_loja(db: DbSession) -> ConfigLoja:
    return ConfigLoja.model_validate(_config(db))


@router.put("/loja")
def salvar_loja(dados: ConfigLoja, db: DbSession) -> ConfigLoja:
    config = _config(db)
    config.nome_loja = dados.nome_loja
    config.cnpj_loja = dados.cnpj_loja
    config.contato_loja = dados.contato_loja
    db.commit()
    return ConfigLoja.model_validate(config)
