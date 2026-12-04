from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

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
    config.margem_definida = True  # X2, passo "Defina sua margem"
    db.commit()
    return ConfigPrecos.model_validate(config)


def _loja(config: Configuracao) -> ConfigLoja:
    return ConfigLoja.model_validate(config)


@router.get("/loja")
def ler_loja(db: DbSession) -> ConfigLoja:
    return _loja(_config(db))


CAMPOS_LOJA = ("nome_loja", "cnpj_loja", "contato_loja", "endereco_loja", "uf_loja")


@router.put("/loja")
def salvar_loja(dados: ConfigLoja, db: DbSession, usuario: UsuarioAtual) -> ConfigLoja:
    config = _config(db)
    antes = {c: getattr(config, c) for c in CAMPOS_LOJA}
    depois = {c: getattr(dados, c) or (None if c != "nome_loja" else "") for c in CAMPOS_LOJA}
    for campo, valor in depois.items():
        setattr(config, campo, valor)
    if antes != depois:
        historico.registrar(
            db, TipoHistorico.CONFIGURACAO, "Dados da loja alterados", usuario, entidade="configuracao", entidade_id=1,
            antes={k: v for k, v in antes.items() if v != depois[k]}, depois={k: v for k, v in depois.items() if v != antes[k]},
        )
    db.commit()
    return _loja(config)


# --- C6: avisos do sino -------------------------------------------------------------------

TIPOS_AVISO = {
    "NOTAS_NOVAS": "Notas novas desde o último acesso",
    "CIENCIA": "Nota aguardando ciência",
    "MANIFESTACAO": "Manifestação com prazo próximo",
    "ESTOQUE_BAIXO": "Estoque baixo",
    "CONTA_VENCENDO": "Conta vencendo",
    "CONTA_ATRASADA": "Conta atrasada",
    "ETIQUETAS": "Etiquetas para atualizar",
    "ERRO_SEFAZ": "Erro na busca automática da SEFAZ",
    "NOTA_CANCELADA": "Nota cancelada pelo fornecedor",
}


class PreferenciaAviso(BaseModel):
    tipo: str
    nome: str
    ligado: bool


class Notificacoes(BaseModel):
    avisos: list[PreferenciaAviso]


def desligados(config: Configuracao) -> set[str]:
    return {t for t in config.avisos_desligados.split(",") if t}


def _notificacoes(config: Configuracao) -> Notificacoes:
    fora = desligados(config)
    return Notificacoes(avisos=[PreferenciaAviso(tipo=t, nome=n, ligado=t not in fora) for t, n in TIPOS_AVISO.items()])


@router.get("/notificacoes")
def ler_notificacoes(db: DbSession) -> Notificacoes:
    return _notificacoes(_config(db))


class NotificacoesEntrada(BaseModel):
    desligados: list[str]


@router.put("/notificacoes")
def salvar_notificacoes(dados: NotificacoesEntrada, db: DbSession, usuario: UsuarioAtual) -> Notificacoes:
    invalidos = set(dados.desligados) - TIPOS_AVISO.keys()
    if invalidos:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"Aviso desconhecido: {', '.join(sorted(invalidos))}")
    config = _config(db)
    novo = ",".join(t for t in TIPOS_AVISO if t in dados.desligados)
    if novo != config.avisos_desligados:
        historico.registrar(db, TipoHistorico.CONFIGURACAO, "Preferências de avisos alteradas", usuario, entidade="configuracao",
                            entidade_id=1, antes={"desligados": config.avisos_desligados}, depois={"desligados": novo})
        config.avisos_desligados = novo
    db.commit()
    return _notificacoes(config)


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
