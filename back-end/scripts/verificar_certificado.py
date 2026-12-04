"""Spike do encontro 1: abre o certificado A1 (.pfx) da loja e confere senha e validade.

Uso (na pasta back-end, com o .venv ativo):
    python -m scripts.verificar_certificado
    python -m scripts.verificar_certificado caminho/outro.pfx

Lê CERTIFICADO_PATH e CERTIFICADO_SENHA do .env. Não mostra a senha nem a chave.
"""

import sys
from datetime import UTC, datetime
from pathlib import Path

from cryptography.hazmat.primitives.serialization import pkcs12
from cryptography.x509.oid import NameOID

from app.config import BACKEND_DIR, get_settings


def main() -> int:
    settings = get_settings()
    caminho = Path(sys.argv[1]) if len(sys.argv) > 1 else settings.certificado_path
    if not caminho.is_absolute():
        caminho = BACKEND_DIR / caminho

    if not caminho.exists():
        print(f"Certificado não encontrado em {caminho}.")
        print("Copie o .pfx da loja para back-end/secrets/ e preencha CERTIFICADO_SENHA no .env.")
        return 1

    try:
        chave, cert, cadeia = pkcs12.load_key_and_certificates(
            caminho.read_bytes(), settings.certificado_senha.encode() or None
        )
    except ValueError as erro:
        print(f"Não abriu: senha errada ou arquivo inválido ({erro}).")
        return 1

    if cert is None or chave is None:
        print("O arquivo abriu, mas não tem certificado e chave privada juntos.")
        return 1

    agora = datetime.now(UTC)
    inicio, fim = cert.not_valid_before_utc, cert.not_valid_after_utc
    titular = cert.subject.get_attributes_for_oid(NameOID.COMMON_NAME)
    emissor = cert.issuer.get_attributes_for_oid(NameOID.COMMON_NAME)

    print("Certificado aberto com a senha do .env.")
    print(f"  Titular:  {titular[0].value if titular else cert.subject.rfc4514_string()}")
    print(f"  Emissor:  {emissor[0].value if emissor else cert.issuer.rfc4514_string()}")
    print(f"  Válido de {inicio:%d/%m/%Y} até {fim:%d/%m/%Y}")
    print(f"  Cadeia:   {len(cadeia)} certificado(s) intermediário(s)")

    if agora < inicio:
        print("  Situação: AINDA NÃO VÁLIDO")
        return 1
    if agora > fim:
        print("  Situação: VENCIDO")
        return 1
    print(f"  Situação: válido, faltam {(fim - agora).days} dias")
    return 0


if __name__ == "__main__":
    sys.exit(main())
