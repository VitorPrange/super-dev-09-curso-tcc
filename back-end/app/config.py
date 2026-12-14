from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, PydanticBaseSettingsSource, SettingsConfigDict

from app.caminhos import INSTALADO, PASTA_DADOS

# back-end/ (a pasta acima de app/). Para dados (.env, certificado, e-mails), use PASTA_DADOS.
BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PASTA_DADOS / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str
    database_url_test: str = ""
    jwt_secret: str = ""
    jwt_expira_minutos: int = 480
    # "Manter conectado": a sessão fica no computador por este tempo (trocar a senha ou "Sair" encerram antes).
    jwt_expira_dias_manter: int = 30
    certificado_path: Path = Path("secrets/certificado.pfx")
    certificado_senha: str = ""
    sefaz_ca_bundle: str = ""  # cadeia ICP-Brasil (arquivo .pem), se o certifi não tiver
    sefaz_agendador: bool = True  # busca automática de hora em hora (desligada nos testes)

    # E-mail ("Esqueci minha senha"). Sem SMTP_HOST, o e-mail vira arquivo em back-end/emails/ (caixa de saída local).
    front_url: str = "http://localhost:4200"  # base do link mandado no e-mail
    smtp_host: str = ""
    smtp_porta: int = 587
    smtp_usuario: str = ""
    smtp_senha: str = ""
    smtp_remetente: str = ""  # ex.: "Pet Agro <loja@exemplo.com>"; vazio = smtp_usuario
    smtp_ssl: bool = False  # True = SSL direto (porta 465); False = STARTTLS (porta 587)

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        # Na loja só vale o .env do Pet Agro: um DATABASE_URL de outro programa do computador não pode trocar o banco.
        if INSTALADO:
            return init_settings, dotenv_settings
        return init_settings, env_settings, dotenv_settings, file_secret_settings


@lru_cache
def get_settings() -> Settings:
    return Settings()
