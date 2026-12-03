from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app.config import BACKEND_DIR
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
# Sem login: a logomarca é pública (o <img> do navegador não manda o token).
publico = APIRouter(prefix="/api/config", tags=["configurações"])

PASTA_UPLOADS = BACKEND_DIR / "uploads"
# Assinatura dos primeiros bytes → extensão. Não confia na extensão nem no tipo mandados pelo navegador.
FORMATOS_LOGO = {b"\x89PNG\r\n\x1a\n": ".png", b"\xff\xd8\xff": ".jpg", b"RIFF": ".webp"}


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
    loja = ConfigLoja.model_validate(config)
    loja.tem_logo = _arquivo_logo(config) is not None
    return loja


def _arquivo_logo(config: Configuracao) -> Path | None:
    if not config.logo_arquivo:
        return None
    caminho = PASTA_UPLOADS / config.logo_arquivo
    return caminho if caminho.is_file() else None


@router.get("/loja")
def ler_loja(db: DbSession) -> ConfigLoja:
    return _loja(_config(db))


CAMPOS_LOJA = ("nome_loja", "cnpj_loja", "contato_loja", "endereco_loja")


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


@router.post("/logo")
async def enviar_logo(arquivo: UploadFile, db: DbSession, usuario: UsuarioAtual) -> ConfigLoja:
    """C1: logomarca das etiquetas. PNG, JPG ou WebP, até 1 MB. Fica em back-end/uploads/ (fora do git)."""
    bruto = await arquivo.read(1024 * 1024 + 1)
    if len(bruto) > 1024 * 1024:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Imagem maior que 1 MB")
    ext = next((e for assinatura, e in FORMATOS_LOGO.items() if bruto.startswith(assinatura)), None)
    if ext == ".webp" and bruto[8:12] != b"WEBP":
        ext = None
    if ext is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Envie uma imagem PNG, JPG ou WebP")
    config = _config(db)
    PASTA_UPLOADS.mkdir(exist_ok=True)
    antigo = _arquivo_logo(config)
    if antigo is not None:
        antigo.unlink()
    (PASTA_UPLOADS / f"logo{ext}").write_bytes(bruto)
    config.logo_arquivo = f"logo{ext}"
    historico.registrar(db, TipoHistorico.CONFIGURACAO, "Logomarca da loja enviada", usuario, entidade="configuracao", entidade_id=1)
    db.commit()
    return _loja(config)


@router.delete("/logo")
def remover_logo(db: DbSession, usuario: UsuarioAtual) -> ConfigLoja:
    config = _config(db)
    antigo = _arquivo_logo(config)
    if antigo is not None:
        antigo.unlink()
    if config.logo_arquivo:
        config.logo_arquivo = None
        historico.registrar(db, TipoHistorico.CONFIGURACAO, "Logomarca da loja removida", usuario, entidade="configuracao", entidade_id=1)
    db.commit()
    return _loja(config)


@publico.get("/logo", response_class=FileResponse)
def ver_logo(db: DbSession) -> FileResponse:
    caminho = _arquivo_logo(_config(db))
    if caminho is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Loja sem logomarca")
    return FileResponse(caminho, headers={"Cache-Control": "no-cache"})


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
