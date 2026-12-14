"""Pix estático com valor ("Pix Copia e Cola" / BR Code), no padrão EMV do Banco Central.

O texto gerado aqui é o mesmo que os bancos leem no QR code: campos "ID + tamanho + valor"
e, no fim, um CRC16 que o app do banco confere. Não passa por banco nem intermediário:
o cliente paga e o dinheiro cai na conta da chave. O sistema não fica sabendo do pagamento.

Manual: "Manual de Padrões para Iniciação do Pix" (BCB), anexo do BR Code.
"""

import re
import unicodedata
import uuid

import segno

TIPOS_CHAVE = ("CPF", "CNPJ", "TELEFONE", "EMAIL", "ALEATORIA")

# Limites do padrão: nome do recebedor até 25 caracteres, cidade até 15, txid até 25.
MAX_NOME = 25
MAX_CIDADE = 15


class ChavePixInvalida(ValueError):
    pass


def _so_digitos(texto: str) -> str:
    return re.sub(r"\D", "", texto)


def normalizar_chave(tipo: str, chave: str) -> str:
    """Põe a chave no formato que o Pix espera (CPF/CNPJ só números, telefone +55..., e-mail minúsculo)."""
    chave = chave.strip()
    if tipo == "CPF":
        d = _so_digitos(chave)
        if len(d) != 11:
            raise ChavePixInvalida("CPF precisa ter 11 dígitos.")
        return d
    if tipo == "CNPJ":
        d = _so_digitos(chave)
        if len(d) != 14:
            raise ChavePixInvalida("CNPJ precisa ter 14 dígitos.")
        return d
    if tipo == "TELEFONE":
        d = _so_digitos(chave)
        if len(d) in (10, 11):  # DDD + número, sem o 55
            d = "55" + d
        if not (d.startswith("55") and len(d) in (12, 13)):
            raise ChavePixInvalida("Telefone precisa ter DDD + número (ex.: 47 99999-0000).")
        return "+" + d
    if tipo == "EMAIL":
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", chave) or len(chave) > 77:
            raise ChavePixInvalida("E-mail inválido.")
        return chave.lower()
    if tipo == "ALEATORIA":
        try:
            return str(uuid.UUID(chave))
        except ValueError:
            raise ChavePixInvalida("Chave aleatória inválida (formato 123e4567-e89b-12d3-a456-426614174000).") from None
    raise ChavePixInvalida(f"Tipo de chave desconhecido: {tipo}")


def limpar_texto(texto: str, maximo: int) -> str:
    """Tira acentos e caracteres fora do ASCII (alguns bancos recusam) e corta no limite do padrão."""
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    sem_acento = re.sub(r"[^A-Za-z0-9 .,\-/&]", "", sem_acento)
    return re.sub(r"\s+", " ", sem_acento).strip().upper()[:maximo].strip()


def _campo(id_: str, valor: str) -> str:
    if len(valor) > 99:
        raise ValueError(f"Campo {id_} passa de 99 caracteres")
    return f"{id_}{len(valor):02d}{valor}"


def crc16(texto: str) -> str:
    """CRC16-CCITT (polinômio 0x1021, início 0xFFFF), em 4 dígitos hexadecimais maiúsculos."""
    crc = 0xFFFF
    for byte in texto.encode():
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) if crc & 0x8000 else (crc << 1)
            crc &= 0xFFFF
    return f"{crc:04X}"


def payload(chave: str, nome: str, cidade: str, valor_centavos: int, txid: str = "***") -> str:
    """Monta o "Pix Copia e Cola". `chave` já normalizada; `txid` "***" = sem identificador."""
    conta = _campo("00", "br.gov.bcb.pix") + _campo("01", chave)
    partes = [
        _campo("00", "01"),  # versão do payload
        _campo("26", conta),
        _campo("52", "0000"),  # categoria do comerciante (não informada)
        _campo("53", "986"),  # moeda: real
    ]
    if valor_centavos > 0:
        partes.append(_campo("54", f"{valor_centavos // 100}.{valor_centavos % 100:02d}"))
    partes += [
        _campo("58", "BR"),
        _campo("59", limpar_texto(nome, MAX_NOME) or "RECEBEDOR"),
        _campo("60", limpar_texto(cidade, MAX_CIDADE) or "BRASIL"),
        _campo("62", _campo("05", txid)),
    ]
    sem_crc = "".join(partes) + "6304"
    return sem_crc + crc16(sem_crc)


def qr_png(texto: str) -> str:
    """QR code em PNG como data URI (data:image/png;base64,...), pronto para um <img src>."""
    return segno.make(texto, error="m", micro=False).png_data_uri(scale=8, border=2)
