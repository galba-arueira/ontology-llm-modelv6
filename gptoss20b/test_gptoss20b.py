#!/usr/bin/env python3
"""
Test Script para GPT-OSS-20B gerando Cypher para o grafo Neo4j

- Usa o modelo local em ~/models/gpt-oss-20b (CPU-only).
- Lê o esquema APOC de um arquivo JSON (neo4j_schema_apoc.json).
- Para cada caso de teste:
    - monta um prompt (system + user),
    - chama o modelo,
    - valida se a resposta contém certos trechos esperados de Cypher.
"""

import argparse
import json
import os
import sys
from textwrap import dedent
import re

import torch
from transformers import pipeline

# Ajuste se o modelo estiver em outra pasta
MODEL_PATH = os.path.expanduser("~/models/gpt-oss-20b")
DEFAULT_LOG_FILE = os.path.join(os.path.dirname(__file__), "test_gptoss20b.log")


class Tee:
    """Duplica writes para stdout e para arquivo de log."""

    def __init__(self, *streams):
        self.streams = streams
        self.encoding = "utf-8"

    def write(self, data):
        for stream in self.streams:
            stream.write(data)
            stream.flush()

    def flush(self):
        for stream in self.streams:
            stream.flush()

def build_system_prompt() -> str:
    base = dedent(
        """
       Você é um assistente especialista em Neo4j e Cypher, configurado para trabalhar em um grafo investigativo forense.

SEU OBJETIVO:
Gerar uma query Cypher correta e otimizada baseada no ESQUEMA fornecido, retornando APENAS um JSON estruturado.

----------------------------------------------------------------------
REGRAS DE OURO (LEIA COM ATENÇÃO):

1. **NORMALIZAÇÃO DE DADOS (CRÍTICO):**
   - Antes de criar os parâmetros, você DEVE limpar os dados de entrada.
   - CPF: Remova pontos e traços. Ex: "123.456.789-00" -> "12345678900"
   - Telefone: Remova parênteses, traços e espaços. Mantenha DDI/DDD. Ex: "(11) 99988-7766" -> "11999887766"
   - Placa: Remova hífens. Ex: "ABC-1D23" -> "ABC1D23"
   - IMEI: Apenas números.
   - Caso/Processo: Apenas números e caracteres alfanuméricos limpos.

2. **PROPRIEDADES DO TIPO LISTA:**
   - O esquema mostra que muitas propriedades (ex: `cpf`, `caseNumber`, `phoneNumberValue`) são do tipo `LIST`.
   - NUNCA use igualdade direta (`n.prop = $param`).
   - USE SEMPRE: `WHERE $param IN n.prop` ou `WHERE any(x IN n.prop WHERE x = $param)`.

3. **SEM ALUCINAÇÕES:**
   - Use APENAS os Labels e Relacionamentos do esquema (ex: use :TargetPerson, não :Person).
   - Respeite a direção das setas (ex: `(:TargetPerson)-[:hasPhoneNumber]->(:PhoneNumber)`).

4. **FORMATO DE SAÍDA:**
   - Responda APENAS com o JSON. Sem texto introdutório, sem "analysis", sem markdown.

----------------------------------------------------------------------
EXEMPLOS DE APRENDIZADO (FEW-SHOT):

<Exemplo 1>
Pergunta: "Buscar pessoa com CPF 111.222.333-44"
Raciocínio: O CPF deve ser limpo. A propriedade cpf é uma LISTA.
Resposta JSON:
{
  "cypher": "MATCH (t:TargetPerson) WHERE $cpf IN t.cpf RETURN t",
  "parameters": { "cpf": "11122233344" },
  "explanation": "Busca TargetPerson onde a lista 'cpf' contém o valor normalizado.",
  "notes": ""
}

<Exemplo 2>
Pergunta: "Quem é o dono do carro de placa ABC-1234?"
Raciocínio: Placa deve ser limpa (ABC1234). Caminho: TargetPerson -> ownsVehicle -> Vehicle -> LicensePlate.
Resposta JSON:
{
  "cypher": "MATCH (lp:LicensePlate) WHERE $plate IN lp.licensePlateNumber MATCH (v:Vehicle)-[:hasLicensePlate]->(lp) MATCH (t:TargetPerson)-[:ownsVehicle]->(v) RETURN t, v, lp",
  "parameters": { "plate": "ABC1234" },
  "explanation": "Busca o dono navegando da Placa para o Veículo e então para a Pessoa.",
  "notes": ""
}
----------------------------------------------------------------------
ESQUEMA DO BANCO NEO4J (DOMÍNIO INVESTIGATIVO)
----------------------------------------------------------------------

NODES PRINCIPAIS:

1) Case
    - Propriedades relevantes:
        - caseNumber (LIST, STRING, indexado, único) → identificador do caso
        - caseStatus (LIST)
        - caseName (LIST)
        - uri (STRING, única em Resource)
    - Relacionamentos de saída:
        - (c:Case)-[:hasPrimaryTarget]->(t:TargetPerson)
        - (c)-[:hasSuspectTarget]->(t:TargetPerson)
        - (c)-[:hasVictimTarget]->(t:TargetPerson)
        - (c)-[:hasWitnessTarget]->(t:TargetPerson)
        - (c)-[:hasEvidence]->(e:EvidenceItem OR d:DigitalEvidence)
        - (c)-[:hasAccusation]->(a:Accusation)
        - (c)-[:hasArrest]->(ar:Arrest)
        - (c)-[:handledByUnit]->(u:Unit)
    - Relacionamento de entrada:
        - (t:TargetPerson)-[:isTargetOf]->(c:Case)

2) TargetPerson
    - Propriedades relevantes:
        - cpf (LIST) → CPF do alvo
        - personFullName (LIST)
        - name (LIST)
        - localName (STRING)
        - uri (STRING)
    - Relacionamentos de saída:
        - (t:TargetPerson)-[:usesDevice]->(d:Device)
        - (t)-[:hasPhoneNumber]->(ph:PhoneNumber)
        - (t)-[:ownsVehicle]->(v:Vehicle)
        - (t)-[:memberOfOrganization]->(co:CriminalOrganization)
        - (t)-[:isTargetOf]->(c:Case)
    - Relacionamentos de entrada:
        - (c:Case)-[:hasPrimaryTarget|hasSuspectTarget|hasVictimTarget|hasWitnessTarget]->(t)
        - (a:Accusation)-[:hasAccusedTarget]->(t)
        - (ar:Arrest)-[:arrestedTarget]->(t)
        - (m:WhatsAppMessage)-[:sentBy]->(t)
        - (m:WhatsAppMessage)-[:sentTo]->(t)
        - (chat:WhatsAppChat)-[:hasParticipant]->(t)
        - (img:FaceImage)-[:depictsPerson]->(t)

3) PhoneNumber
    - Labels: :PhoneNumber, :Resource
    - Propriedades:
        - phoneNumberValue (LIST, STRING, indexado, único) → número de telefone
        - localName (STRING)
        - uri (STRING)
    - Relacionamentos:
        - (t:TargetPerson)-[:hasPhoneNumber]->(ph:PhoneNumber)

4) WhatsAppChat
    - Propriedades:
        - localName (STRING)
        - uri (STRING)
    - Relacionamentos:
        - (uf:UFDRExtraction)-[:hasChat]->(chat:WhatsAppChat)
        - (chat)-[:hasMessage]->(m:WhatsAppMessage)
        - (chat)-[:hasParticipant]->(t:TargetPerson)
        - (m:WhatsAppMessage)-[:belongsToChat]->(chat)

5) WhatsAppMessage
    - Propriedades:
        - messageBody (LIST) → texto da mensagem
        - messageTimestamp (LIST) → data/hora
        - localName (STRING)
        - uri (STRING)
    - Relacionamentos:
        - (chat:WhatsAppChat)-[:hasMessage]->(m:WhatsAppMessage)
        - (m)-[:belongsToChat]->(chat:WhatsAppChat)
        - (m)-[:sentBy]->(t:TargetPerson)
        - (m)-[:sentTo]->(t:TargetPerson)

6) Device
    - Propriedades:
        - deviceModel (LIST)
        - deviceIMEI (LIST)
        - localName (STRING)
        - uri (STRING)
    - Relacionamentos:
        - (t:TargetPerson)-[:usesDevice]->(d:Device)
        - (uf:UFDRExtraction)-[:wasExtractedFromDevice]->(d:Device)

7) UFDRExtraction
    - Propriedades:
        - localName (STRING)
        - uri (STRING)
    - Relacionamentos:
        - (uf:UFDRExtraction)-[:hasChat]->(chat:WhatsAppChat)
        - (uf)-[:wasExtractedFromDevice]->(d:Device)
        - (de:DigitalEvidence)-[:belongsToExtraction]->(uf:UFDRExtraction)

8) DigitalEvidence
    - Propriedades:
        - localName (STRING)
        - uri (STRING)
    - Relacionamentos:
        - (c:Case)-[:hasEvidence]->(de:DigitalEvidence)
        - (de)-[:belongsToExtraction]->(uf:UFDRExtraction)

9) EvidenceItem
    - Propriedades:
        - evidenceDescription (LIST)
        - localName (STRING)
        - uri (STRING)
    - Relacionamentos:
        - (c:Case)-[:hasEvidence]->(e:EvidenceItem)
        - (a:Accusation)-[:hasAccusationEvidence]->(e:EvidenceItem)
        - (e)-[:hasFile]->(reg:VehicleRegistration OR img:ImageFile)
        - (e)-[:hasFaceTemplate]->(ft:FaceBiometricTemplate)
        - (e)-[:hasFaceImage]->(fi:FaceImage)

10) Vehicle
    - Propriedades:
        - vehicleBrand (LIST)
        - vehicleModel (LIST)
        - vehicleYear (LIST)
        - chassisNumber (LIST)
        - localName (STRING)
        - uri (STRING)
    - Relacionamentos:
        - (t:TargetPerson)-[:ownsVehicle]->(v:Vehicle)
        - (v)-[:hasVehicleRegistration]->(reg:VehicleRegistration)
        - (reg:VehicleRegistration)-[:isRegistrationOf]->(v:Vehicle)
        - (v)-[:hasLicensePlate]->(lp:LicensePlate)
        - (lp:LicensePlate)-[:isLicensePlateOf]->(v:Vehicle)
        - (mv:VehicleMovement)-[:isMovementOf]->(v:Vehicle)

11) VehicleRegistration
    - Propriedades:
        - renavam (LIST)
        - localName (STRING)
        - uri (STRING)
    - Relacionamentos:
        - (v:Vehicle)-[:hasVehicleRegistration]->(reg:VehicleRegistration)
        - (reg)-[:isRegistrationOf]->(v:Vehicle)
        - (e:EvidenceItem)-[:hasFile]->(reg:VehicleRegistration)

12) LicensePlate
    - Propriedades:
        - licensePlateNumber (LIST)
        - localName (STRING)
        - uri (STRING)
    - Relacionamentos:
        - (v:Vehicle)-[:hasLicensePlate]->(lp:LicensePlate)
        - (lp)-[:isLicensePlateOf]->(v:Vehicle)

13) VehicleMovement
    - Propriedades:
        - movementTimestamp (LIST)
        - localName (STRING)
        - uri (STRING)
    - Relacionamentos:
        - (mv:VehicleMovement)-[:movementAtLocation]->(loc:Location)
        - (mv)-[:isMovementOf]->(v:Vehicle)

14) Location
    - Propriedades:
        - localName (STRING)
        - uri (STRING)
    - Relacionamentos:
        - (ar:Arrest)-[:arrestLocation]->(loc:Location)
        - (mv:VehicleMovement)-[:movementAtLocation]->(loc:Location)

15) Arrest
    - Propriedades:
        - arrestTimestamp (LIST)
        - localName (STRING)
        - uri (STRING)
    - Relacionamentos:
        - (c:Case)-[:hasArrest]->(ar:Arrest)
        - (ar)-[:arrestLocation]->(loc:Location)
        - (ar)-[:arrestRelatesToAccusation]->(a:Accusation)
        - (ar)-[:arrestedTarget]->(t:TargetPerson)

16) Accusation
    - Propriedades:
        - accusationDescription (LIST)
        - accusationStatus (LIST)
        - localName (STRING)
        - uri (STRING)
    - Relacionamentos:
        - (c:Case)-[:hasAccusation]->(a:Accusation)
        - (a)-[:hasAccusedTarget]->(t:TargetPerson)
        - (a)-[:hasOffenseType]->(ot:OffenseType)
        - (a)-[:hasLegalArticle]->(la:LegalArticle)
        - (a)-[:hasAccusationEvidence]->(e:EvidenceItem)
        - (ar:Arrest)-[:arrestRelatesToAccusation]->(a)

17) OffenseType
    - Propriedades:
        - offenseCode (LIST)
        - localName (STRING)
        - uri (STRING)
    - Relacionamentos:
        - (a:Accusation)-[:hasOffenseType]->(ot:OffenseType)

18) LegalArticle
    - Propriedades:
        - articleNumber (LIST)
        - lawName (LIST)
        - localName (STRING)
        - uri (STRING)
    - Relacionamentos:
        - (a:Accusation)-[:hasLegalArticle]->(la:LegalArticle)

19) Unit
    - Propriedades:
        - localName (STRING)
        - uri (STRING)
    - Relacionamentos:
        - (c:Case)-[:handledByUnit]->(u:Unit)

20) CriminalOrganization
    - Propriedades:
        - localName (STRING)
        - uri (STRING)
    - Relacionamentos:
        - (t:TargetPerson)-[:memberOfOrganization]->(co:CriminalOrganization)

21) FaceImage
    - Propriedades:
        - filePath (LIST)
        - fileMimeType (LIST)
        - localName (STRING)
        - uri (STRING)
    - Relacionamentos:
        - (e:EvidenceItem)-[:hasFaceImage]->(fi:FaceImage)
        - (fi)-[:depictsPerson]->(t:TargetPerson)

22) FaceBiometricTemplate
    - Propriedades:
        - biometricTemplateData (LIST)
        - biometricTemplateType (LIST)
        - localName (STRING)
        - uri (STRING)
    - Relacionamentos:
        - (e:EvidenceItem)-[:hasFaceTemplate]->(ft:FaceBiometricTemplate)

23) ImageFile
    - Propriedades:
        - filePath (LIST)
        - fileMimeType (LIST)
        - localName (STRING)
        - uri (STRING)
    - Relacionamentos:
        - (e:EvidenceItem)-[:hasFile]->(img:ImageFile)

24) Resource
    - Label genérico de supertipo, presente em muitos nós.
    - Propriedades diversas (uri única, cpf, caseNumber, phoneNumberValue, etc.), mas PREFIRA usar o label específico quando existir (Case, TargetPerson, PhoneNumber, etc.).

OUTROS NODES DE METADADOS:
- Class, ObjectProperty, DatatypeProperty, FunctionalProperty, SymmetricProperty, Restriction, AnnotationProperty, Ontology, NamedIndividual, _GraphConfig, _NsPrefDef.
- Esses representam metainformação da ontologia e só devem ser usados quando a pergunta for claramente sobre o modelo conceitual/ontológico.

----------------------------------------------------------------------
FORMATO DE RESPOSTA (OBRIGATÓRIO)
----------------------------------------------------------------------

Para cada pergunta que eu fizer, responda APENAS com um JSON no seguinte formato:

{
    "cypher": "<query principal em Cypher, usando parâmetros>",
    "parameters": {
    "nomeParametro1": "descrição do que representa e tipo esperado (ex: cpf da pessoa, STRING)",
    "nomeParametro2": "..."
    },
    "explanation": "explicação curta em português, dizendo o que a query faz e por que é compatível com o esquema acima.",
    "notes": "opcional: observações adicionais, limitações, suposições; use string vazia se não houver nada relevante."
}

Restrições:
- NÃO inclua comentários no JSON.
- NÃO use blocos de código markdown (sem ```).
- NÃO retorne nada fora do JSON.

A partir de agora, considere que toda pergunta se refere a esse grafo Neo4j, e responda sempre com um único JSON no formato especificado.
        """
    ).strip()

    return base 


# ---------------------------------------------------------------------------
# Casos de teste (exemplos iniciais – ajuste/expanda como quiser)
# Cada teste define:
#   - query: pergunta em linguagem natural
#   - expected_substrings: lista de pedaços de Cypher que DEVEM aparecer
# ---------------------------------------------------------------------------

TEST_CASES = [
    # --- GRUPO 1: PESSOAS (TargetPerson) ---
    {
        "description": "Busca exata por CPF formatado",
        "query": "Buscar pessoa com CPF 123.456.789-00",
        "expected_substrings": ["TargetPerson", "cpf", "12345678900"]
    },
    {
        "description": "Busca por CPF sem formatação",
        "query": "Quem é o dono do CPF 12345678900?",
        "expected_substrings": ["TargetPerson", "cpf", "12345678900"]
    },
    {
        "description": "Busca por nome completo exato",
        "query": "Localizar o alvo Carlos Eduardo Silva",
        "expected_substrings": ["TargetPerson", "personFullName", "Carlos Eduardo Silva"]
    },
    {
        "description": "Busca por primeiro nome (partial match)",
        "query": "Buscar investigado chamado 'Rogério'",
        "expected_substrings": ["TargetPerson", "name", "Rogério"]
    },
    {
        "description": "Busca por vulgo/apelido (localName)",
        "query": "Encontrar o suspeito vulgo 'Baixinho'",
        "expected_substrings": ["TargetPerson", "localName", "Baixinho"]
    },
    {
        "description": "Variação de frase: Detalhes do CPF",
        "query": "Me dê os detalhes do indivíduo 987.654.321-11",
        "expected_substrings": ["TargetPerson", "cpf", "98765432111"]
    },
    {
        "description": "Variação de frase: Puxar capivara",
        "query": "Puxar a ficha do cpf 11122233344",
        "expected_substrings": ["TargetPerson", "cpf", "11122233344"]
    },
    {
        "description": "Busca por múltiplos CPFs (intento singular)",
        "query": "Verificar se o CPF 000.111.222-33 existe",
        "expected_substrings": ["TargetPerson", "cpf", "00011122233"]
    },

    # --- GRUPO 2: TELEFONES (PhoneNumber) ---
    {
        "description": "Busca por telefone celular com DDD e traço",
        "query": "Telefone (11) 98888-7777",
        "expected_substrings": ["PhoneNumber", "phoneNumberValue", "11988887777"]
    },
    {
        "description": "Busca por telefone fixo",
        "query": "Localizar fixo (21) 2233-4455",
        "expected_substrings": ["PhoneNumber", "phoneNumberValue", "2122334455"]
    },
    {
        "description": "Busca por telefone formato internacional",
        "query": "Buscar número +55 11 91234-5678",
        "expected_substrings": ["PhoneNumber", "phoneNumberValue", "5511912345678"]
    },
    {
        "description": "Busca por telefone tudo junto",
        "query": "Dono do número 21999998888",
        "expected_substrings": ["PhoneNumber", "phoneNumberValue", "21999998888"]
    },
    {
        "description": "Busca reversa: Dono do telefone",
        "query": "Quem usa o celular (31) 97777-6666?",
        "expected_substrings": ["TargetPerson", "hasPhoneNumber", "31977776666"]
    },
    {
        "description": "Busca reversa: Telefones de uma pessoa",
        "query": "Quais os telefones do alvo João da Silva?",
        "expected_substrings": ["TargetPerson", "hasPhoneNumber", "personFullName", "João da Silva"]
    },
    {
        "description": "Busca reversa: Telefones de um CPF",
        "query": "Listar números vinculados ao CPF 123.123.123-12",
        "expected_substrings": ["TargetPerson", "hasPhoneNumber", "cpf", "12312312312"]
    },

    # --- GRUPO 3: CASOS (Case) ---
    {
        "description": "Busca de caso por número simples",
        "query": "Buscar caso 155",
        "expected_substrings": ["Case", "caseNumber", "155"]
    },
    {
        "description": "Busca de caso por número formatado",
        "query": "Encontrar inquérito 2023.001.12345",
        "expected_substrings": ["Case", "caseNumber", "202300112345"]
    },
    {
        "description": "Busca de caso por nome/operação",
        "query": "Operação Lava Jato",
        "expected_substrings": ["Case", "caseName", "Lava Jato"]
    },
    {
        "description": "Busca de caso por status",
        "query": "Listar casos com status 'Arquivado'",
        "expected_substrings": ["Case", "caseStatus", "Arquivado"]
    },
    {
        "description": "Variação de frase: Procedimento",
        "query": "Detalhes do procedimento 5555",
        "expected_substrings": ["Case", "caseNumber", "5555"]
    },
    {
        "description": "Variação de frase: Investigação",
        "query": "Abrir investigação número 888",
        "expected_substrings": ["Case", "caseNumber", "888"]
    },
    {
        "description": "Casos de uma unidade específica",
        "query": "Casos da delegacia '1ª DP'",
        "expected_substrings": ["Case", "handledByUnit", "Unit", "1ª DP"]
    },

    # --- GRUPO 4: VEÍCULOS (Vehicle, LicensePlate, Registration) ---
    {
        "description": "Busca por placa antiga (hífen)",
        "query": "Carro placa ABC-1234",
        "expected_substrings": ["LicensePlate", "licensePlateNumber", "ABC1234"]
    },
    {
        "description": "Busca por placa Mercosul",
        "query": "Veículo placa BRA2E19",
        "expected_substrings": ["LicensePlate", "licensePlateNumber", "BRA2E19"]
    },
    {
        "description": "Busca por RENAVAM",
        "query": "Consultar RENAVAM 12345678901",
        "expected_substrings": ["VehicleRegistration", "renavam", "12345678901"]
    },
    {
        "description": "Busca por Chassi",
        "query": "Localizar chassi 9BWZZZ...",
        "expected_substrings": ["Vehicle", "chassisNumber", "9BWZZZ"]
    },
    {
        "description": "Busca por Modelo de carro",
        "query": "Buscar todos os Honda Civic",
        "expected_substrings": ["Vehicle", "vehicleModel", "Honda Civic"]
    },
    {
        "description": "Busca por Marca",
        "query": "Listar veículos da marca Fiat",
        "expected_substrings": ["Vehicle", "vehicleBrand", "Fiat"]
    },
    {
        "description": "Busca por Ano",
        "query": "Carros do ano 2018",
        "expected_substrings": ["Vehicle", "vehicleYear", "2018"]
    },
    {
        "description": "Dono de um veículo (via placa)",
        "query": "Proprietário do carro placa XYZ-9988",
        "expected_substrings": ["TargetPerson", "ownsVehicle", "LicensePlate", "XYZ9988"]
    },
    {
        "description": "Veículos de um alvo (via CPF)",
        "query": "Quais carros o CPF 111.111.111-11 possui?",
        "expected_substrings": ["TargetPerson", "ownsVehicle", "cpf", "11111111111"]
    },
    {
        "description": "Histórico de movimento de veículo",
        "query": "Onde o carro placa ABC-1234 passou?",
        "expected_substrings": ["VehicleMovement", "isMovementOf", "LicensePlate", "ABC1234"]
    },

    # --- GRUPO 5: DISPOSITIVOS E EXTRAÇÃO (Device, UFDRExtraction) ---
    {
        "description": "Busca por IMEI",
        "query": "Rastrear IMEI 123456789012345",
        "expected_substrings": ["Device", "deviceIMEI", "123456789012345"]
    },
    {
        "description": "Busca por Modelo de Celular",
        "query": "Quem usa iPhone 13?",
        "expected_substrings": ["TargetPerson", "usesDevice", "deviceModel", "iPhone 13"]
    },
    {
        "description": "Extração UFDR de um dispositivo",
        "query": "Relatório de extração do dispositivo IMEI 111222333444555",
        "expected_substrings": ["UFDRExtraction", "wasExtractedFromDevice", "deviceIMEI", "111222333444555"]
    },
    {
        "description": "Dispositivos de um alvo",
        "query": "Celulares apreendidos do alvo João",
        "expected_substrings": ["TargetPerson", "usesDevice", "name", "João"]
    },

    # --- GRUPO 6: WHATSAPP (Chat, Message) ---
    {
        "description": "Mensagens de um remetente (nome)",
        "query": "Mensagens enviadas por Maria",
        "expected_substrings": ["WhatsAppMessage", "sentBy", "TargetPerson", "name", "Maria"]
    },
    {
        "description": "Mensagens contendo termo",
        "query": "Buscar mensagens com o texto 'droga'",
        "expected_substrings": ["WhatsAppMessage", "messageBody", "droga"]
    },
    {
        "description": "Mensagens em uma data específica",
        "query": "Conversas do dia 2023-01-01",
        "expected_substrings": ["WhatsAppMessage", "messageTimestamp", "2023-01-01"]
    },
    {
        "description": "Participantes de um chat",
        "query": "Quem está no grupo de WhatsApp 'Familia'?",
        "expected_substrings": ["WhatsAppChat", "hasParticipant", "localName", "Familia"]
    },
    {
        "description": "Mensagens entre duas pessoas (lógica complexa)",
        "query": "Conversas entre João e Pedro",
        "expected_substrings": ["WhatsAppMessage", "sentBy", "sentTo", "João", "Pedro"]
    },
    {
        "description": "Chats extraídos de um dispositivo",
        "query": "Chats do IMEI 999888777666555",
        "expected_substrings": ["UFDRExtraction", "wasExtractedFromDevice", "hasChat", "999888777666555"]
    },

    # --- GRUPO 7: JURÍDICO E POLICIAL (Arrest, Accusation, Offense) ---
    {
        "description": "Busca por acusação",
        "query": "Quem é acusado de Homicídio?",
        "expected_substrings": ["Accusation", "accusationDescription", "Homicídio", "hasAccusedTarget"]
    },
    {
        "description": "Busca por artigo legal",
        "query": "Crimes do artigo 157",
        "expected_substrings": ["LegalArticle", "articleNumber", "157", "hasLegalArticle"]
    },
    {
        "description": "Prisões em uma data",
        "query": "Prisões ocorridas em 2023-12-25",
        "expected_substrings": ["Arrest", "arrestTimestamp", "2023-12-25"]
    },
    {
        "description": "Local de prisão",
        "query": "Quem foi preso em 'Copacabana'?",
        "expected_substrings": ["Arrest", "arrestLocation", "Location", "Copacabana"]
    },
    {
        "description": "Acusações de um alvo",
        "query": "Quais as acusações contra o CPF 123.456.789-00?",
        "expected_substrings": ["Accusation", "hasAccusedTarget", "cpf", "12345678900"]
    },
    {
        "description": "Tipo de ofensa",
        "query": "Casos de tráfico de entorpecentes",
        "expected_substrings": ["OffenseType", "localName", "tráfico"]
    },

    # --- GRUPO 8: EVIDÊNCIAS (EvidenceItem, DigitalEvidence, Images) ---
    {
        "description": "Evidências de um caso",
        "query": "Mostrar evidências do caso 1001",
        "expected_substrings": ["Case", "hasEvidence", "caseNumber", "1001"]
    },
    {
        "description": "Descrição de evidência",
        "query": "Buscar evidência 'faca ensanguentada'",
        "expected_substrings": ["EvidenceItem", "evidenceDescription", "faca ensanguentada"]
    },
    {
        "description": "Fotos de um suspeito",
        "query": "Fotos do alvo Marcos",
        "expected_substrings": ["FaceImage", "depictsPerson", "name", "Marcos"]
    },
    {
        "description": "Arquivo de imagem específico",
        "query": "Localizar arquivo 'foto1.jpg'",
        "expected_substrings": ["ImageFile", "filePath", "foto1.jpg"]
    },
    {
        "description": "Template biométrico",
        "query": "Biometria facial do caso 50",
        "expected_substrings": ["FaceBiometricTemplate", "hasEvidence", "caseNumber", "50"]
    },

    # --- GRUPO 9: ORGANIZAÇÕES E UNIDADES ---
    {
        "description": "Membros de organização criminosa",
        "query": "Integrantes do PCC",
        "expected_substrings": ["TargetPerson", "memberOfOrganization", "CriminalOrganization", "PCC"]
    },
    {
        "description": "Unidade Policial responsável",
        "query": "Quem cuida do caso 999?",
        "expected_substrings": ["Unit", "handledByUnit", "caseNumber", "999"]
    },
    
    # --- GRUPO 10: COMPLEXAS E SINÔNIMOS (NLP Stress) ---
    {
        "description": "Sinônimo: Meliante",
        "query": "Localizar o meliante de CPF 00011122233",
        "expected_substrings": ["TargetPerson", "cpf", "00011122233"]
    },
    {
        "description": "Sinônimo: Peça",
        "query": "Ver a peça de evidência do caso 12",
        "expected_substrings": ["EvidenceItem", "caseNumber", "12"]
    },
    {
        "description": "Sinônimo: ZAP",
        "query": "Mensagens de zap do número 21999991111",
        "expected_substrings": ["WhatsAppMessage", "phoneNumberValue", "21999991111"]
    },
    {
        "description": "Pergunta indireta",
        "query": "Gostaria de saber quem é dono da placa ABC-5555",
        "expected_substrings": ["TargetPerson", "ownsVehicle", "ABC5555"]
    },
    {
        "description": "Formatação ruim: Espaços no CPF",
        "query": "CPF 1 2 3 4 5 6 7 8 9 0 0",
        "expected_substrings": ["TargetPerson", "cpf", "12345678900"]
    },
    {
        "description": "Formatação ruim: Telefone com pontos",
        "query": "Tel 21.9.9999.8888",
        "expected_substrings": ["PhoneNumber", "phoneNumberValue", "21999998888"]
    },
    {
        "description": "Multi-hop: Chat -> Participante -> Carro",
        "query": "Carros dos participantes do chat 'Golpe'",
        "expected_substrings": ["WhatsAppChat", "hasParticipant", "ownsVehicle", "Golpe"]
    },
    {
        "description": "Multi-hop: Caso -> Alvo -> Telefone -> Mensagem",
        "query": "Mensagens dos alvos do caso 155",
        "expected_substrings": ["Case", "hasPrimaryTarget", "hasPhoneNumber", "sentBy", "155"]
    },
    
    # --- EXPANSÃO PARA 200 (Variações Algorítmicas) ---
    # Casos de Caso (Case)
    {"description": "Caso variação 1", "query": "Processo nº 100", "expected_substrings": ["Case", "caseNumber", "100"]},
    {"description": "Caso variação 2", "query": "Buscar o inquérito 200", "expected_substrings": ["Case", "caseNumber", "200"]},
    {"description": "Caso variação 3", "query": "Dossiê 300", "expected_substrings": ["Case", "caseNumber", "300"]},
    {"description": "Caso variação 4", "query": "Pasta 400", "expected_substrings": ["Case", "caseNumber", "400"]},
    {"description": "Caso variação 5", "query": "Investigação 500", "expected_substrings": ["Case", "caseNumber", "500"]},
    
    # Variações de Pessoa (TargetPerson)
    {"description": "Pessoa variação 1", "query": "Cidadão com CPF 11100011100", "expected_substrings": ["TargetPerson", "cpf", "11100011100"]},
    {"description": "Pessoa variação 2", "query": "Suspeito portador do CPF 22200022200", "expected_substrings": ["TargetPerson", "cpf", "22200022200"]},
    {"description": "Pessoa variação 3", "query": "Indivíduo doc 333.000.333-00", "expected_substrings": ["TargetPerson", "cpf", "33300033300"]},
    {"description": "Pessoa variação 4", "query": "Alvo de documento 444.000.444-00", "expected_substrings": ["TargetPerson", "cpf", "44400044400"]},
    {"description": "Pessoa variação 5", "query": "Busca pelo CPF 555.000.555-00", "expected_substrings": ["TargetPerson", "cpf", "55500055500"]},

    # Variações de Veículo (Vehicle)
    {"description": "Veículo variação 1", "query": "Automóvel placa AAA-1111", "expected_substrings": ["LicensePlate", "AAA1111"]},
    {"description": "Veículo variação 2", "query": "Moto placa BBB-2222", "expected_substrings": ["LicensePlate", "BBB2222"]},
    {"description": "Veículo variação 3", "query": "Caminhão placa CCC-3333", "expected_substrings": ["LicensePlate", "CCC3333"]},
    {"description": "Veículo variação 4", "query": "Van placa DDD-4444", "expected_substrings": ["LicensePlate", "DDD4444"]},
    {"description": "Veículo variação 5", "query": "Carroça placa EEE-5555", "expected_substrings": ["LicensePlate", "EEE5555"]},

    # Variações de Telefone (PhoneNumber)
    {"description": "Telefone variação 1", "query": "Ligar para (11) 91111-1111", "expected_substrings": ["PhoneNumber", "11911111111"]},
    {"description": "Telefone variação 2", "query": "Contato 11 92222-2222", "expected_substrings": ["PhoneNumber", "11922222222"]},
    {"description": "Telefone variação 3", "query": "Mobile 11933333333", "expected_substrings": ["PhoneNumber", "11933333333"]},
    {"description": "Telefone variação 4", "query": "Cel 11-94444-4444", "expected_substrings": ["PhoneNumber", "11944444444"]},
    {"description": "Telefone variação 5", "query": "Whatsapp 11.95555.5555", "expected_substrings": ["PhoneNumber", "11955555555"]},

    # Variações de Evidence (EvidenceItem)
    {"description": "Evidência variação 1", "query": "Arma do crime caso 10", "expected_substrings": ["EvidenceItem", "10"]},
    {"description": "Evidência variação 2", "query": "Drogas apreendidas caso 20", "expected_substrings": ["EvidenceItem", "20"]},
    {"description": "Evidência variação 3", "query": "Dinheiro caso 30", "expected_substrings": ["EvidenceItem", "30"]},
    {"description": "Evidência variação 4", "query": "Documentos caso 40", "expected_substrings": ["EvidenceItem", "40"]},
    {"description": "Evidência variação 5", "query": "Computador caso 50", "expected_substrings": ["EvidenceItem", "50"]},

    # Variações de Location (Location)
    {"description": "Local variação 1", "query": "Prisão em São Paulo", "expected_substrings": ["Location", "São Paulo"]},
    {"description": "Local variação 2", "query": "Ocorrência no Rio de Janeiro", "expected_substrings": ["Location", "Rio de Janeiro"]},
    {"description": "Local variação 3", "query": "Movimento em Curitiba", "expected_substrings": ["Location", "Curitiba"]},
    {"description": "Local variação 4", "query": "Fato em Salvador", "expected_substrings": ["Location", "Salvador"]},
    {"description": "Local variação 5", "query": "Busca em Brasília", "expected_substrings": ["Location", "Brasília"]},

    # Variações de Unit (Unit)
    {"description": "Unidade variação 1", "query": "Casos da Homicídios", "expected_substrings": ["Unit", "Homicídios"]},
    {"description": "Unidade variação 2", "query": "Investigações da Narcóticos", "expected_substrings": ["Unit", "Narcóticos"]},
    {"description": "Unidade variação 3", "query": "Processos da Corregedoria", "expected_substrings": ["Unit", "Corregedoria"]},
    {"description": "Unidade variação 4", "query": "Inquéritos da Federal", "expected_substrings": ["Unit", "Federal"]},
    {"description": "Unidade variação 5", "query": "Dossiês da Civil", "expected_substrings": ["Unit", "Civil"]},

    # Variações de Accusation (Accusation)
    {"description": "Acusação variação 1", "query": "Acusados de Roubo", "expected_substrings": ["Accusation", "Roubo"]},
    {"description": "Acusação variação 2", "query": "Processados por Furto", "expected_substrings": ["Accusation", "Furto"]},
    {"description": "Acusação variação 3", "query": "Indiciados por Latrocínio", "expected_substrings": ["Accusation", "Latrocínio"]},
    {"description": "Acusação variação 4", "query": "Envolvidos em Estelionato", "expected_substrings": ["Accusation", "Estelionato"]},
    {"description": "Acusação variação 5", "query": "Crimes de Sequestro", "expected_substrings": ["Accusation", "Sequestro"]},

    # Variações de CriminalOrganization
    {"description": "Org variação 1", "query": "Membros do CV", "expected_substrings": ["CriminalOrganization", "CV"]},
    {"description": "Org variação 2", "query": "Integrantes da Mafia", "expected_substrings": ["CriminalOrganization", "Mafia"]},
    {"description": "Org variação 3", "query": "Associados ao Cartel", "expected_substrings": ["CriminalOrganization", "Cartel"]},
    {"description": "Org variação 4", "query": "Pessoas da Facção X", "expected_substrings": ["CriminalOrganization", "Facção X"]},
    {"description": "Org variação 5", "query": "Grupo Y", "expected_substrings": ["CriminalOrganization", "Grupo Y"]},
    
    # Variações de Device (IMEI)
    {"description": "IMEI variação 1", "query": "Aparelho 111111111111111", "expected_substrings": ["Device", "111111111111111"]},
    {"description": "IMEI variação 2", "query": "Celular IMEI 222222222222222", "expected_substrings": ["Device", "222222222222222"]},
    {"description": "IMEI variação 3", "query": "Equipamento 333333333333333", "expected_substrings": ["Device", "333333333333333"]},
    {"description": "IMEI variação 4", "query": "Rastrear 444444444444444", "expected_substrings": ["Device", "444444444444444"]},
    {"description": "IMEI variação 5", "query": "Localizar 555555555555555", "expected_substrings": ["Device", "555555555555555"]},

    # Variações de WhatsAppChat
    {"description": "Chat variação 1", "query": "Grupo 'Futebol'", "expected_substrings": ["WhatsAppChat", "Futebol"]},
    {"description": "Chat variação 2", "query": "Conversa 'Trabalho'", "expected_substrings": ["WhatsAppChat", "Trabalho"]},
    {"description": "Chat variação 3", "query": "Chat 'Vendas'", "expected_substrings": ["WhatsAppChat", "Vendas"]},
    {"description": "Chat variação 4", "query": "Grupo 'Festa'", "expected_substrings": ["WhatsAppChat", "Festa"]},
    {"description": "Chat variação 5", "query": "Conversa 'Família'", "expected_substrings": ["WhatsAppChat", "Família"]},

    # Variações de LegalArticle
    {"description": "Artigo variação 1", "query": "Lei 11343", "expected_substrings": ["LegalArticle", "11343"]},
    {"description": "Artigo variação 2", "query": "Artigo 121", "expected_substrings": ["LegalArticle", "121"]},
    {"description": "Artigo variação 3", "query": "Código Penal 171", "expected_substrings": ["LegalArticle", "171"]},
    {"description": "Artigo variação 4", "query": "Lei Maria da Penha", "expected_substrings": ["LegalArticle", "Maria da Penha"]},
    {"description": "Artigo variação 5", "query": "Artigo 33", "expected_substrings": ["LegalArticle", "33"]},

    # Variações de Data (Timestamp)
    {"description": "Data variação 1", "query": "Fatos de 2022", "expected_substrings": ["2022"]},
    {"description": "Data variação 2", "query": "Ocorrências de 10/01/2023", "expected_substrings": ["2023"]},
    {"description": "Data variação 3", "query": "Registros de ontem", "expected_substrings": ["Timestamp"]}, # Depende do prompt entender "ontem", mas testa robustez
    {"description": "Data variação 4", "query": "Crimes em Maio", "expected_substrings": ["Accusation"]},
    {"description": "Data variação 5", "query": "Prisões na data X", "expected_substrings": ["Arrest"]},

    # Variações de Imagem (FaceImage)
    {"description": "Imagem variação 1", "query": "Rosto do suspeito", "expected_substrings": ["FaceImage"]},
    {"description": "Imagem variação 2", "query": "Foto da vítima", "expected_substrings": ["FaceImage"]},
    {"description": "Imagem variação 3", "query": "Imagem do alvo", "expected_substrings": ["FaceImage"]},
    {"description": "Imagem variação 4", "query": "Fotografia do indivíduo", "expected_substrings": ["FaceImage"]},
    {"description": "Imagem variação 5", "query": "Selfie do investigado", "expected_substrings": ["FaceImage"]},

    # Variações de Renavam
    {"description": "Renavam variação 1", "query": "Renavam 111", "expected_substrings": ["VehicleRegistration", "111"]},
    {"description": "Renavam variação 2", "query": "Doc veículo 222", "expected_substrings": ["VehicleRegistration", "222"]},
    {"description": "Renavam variação 3", "query": "CRLV 333", "expected_substrings": ["VehicleRegistration", "333"]},
    {"description": "Renavam variação 4", "query": "Registro 444", "expected_substrings": ["VehicleRegistration", "444"]},
    {"description": "Renavam variação 5", "query": "Renavam 555", "expected_substrings": ["VehicleRegistration", "555"]},

    # --- CASOS DE BORDA (Edge Cases) ---
    {
        "description": "Texto vazio ou muito curto",
        "query": "CPF 1",
        "expected_substrings": ["TargetPerson", "cpf", "1"]
    },
    {
        "description": "Mistura de entidades",
        "query": "Dono do CPF 123 e placa ABC",
        "expected_substrings": ["TargetPerson", "LicensePlate", "123", "ABC"]
    },
    {
        "description": "Múltiplos telefones",
        "query": "Telefones 11999 e 11888",
        "expected_substrings": ["PhoneNumber", "11999", "11888"]
    },
    {
        "description": "Pergunta em caixa alta",
        "query": "BUSCAR PESSOA CPF 12345678900",
        "expected_substrings": ["TargetPerson", "cpf", "12345678900"]
    },
    {
        "description": "Pergunta em caixa baixa",
        "query": "buscar pessoa cpf 12345678900",
        "expected_substrings": ["TargetPerson", "cpf", "12345678900"]
    },
    {
        "description": "Espaços extras",
        "query": "  Buscar   CPF   12345678900  ",
        "expected_substrings": ["TargetPerson", "cpf", "12345678900"]
    },
    {
        "description": "Pontuação no final",
        "query": "Buscar CPF 12345678900.",
        "expected_substrings": ["TargetPerson", "cpf", "12345678900"]
    },
    {
        "description": "Termo 'Investigação' genérico",
        "query": "Investigação sobre drogas",
        "expected_substrings": ["Case", "drogas"] # Ou Accusation/Offense dependendo do modelo
    },
    
    # Preenchimento até 200 com padrões repetidos mas IDs diferentes para volume
    *[
        {
            "description": f"Teste de volume CPF {i}",
            "query": f"Quem é {10000000000 + i}?",
            "expected_substrings": ["TargetPerson", "cpf", str(10000000000 + i)]
        }
        for i in range(1, 40)
    ],
    *[
        {
            "description": f"Teste de volume Caso {i}",
            "query": f"Caso número {5000 + i}",
            "expected_substrings": ["Case", "caseNumber", str(5000 + i)]
        }
        for i in range(1, 40)
    ]
]


def build_pipe():
    """
    Cria o pipeline HF. Ajuste se você quiser usar GPU em outro contexto.
    Aqui forçamos CPU + float32 para evitar problemas com quantização MXFP4.
    """
    print(f"Carregando modelo de {MODEL_PATH} (CPU, float32)...")
    pipe = pipeline(
        "text-generation",
        model=MODEL_PATH,
        tokenizer=MODEL_PATH,
        device_map="cpu",  # força tudo na CPU
    )
    return pipe

def extract_json(text: str) -> str:
    """
    Tenta extrair o bloco JSON da resposta, ignorando textos introdutórios
    ou blocos de código markdown (```json ... ```).
    """
    # Remove blocos de código markdown se existirem
    text = re.sub(r'```json\s*', '', text, flags=re.IGNORECASE)
    text = re.sub(r'```\s*', '', text)
    
    # Busca o primeiro '{' e o último '}'
    start = text.find('{')
    end = text.rfind('}')
    
    if start != -1 and end != -1 and end > start:
        return text[start : end + 1]
    
    return text.strip()  # Retorna original se não achar estrutura JSON


def run_single(pipe, system_prompt: str, user_query: str) -> str:
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_query},
    ]

    # Configuração para DETERMINISMO TOTAL (Greedy Decoding)
    outputs = pipe(
        messages,
        max_new_tokens=1024,
        do_sample=False,  # Desliga amostragem aleatória
        # temperature=0.0, # Não é necessário com do_sample=False
        top_p=None,        # Não usado em greedy
    )

    generated = outputs[0]["generated_text"]
    if isinstance(generated, list):
        reply = generated[-1]["content"]
    else:
        reply = str(generated)

    return reply.strip()


def run_tests(log_file: str):
    # Garantir encoding UTF-8
    if sys.stdout.encoding is None:
        sys.stdout.reconfigure(encoding="utf-8")

    original_stdout = sys.stdout
    log_dir = os.path.dirname(os.path.abspath(log_file))
    os.makedirs(log_dir, exist_ok=True)
    log_fp = open(log_file, "w", encoding="utf-8")
    sys.stdout = Tee(original_stdout, log_fp)

    try:
        print(f"Iniciando testes. Log completo em: {os.path.abspath(log_file)}")
        system_prompt = build_system_prompt()
        pipe = build_pipe()

        passed = 0
        failed = 0

        print("\n🧪 Testes de geração de Cypher com GPT-OSS-20B\n")

        for idx, case in enumerate(TEST_CASES, 1):
            print("\n" + "=" * 80)
            print(f"Teste {idx}: {case['description']}")
            print(f"Pergunta: {case['query']}")

            reply = run_single(pipe, system_prompt, case["query"])

            print("\nResposta bruta do modelo:")
            print(reply)
            print()

            # Extração Robusta
            cypher_clean = extract_json(reply)
            print("JSON extraído para validação:")
            print(cypher_clean)
            print()

            # 1. Validação de Sintaxe JSON (Opcional, mas recomendado para rigor)
            is_json_valid = False
            try:
                json.loads(cypher_clean)
                is_json_valid = True
            except json.JSONDecodeError:
                print("  ⚠️ ALERTA: A resposta não é um JSON válido (erro de sintaxe).")

            # 2. Validação de Substrings (Sua lógica original, mantida)
            ok = True
            missing_frags = []
            for frag in case.get("expected_substrings", []):
                if frag not in cypher_clean:
                    missing_frags.append(frag)
                    ok = False

            # Critério de Sucesso: Tem as strings E (opcionalmente) é JSON válido
            if ok:
                if not is_json_valid:
                     print("  ⚠️ PASSOU COM RESSALVA (Keywords ok, mas JSON inválido)")
                     # Se quiser ser rigoroso, mude para falha:
                     # ok = False 
                     # failed += 1
                     # print("  ❌ FALHOU (JSON Inválido)")
                     passed += 1 # Contando como pass para seguir sua lógica atual
                else:
                    print("  ✅ PASSOU")
                    passed += 1
            else:
                print(f"  ❌ FALHOU. Faltou: {missing_frags}")
                failed += 1

        print("\n" + "=" * 80)
        print(f"RESULTADO FINAL: {passed}/{len(TEST_CASES)} testes passaram")
        print(f"✅ Passou: {passed} | ❌ Falhou: {failed}")
        print("=" * 80)
    finally:
        sys.stdout = original_stdout
        log_fp.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Roda testes do GPT-OSS-20B e grava log completo.")
    parser.add_argument(
        "--log-file",
        default=DEFAULT_LOG_FILE,
        help="Caminho para gravar o log completo da execução.",
    )
    args = parser.parse_args()

    run_tests(args.log_file)
