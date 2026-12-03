from fastapi import APIRouter, Depends

from app.database import DbSession
from app.models import Configuracao
from app.models.enums import TipoHistorico
from app.schemas import ConfigLoja, ConfigPrecos
from app.schemas.comum import ConfigEstoque
from app.seguranca import UsuarioAtual, usuario_atual
from app.servicos import historico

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


@router.get("/estoque")
def ler_estoque(db: DbSession) -> ConfigEstoque:
    return ConfigEstoque.model_validate(_config(db))


@router.put("/estoque")
def salvar_estoque(dados: ConfigEstoque, db: DbSession, usuario: UsuarioAtual) -> ConfigEstoque:
    """C4. Vale para as próximas notas e vendas."""
    config = _config(db)
    antes = ConfigEstoque.model_validate(config).model_dump(mode="json")
    for campo, valor in dados.model_dump().items():
        setattr(config, campo, valor)
    depois = dados.model_dump(mode="json")
    if antes != depois:
        historico.registrar(
            db, TipoHistorico.CONFIGURACAO, "Configurações de estoque e vendas alteradas", usuario,
            entidade="configuracao", entidade_id=1,
            antes={k: v for k, v in antes.items() if v != depois[k]},
            depois={k: v for k, v in depois.items() if v != antes[k]},
        )
    db.commit()
    return ConfigEstoque.model_validate(config)
