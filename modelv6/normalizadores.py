"""
Normalizadores de dados para queries Neo4j
Garante que dados estejam limpos antes de gerar Cypher
"""
import re
from typing import Optional


def normalizar_cpf(cpf_raw: str) -> str:
    """
    Remove formatação de CPF, deixando apenas números.
    
    Exemplos:
        "123.456.789-00" -> "12345678900"
        "123 456 789 00" -> "12345678900"
        "12345678900" -> "12345678900"
    """
    if not cpf_raw:
        return ""
    return re.sub(r'[.\-\s]', '', cpf_raw.strip())


def normalizar_telefone(telefone_raw: str) -> str:
    """
    Remove formatação de telefone, mantendo apenas números (DDI + DDD + número).
    
    Exemplos:
        "(11) 98888-7777" -> "11988887777"
        "+55 11 98888-7777" -> "5511988887777"
        "21.9.9999.8888" -> "21999998888"
    """
    if not telefone_raw:
        return ""
    return re.sub(r'[() \-.]', '', telefone_raw.strip())


def normalizar_placa(placa_raw: str) -> str:
    """
    Remove formatação de placa de veículo (hífen), converte para maiúsculas.
    
    Exemplos:
        "ABC-1234" -> "ABC1234"
        "abc-1d23" -> "ABC1D23"
        "BRA2E19" -> "BRA2E19"
    """
    if not placa_raw:
        return ""
    placa = re.sub(r'[\-\s]', '', placa_raw.strip())
    return placa.upper()


def normalizar_imei(imei_raw: str) -> str:
    """
    Remove qualquer formatação de IMEI, deixando apenas números.
    
    Exemplos:
        "123456789012345" -> "123456789012345"
        "123-456-789-012-345" -> "123456789012345"
    """
    if not imei_raw:
        return ""
    return re.sub(r'[^0-9]', '', imei_raw.strip())


def normalizar_numero_caso(caso_raw: str) -> str:
    """
    Remove formatação de número de caso/processo.
    
    Exemplos:
        "2023.001.12345" -> "202300112345"
        "155" -> "155"
    """
    if not caso_raw:
        return ""
    return re.sub(r'[.\-/\s]', '', caso_raw.strip())


def extrair_termo_busca(query: str) -> Optional[str]:
    """
    Extrai termo de busca de uma query natural.
    Remove palavras comuns de stop.
    """
    # Remove palavras de stop comuns
    stop_words = {
        'o', 'a', 'os', 'as', 'de', 'do', 'da', 'dos', 'das',
        'em', 'no', 'na', 'nos', 'nas', 'com', 'por', 'para',
        'buscar', 'encontrar', 'localizar', 'ver', 'mostrar',
        'quem', 'qual', 'quais', 'onde', 'quando'
    }
    
    palavras = query.lower().split()
    termos = [p for p in palavras if p not in stop_words and len(p) > 2]
    
    return ' '.join(termos) if termos else None
