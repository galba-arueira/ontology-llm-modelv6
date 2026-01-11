"""
Ferramentas MCP especializadas para gerar queries Cypher do Neo4j.
Cada ferramenta normaliza dados e retorna query pré-validada.
"""
import json
from typing import Dict, Any
from normalizadores import (
    normalizar_cpf, normalizar_telefone, normalizar_placa,
    normalizar_imei, normalizar_numero_caso
)
import query_templates as qt


def buscar_por_cpf(cpf_raw: str) -> str:
    """
    Gera query Cypher para buscar pessoa por CPF.
    Normaliza automaticamente o CPF (remove pontos, traços).
    """
    cpf_limpo = normalizar_cpf(cpf_raw)
    
    if not cpf_limpo:
        return json.dumps({
            "erro": "CPF inválido ou vazio",
            "cypher": None,
            "parameters": {}
        })
    
    return json.dumps({
        "cypher": qt.BUSCAR_POR_CPF.strip(),
        "parameters": {"cpf": cpf_limpo},
        "explanation": f"Busca TargetPerson onde lista 'cpf' contém '{cpf_limpo}' (normalizado de '{cpf_raw}')",
        "notes": "Propriedade cpf é LIST, usa IN ao invés de ="
    }, indent=2, ensure_ascii=False)


def buscar_por_telefone(telefone_raw: str) -> str:
    """
    Gera query Cypher para buscar telefone.
    Normaliza automaticamente (remove parênteses, traços, espaços).
    """
    telefone_limpo = normalizar_telefone(telefone_raw)
    
    if not telefone_limpo:
        return json.dumps({
            "erro": "Telefone inválido ou vazio",
            "cypher": None,
            "parameters": {}
        })
    
    return json.dumps({
        "cypher": qt.BUSCAR_POR_TELEFONE.strip(),
        "parameters": {"telefone": telefone_limpo},
        "explanation": f"Busca PhoneNumber onde lista 'phoneNumberValue' contém '{telefone_limpo}' (normalizado de '{telefone_raw}')",
        "notes": "Propriedade phoneNumberValue é LIST"
    }, indent=2, ensure_ascii=False)


def buscar_dono_telefone(telefone_raw: str) -> str:
    """
    Gera query para encontrar dono de um telefone.
    Caminho: PhoneNumber <- hasPhoneNumber - TargetPerson
    """
    telefone_limpo = normalizar_telefone(telefone_raw)
    
    if not telefone_limpo:
        return json.dumps({"erro": "Telefone inválido"})
    
    return json.dumps({
        "cypher": qt.BUSCAR_DONO_TELEFONE.strip(),
        "parameters": {"telefone": telefone_limpo},
        "explanation": f"Busca pessoa dona do telefone '{telefone_limpo}'",
        "notes": "Navega de PhoneNumber para TargetPerson via hasPhoneNumber"
    }, indent=2, ensure_ascii=False)


def buscar_por_placa(placa_raw: str) -> str:
    """
    Gera query para buscar veículo por placa.
    Normaliza placa (remove hífen, converte maiúsculas).
    """
    placa_limpa = normalizar_placa(placa_raw)
    
    if not placa_limpa:
        return json.dumps({"erro": "Placa inválida"})
    
    return json.dumps({
        "cypher": qt.BUSCAR_POR_PLACA.strip(),
        "parameters": {"placa": placa_limpa},
        "explanation": f"Busca veículo com placa '{placa_limpa}' (normalizado de '{placa_raw}')",
        "notes": "Placa normalizada: maiúsculas, sem hífen"
    }, indent=2, ensure_ascii=False)


def buscar_dono_veiculo(placa_raw: str) -> str:
    """
    Gera query para encontrar proprietário de veículo.
    Caminho: LicensePlate <- Vehicle <- ownsVehicle - TargetPerson
    """
    placa_limpa = normalizar_placa(placa_raw)
    
    if not placa_limpa:
        return json.dumps({"erro": "Placa inválida"})
    
    return json.dumps({
        "cypher": qt.BUSCAR_DONO_VEICULO_PLACA.strip(),
        "parameters": {"placa": placa_limpa},
        "explanation": f"Busca dono do veículo com placa '{placa_limpa}'",
        "notes": "Navega: LicensePlate -> Vehicle -> TargetPerson"
    }, indent=2, ensure_ascii=False)


def buscar_veiculos_pessoa(cpf_raw: str) -> str:
    """
    Gera query para listar veículos de uma pessoa (por CPF).
    """
    cpf_limpo = normalizar_cpf(cpf_raw)
    
    if not cpf_limpo:
        return json.dumps({"erro": "CPF inválido"})
    
    return json.dumps({
        "cypher": qt.BUSCAR_VEICULOS_PESSOA_CPF.strip(),
        "parameters": {"cpf": cpf_limpo},
        "explanation": f"Lista veículos da pessoa com CPF '{cpf_limpo}'",
        "notes": "Retorna pessoa, veículos e placas"
    }, indent=2, ensure_ascii=False)


def buscar_telefones_pessoa(cpf_raw: str) -> str:
    """
    Gera query para listar telefones de uma pessoa (por CPF).
    Corrige teste #9: "Listar números vinculados ao CPF"
    """
    cpf_limpo = normalizar_cpf(cpf_raw)
    
    if not cpf_limpo:
        return json.dumps({"erro": "CPF inválido"})
    
    return json.dumps({
        "cypher": qt.BUSCAR_TELEFONES_PESSOA_CPF.strip(),
        "parameters": {"cpf": cpf_limpo},
        "explanation": f"Lista telefones da pessoa com CPF '{cpf_limpo}'",
        "notes": "Retorna pessoa e telefones vinculados"
    }, indent=2, ensure_ascii=False)



def buscar_por_imei(imei_raw: str) -> str:
    """
    Gera query para buscar dispositivo por IMEI.
    """
    imei_limpo = normalizar_imei(imei_raw)
    
    if not imei_limpo or len(imei_limpo) != 15:
        return json.dumps({"erro": "IMEI inválido (deve ter 15 dígitos)"})
    
    return json.dumps({
        "cypher": qt.BUSCAR_POR_IMEI.strip(),
        "parameters": {"imei": imei_limpo},
        "explanation": f"Busca dispositivo com IMEI '{imei_limpo}'",
        "notes": "IMEI normalizado para apenas números"
    }, indent=2, ensure_ascii=False)


def buscar_caso(numero_raw: str) -> str:
    """
    Gera query para buscar caso por número.
    """
    numero_limpo = normalizar_numero_caso(numero_raw)
    
    if not numero_limpo:
        return json.dumps({"erro": "Número de caso inválido"})
    
    return json.dumps({
        "cypher": qt.BUSCAR_CASO_NUMERO.strip(),
        "parameters": {"numero": numero_limpo},
        "explanation": f"Busca caso com número '{numero_limpo}' (normalizado de '{numero_raw}')",
        "notes": "caseNumber é LIST, usa IN"
    }, indent=2, ensure_ascii=False)


def buscar_pessoa_nome(nome: str) -> str:
    """
    Gera query para buscar pessoa por nome completo.
    """
    if not nome or len(nome) < 3:
        return json.dumps({"erro": "Nome muito curto (mínimo 3 caracteres)"})
    
    return json.dumps({
        "cypher": qt.BUSCAR_POR_NOME_COMPLETO.strip(),
        "parameters": {"nome": nome.strip()},
        "explanation": f"Busca pessoa com nome '{nome}'",
        "notes": "personFullName é LIST"
    }, indent=2, ensure_ascii=False)


def buscar_mensagens_termo(termo: str) -> str:
    """
    Gera query para buscar mensagens WhatsApp contendo termo.
    """
    if not termo or len(termo) < 3:
        return json.dumps({"erro": "Termo muito curto (mínimo 3 caracteres)"})
    
    return json.dumps({
        "cypher": qt.BUSCAR_MENSAGENS_TERMO.strip(),
        "parameters": {"termo": termo.strip()},
        "explanation": f"Busca mensagens contendo texto '{termo}'",
        "notes": "messageBody é LIST, limitado a 100 resultados"
    }, indent=2, ensure_ascii=False)


def buscar_membros_organizacao(org_nome: str) -> str:
    """
    Gera query para listar membros de organização criminosa.
    """
    if not org_nome or len(org_nome) < 2:
        return json.dumps({"erro": "Nome de organização muito curto"})
    
    return json.dumps({
        "cypher": qt.BUSCAR_MEMBROS_ORGANIZACAO.strip(),
        "parameters": {"organizacao": org_nome.strip()},
        "explanation": f"Lista membros da organização '{org_nome}'",
        "notes": "Usa CONTAINS para busca parcial"
    }, indent=2, ensure_ascii=False)


def buscar_veiculos_por_telefone(telefone_raw: str) -> str:
    """
    Gera query multi-hop: telefone → pessoa → veículos.
    Corrige teste #30: "Carros de quem usa o telefone X"
    """
    telefone_limpo = normalizar_telefone(telefone_raw)
    
    if not telefone_limpo:
        return json.dumps({"erro": "Telefone inválido"})
    
    # Query multi-hop customizada
    cypher_query = """
MATCH (ph:PhoneNumber)
WHERE $telefone IN ph.phoneNumberValue
MATCH (t:TargetPerson)-[:hasPhoneNumber]->(ph)
MATCH (t)-[:ownsVehicle]->(v:Vehicle)
OPTIONAL MATCH (v)-[:hasLicensePlate]->(lp:LicensePlate)
RETURN t, ph, v, lp
    """.strip()
    
    return json.dumps({
        "cypher": cypher_query,
        "parameters": {"telefone": telefone_limpo},
        "explanation": f"Multi-hop: busca pessoa dona do telefone '{telefone_limpo}' e depois seus veículos",
        "notes": "Query de 2 saltos: PhoneNumber → TargetPerson → Vehicle"
    }, indent=2, ensure_ascii=False)


def buscar_telefones_por_placa(placa_raw: str) -> str:
    """
    Gera query multi-hop: placa → veículo → pessoa → telefones.
    Útil para: "Telefones de quem possui veículo placa X"
    """
    placa_limpa = normalizar_placa(placa_raw)
    
    if not placa_limpa:
        return json.dumps({"erro": "Placa inválida"})
    
    cypher_query = """
MATCH (lp:LicensePlate)
WHERE $placa IN lp.licensePlateNumber
MATCH (v:Vehicle)-[:hasLicensePlate]->(lp)
MATCH (t:TargetPerson)-[:ownsVehicle]->(v)
MATCH (t)-[:hasPhoneNumber]->(ph:PhoneNumber)
RETURN t, v, lp, ph
    """.strip()
    
    return json.dumps({
        "cypher": cypher_query,
        "parameters": {"placa": placa_limpa},
        "explanation": f"Multi-hop: busca dono do veículo placa '{placa_limpa}' e depois seus telefones",
        "notes": "Query de 3 saltos: LicensePlate → Vehicle → TargetPerson → PhoneNumber"
    }, indent=2, ensure_ascii=False)


def buscar_mensagens_por_cpf(cpf_raw: str) -> str:
    """
    Gera query multi-hop: cpf → pessoa → mensagens WhatsApp.
    Útil para: "Mensagens do investigado CPF X"
    """
    cpf_limpo = normalizar_cpf(cpf_raw)
    
    if not cpf_limpo:
        return json.dumps({"erro": "CPF inválido"})
    
    cypher_query = """
MATCH (t:TargetPerson)
WHERE $cpf IN t.cpf
MATCH (m:WhatsAppMessage)-[:sentBy]->(t)
RETURN t, m LIMIT 100
    """.strip()
    
    return json.dumps({
        "cypher": cypher_query,
        "parameters": {"cpf": cpf_limpo},
        "explanation": f"Multi-hop: busca pessoa com CPF '{cpf_limpo}' e depois suas mensagens WhatsApp",
        "notes": "Query de 2 saltos: TargetPerson → WhatsAppMessage. Limitado a 100 msgs."
    }, indent=2, ensure_ascii=False)


def buscar_acusacoes_por_telefone(telefone_raw: str) -> str:
    """
    Gera query multi-hop: telefone → pessoa → acusações.
    Útil para: "Crimes de quem usa telefone X"
    """
    telefone_limpo = normalizar_telefone(telefone_raw)
    
    if not telefone_limpo:
        return json.dumps({"erro": "Telefone inválido"})
    
    cypher_query = """
MATCH (ph:PhoneNumber)
WHERE $telefone IN ph.phoneNumberValue
MATCH (t:TargetPerson)-[:hasPhoneNumber]->(ph)
MATCH (a:Accusation)-[:hasAccusedTarget]->(t)
RETURN t, ph, a
    """.strip()
    
    return json.dumps({
        "cypher": cypher_query,
        "parameters": {"telefone": telefone_limpo},
        "explanation": f"Multi-hop: busca dono do telefone '{telefone_limpo}' e depois suas acusações",
        "notes": "Query de 3 saltos: PhoneNumber → TargetPerson → Accusation"
    }, indent=2, ensure_ascii=False)



def buscar_acusacoes_pessoa(cpf_raw: str) -> str:
    """
    Gera query para listar acusações de uma pessoa.
    """
    cpf_limpo = normalizar_cpf(cpf_raw)
    
    if not cpf_limpo:
        return json.dumps({"erro": "CPF inválido"})
    
    return json.dumps({
        "cypher": qt.BUSCAR_ACUSACOES_PESSOA.strip(),
        "parameters": {"cpf": cpf_limpo},
        "explanation": f"Lista acusações da pessoa com CPF '{cpf_limpo}'",
        "notes": "Navega: TargetPerson <- hasAccusedTarget - Accusation"
    }, indent=2, ensure_ascii=False)

