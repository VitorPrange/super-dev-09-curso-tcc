from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, StringConstraints

from app.database import DbSession
from app.models import Configuracao
from app.models.enums import TipoHistorico
from app.schemas import ConfigLoja, ConfigPrecos
from app.schemas.comum import Cep, ConfigEstoque
from app.seguranca import UsuarioAtual, usuario_atual
from app.servicos import cep as servico_cep
from app.servicos import historico, pix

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


CAMPOS_LOJA = (
    "nome_loja", "cnpj_loja", "contato_loja",
    "cep_loja", "rua_loja", "numero_loja", "complemento_loja", "bairro_loja", "cidade_loja", "uf_loja",
)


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


@router.get("/cep/{cep}")
def endereco_do_cep(cep: Cep) -> servico_cep.Endereco:
    """Preenche o endereço da loja a partir do CEP."""
    try:
        endereco = servico_cep.buscar(cep)
    except servico_cep.ErroCep as e:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(e)) from None
    if endereco is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "CEP não encontrado. Confira os números ou preencha o endereço à mão.")
    return endereco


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


# --- C9: Pix (QR code com o valor na venda) ------------------------------------------------

class ConfigPix(BaseModel):
    """Tudo opcional: sem chave, a venda por Pix só não mostra o QR code."""

    pix_tipo_chave: Literal["CPF", "CNPJ", "TELEFONE", "EMAIL", "ALEATORIA"] | None = None
    pix_chave: Annotated[str, StringConstraints(strip_whitespace=True, max_length=77)] | None = None
    pix_nome: Annotated[str, StringConstraints(strip_whitespace=True, max_length=60)] | None = None
    pix_cidade: Annotated[str, StringConstraints(strip_whitespace=True, max_length=60)] | None = None


class CobrancaPix(BaseModel):
    copia_e_cola: str
    imagem: str  # PNG em data URI
    valor: int
    nome: str
    cidade: str
    chave: str


CAMPOS_PIX = ("pix_tipo_chave", "pix_chave", "pix_nome", "pix_cidade")


def _pix(config: Configuracao) -> ConfigPix:
    return ConfigPix(**{c: getattr(config, c) for c in CAMPOS_PIX})


@router.get("/pix")
def ler_pix(db: DbSession) -> ConfigPix:
    return _pix(_config(db))


@router.put("/pix")
def salvar_pix(dados: ConfigPix, db: DbSession, usuario: UsuarioAtual) -> ConfigPix:
    """Confere e padroniza a chave (CPF só números, telefone +55...), e corta nome e cidade no limite do Pix."""
    depois: dict[str, str | None] = {c: None for c in CAMPOS_PIX}
    if dados.pix_chave:
        if not dados.pix_tipo_chave:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Escolha o tipo da chave Pix.")
        try:
            depois["pix_chave"] = pix.normalizar_chave(dados.pix_tipo_chave, dados.pix_chave)
        except pix.ChavePixInvalida as e:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(e)) from None
        depois["pix_tipo_chave"] = dados.pix_tipo_chave
        depois["pix_nome"] = pix.limpar_texto(dados.pix_nome or "", pix.MAX_NOME) or None
        depois["pix_cidade"] = pix.limpar_texto(dados.pix_cidade or "", pix.MAX_CIDADE) or None
        if not depois["pix_nome"] or not depois["pix_cidade"]:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Preencha o nome do recebedor e a cidade.")
    config = _config(db)
    antes = {c: getattr(config, c) for c in CAMPOS_PIX}
    for campo, valor in depois.items():
        setattr(config, campo, valor)
    if antes != depois:
        historico.registrar(
            db, TipoHistorico.CONFIGURACAO, "Dados do Pix alterados", usuario, entidade="configuracao", entidade_id=1,
            antes={k: v for k, v in antes.items() if v != depois[k]}, depois={k: v for k, v in depois.items() if v != antes[k]},
        )
    db.commit()
    return _pix(config)


@router.get("/pix/cobranca")
def cobranca_pix(db: DbSession, valor: Annotated[int, Query(gt=0, le=2_000_000_000)]) -> CobrancaPix:
    """QR code do Pix com o valor (em centavos). 404 se o Pix não foi configurado."""
    config = _config(db)
    if not (config.pix_chave and config.pix_nome and config.pix_cidade):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Pix não configurado. Preencha em Configurações / Pix.")
    texto = pix.payload(config.pix_chave, config.pix_nome, config.pix_cidade, valor)
    return CobrancaPix(copia_e_cola=texto, imagem=pix.qr_png(texto), valor=valor,
                       nome=config.pix_nome, cidade=config.pix_cidade, chave=config.pix_chave)
