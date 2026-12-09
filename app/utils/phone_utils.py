# app/utils/phone_utils.py
import re


def format_phone_for_storage(phone: str) -> str:
    """
    Padroniza telefone para armazenamento no banco:
    - Remove tudo que não é dígito
    - Retorna "" se não houver dígitos válidos
    - Preserva DDD 55 nacional (10/11 dígitos) adicionando DDI 55
    - Normaliza prefixo internacional 0055 + nacional (10/11 dígitos)
    - Retorna apenas dígitos: 5573999999999
    """
    digits = re.sub(r"\D", "", phone or "")
    if not digits:
        return ""

    if digits.startswith("0055") and len(digits[4:]) in (10, 11):
        return "55" + digits[4:]

    if digits.startswith("0") and not digits.startswith("00") and len(digits[1:]) in (10, 11):
        return "55" + digits[1:]

    if len(digits) in (10, 11):
        return "55" + digits

    if len(digits) in (12, 13) and digits.startswith("55"):
        return digits

    digits_sem_zeros = digits.lstrip("0")
    if not digits_sem_zeros:
        return ""

    if not digits_sem_zeros.startswith("55"):
        return "55" + digits_sem_zeros

    return digits_sem_zeros


def format_phone_for_display(phone: str) -> str:
    """
    Formata telefone do banco para exibição legível:
    Entrada: 5573999999999
    Saída: +55 (73) 99999-9999  ou  +55 (73) 9999-9999
    """
    digits = re.sub(r"\D", "", phone or "")
    if not digits:
        return ""

    # Só remove DDI 55 quando houver 12+ dígitos (preserva DDD 55 nacional de 10/11 dígitos)
    if len(digits) >= 12 and digits.startswith("55"):
        digits = digits[2:]

    # Separa DDD e número
    if len(digits) >= 10:
        ddd = digits[:2]
        number = digits[2:]

        # Celular (9 dígitos) ou Fixo (8 dígitos)
        if len(number) == 9:
            # Celular: 9XXXX-XXXX
            formatted = f"+55 ({ddd}) {number[:5]}-{number[5:]}"
        elif len(number) == 8:
            # Fixo: XXXX-XXXX
            formatted = f"+55 ({ddd}) {number[:4]}-{number[4:]}"
        else:
            # Fallback: agrupa de 5 em 5
            formatted = f"+55 ({ddd}) {' '.join([number[i:i+5] for i in range(0, len(number), 5)])}"
    else:
        # Não conseguiu formatar, retorna como está com +55
        formatted = f"+55 {digits}"

    return formatted


def normalize_phone_for_search(phone: str) -> str:
    """
    Extrai apenas os últimos 9-11 dígitos para busca flexível.
    Útil para encontrar cliente mesmo se digitou com/sem 55, com/sem DDD.
    """
    digits = re.sub(r"\D", "", phone)
    # Retorna os últimos 9 dígitos (número) + DDD se disponível
    return digits[-11:] if len(digits) >= 11 else digits[-9:]
