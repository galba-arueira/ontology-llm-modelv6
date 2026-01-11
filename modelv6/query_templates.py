"""
Templates de queries Cypher pré-validados para o grafo Neo4j investigativo.
Cada template usa parâmetros e respeita as propriedades LIST.
"""

# =============================================================================
# TEMPLATES PARA BUSCA POR PESSOA (TargetPerson)
# =============================================================================

BUSCAR_POR_CPF = """
MATCH (t:TargetPerson) 
WHERE $cpf IN t.cpf 
RETURN t
"""

BUSCAR_POR_NOME_COMPLETO = """
MATCH (t:TargetPerson) 
WHERE $nome IN t.personFullName 
RETURN t
"""

BUSCAR_POR_NOME_PARCIAL = """
MATCH (t:TargetPerson) 
WHERE ANY(nome IN t.name WHERE nome CONTAINS $termo) 
RETURN t
"""

BUSCAR_POR_VULGO = """
MATCH (t:TargetPerson) 
WHERE t.localName CONTAINS $vulgo 
RETURN t
"""

# =============================================================================
# TEMPLATES PARA TELEFONE (PhoneNumber)
# =============================================================================

BUSCAR_POR_TELEFONE = """
MATCH (ph:PhoneNumber) 
WHERE $telefone IN ph.phoneNumberValue 
RETURN ph
"""

BUSCAR_DONO_TELEFONE = """
MATCH (ph:PhoneNumber) 
WHERE $telefone IN ph.phoneNumberValue 
MATCH (t:TargetPerson)-[:hasPhoneNumber]->(ph) 
RETURN t, ph
"""

BUSCAR_TELEFONES_PESSOA_CPF = """
MATCH (t:TargetPerson) 
WHERE $cpf IN t.cpf 
MATCH (t)-[:hasPhoneNumber]->(ph:PhoneNumber) 
RETURN t, ph
"""

BUSCAR_TELEFONES_PESSOA_NOME = """
MATCH (t:TargetPerson) 
WHERE $nome IN t.personFullName 
MATCH (t)-[:hasPhoneNumber]->(ph:PhoneNumber) 
RETURN t, ph
"""

# =============================================================================
# TEMPLATES PARA VEÍCULOS (Vehicle, LicensePlate)
# =============================================================================

BUSCAR_POR_PLACA = """
MATCH (lp:LicensePlate) 
WHERE $placa IN lp.licensePlateNumber 
MATCH (v:Vehicle)-[:hasLicensePlate]->(lp) 
RETURN v, lp
"""

BUSCAR_DONO_VEICULO_PLACA = """
MATCH (lp:LicensePlate) 
WHERE $placa IN lp.licensePlateNumber 
MATCH (v:Vehicle)-[:hasLicensePlate]->(lp) 
MATCH (t:TargetPerson)-[:ownsVehicle]->(v) 
RETURN t, v, lp
"""

BUSCAR_VEICULOS_PESSOA_CPF = """
MATCH (t:TargetPerson) 
WHERE $cpf IN t.cpf 
MATCH (t)-[:ownsVehicle]->(v:Vehicle) 
OPTIONAL MATCH (v)-[:hasLicensePlate]->(lp:LicensePlate) 
RETURN t, v, lp
"""

BUSCAR_POR_RENAVAM = """
MATCH (reg:VehicleRegistration) 
WHERE $renavam IN reg.renavam 
MATCH (v:Vehicle)-[:hasVehicleRegistration]->(reg) 
RETURN v, reg
"""

BUSCAR_POR_CHASSI = """
MATCH (v:Vehicle) 
WHERE ANY(chassi IN v.chassisNumber WHERE chassi CONTAINS $chassi) 
RETURN v
"""

# =============================================================================
# TEMPLATES PARA CASOS (Case)
# =============================================================================

BUSCAR_CASO_NUMERO = """
MATCH (c:Case) 
WHERE $numero IN c.caseNumber 
RETURN c
"""

BUSCAR_CASO_NOME = """
MATCH (c:Case) 
WHERE ANY(nome IN c.caseName WHERE nome CONTAINS $nome) 
RETURN c
"""

BUSCAR_CASOS_STATUS = """
MATCH (c:Case) 
WHERE $status IN c.caseStatus 
RETURN c
"""

BUSCAR_ALVOS_CASO = """
MATCH (c:Case) 
WHERE $numero IN c.caseNumber 
MATCH (c)-[:hasPrimaryTarget|hasSuspectTarget|hasVictimTarget]->(t:TargetPerson) 
RETURN c, t
"""

# =============================================================================
# TEMPLATES PARA DISPOSITIVOS (Device)
# =============================================================================

BUSCAR_POR_IMEI = """
MATCH (d:Device) 
WHERE $imei IN d.deviceIMEI 
RETURN d
"""

BUSCAR_DONO_DISPOSITIVO = """
MATCH (d:Device) 
WHERE $imei IN d.deviceIMEI 
MATCH (t:TargetPerson)-[:usesDevice]->(d) 
RETURN t, d
"""

BUSCAR_DISPOSITIVOS_PESSOA = """
MATCH (t:TargetPerson) 
WHERE $cpf IN t.cpf 
MATCH (t)-[:usesDevice]->(d:Device) 
RETURN t, d
"""

# =============================================================================
# TEMPLATES PARA WHATSAPP (Chat, Message)
# =============================================================================

BUSCAR_MENSAGENS_TERMO = """
MATCH (m:WhatsAppMessage) 
WHERE ANY(body IN m.messageBody WHERE body CONTAINS $termo) 
RETURN m LIMIT 100
"""

BUSCAR_MENSAGENS_REMETENTE = """
MATCH (t:TargetPerson) 
WHERE $nome IN t.personFullName 
MATCH (t)-[:sentBy]-(m:WhatsAppMessage) 
RETURN t, m LIMIT 100
"""

BUSCAR_MENSAGENS_TELEFONE = """
MATCH (ph:PhoneNumber) 
WHERE $telefone IN ph.phoneNumberValue 
MATCH (t:TargetPerson)-[:hasPhoneNumber]->(ph) 
MATCH (m:WhatsAppMessage)-[:sentBy]->(t) 
RETURN t, ph, m LIMIT 100
"""

BUSCAR_CHAT_NOME = """
MATCH (chat:WhatsAppChat) 
WHERE chat.localName CONTAINS $nome 
RETURN chat
"""

BUSCAR_PARTICIPANTES_CHAT = """
MATCH (chat:WhatsAppChat) 
WHERE chat.localName CONTAINS $nome 
MATCH (chat)-[:hasParticipant]->(t:TargetPerson) 
RETURN chat, t
"""

# =============================================================================
# TEMPLATES PARA ACUSAÇÕES E PRISÕES
# =============================================================================

BUSCAR_ACUSACOES_PESSOA = """
MATCH (t:TargetPerson) 
WHERE $cpf IN t.cpf 
MATCH (a:Accusation)-[:hasAccusedTarget]->(t) 
RETURN t, a
"""

BUSCAR_POR_TIPO_CRIME = """
MATCH (a:Accusation) 
WHERE ANY(desc IN a.accusationDescription WHERE desc CONTAINS $crime) 
MATCH (a)-[:hasAccusedTarget]->(t:TargetPerson) 
RETURN a, t
"""

BUSCAR_PRISOES_LOCAL = """
MATCH (loc:Location) 
WHERE loc.localName CONTAINS $local 
MATCH (ar:Arrest)-[:arrestLocation]->(loc) 
MATCH (ar)-[:arrestedTarget]->(t:TargetPerson) 
RETURN ar, loc, t
"""

# =============================================================================
# TEMPLATES PARA ORGANIZAÇÃO CRIMINOSA
# =============================================================================

BUSCAR_MEMBROS_ORGANIZACAO = """
MATCH (co:CriminalOrganization) 
WHERE co.localName CONTAINS $organizacao 
MATCH (t:TargetPerson)-[:memberOfOrganization]->(co) 
RETURN co, t
"""

# =============================================================================
# TEMPLATES COMPLEXOS (MULTI-HOP)
# =============================================================================

BUSCAR_VEICULOS_CHAT_PARTICIPANTES = """
MATCH (chat:WhatsAppChat) 
WHERE chat.localName CONTAINS $chat_nome 
MATCH (chat)-[:hasParticipant]->(t:TargetPerson) 
MATCH (t)-[:ownsVehicle]->(v:Vehicle) 
OPTIONAL MATCH (v)-[:hasLicensePlate]->(lp:LicensePlate) 
RETURN chat, t, v, lp
"""

BUSCAR_MENSAGENS_ALVOS_CASO = """
MATCH (c:Case) 
WHERE $numero IN c.caseNumber 
MATCH (c)-[:hasPrimaryTarget]->(t:TargetPerson) 
MATCH (t)-[:hasPhoneNumber]->(ph:PhoneNumber) 
MATCH (m:WhatsAppMessage)-[:sentBy]->(t) 
RETURN c, t, ph, m LIMIT 100
"""

BUSCAR_REDE_CONTATOS_CPF = """
MATCH (t1:TargetPerson) 
WHERE $cpf IN t1.cpf 
MATCH (t1)-[:hasPhoneNumber]->(ph:PhoneNumber) 
MATCH (m:WhatsAppMessage)-[:sentBy]->(t1) 
MATCH (m)-[:sentTo]->(t2:TargetPerson) 
RETURN t1, ph, m, t2 LIMIT 50
"""
