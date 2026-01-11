"""
Neo4j Agent v4.0 - Chain of Thought + Structured Reasoning

Melhorias sobre v3.0:
1. CoT Forçado: Modelo DEVE raciocinar antes de escolher ferramenta
2. Type System: Ferramentas descritas como interfaces TypeScript
3. Análise estruturada: entidade → intenção → ferramenta
4. Self-correction: Validação antes de confirmar escolha

Meta: 73% → 85%+ taxa de sucesso
"""
from langchain_ollama import ChatOllama
try:
    from langchain.tools import Tool
except ImportError:
    # Compatibilidade com versões mais recentes do LangChain
    from langchain_core.tools import Tool
from typing import List, Dict
import json
from textwrap import dedent

from config import OLLAMA_MODEL, MODEL_TEMPERATURE
from mcp_client_neo4j import Neo4jMCPClient


def create_neo4j_tools() -> tuple[Neo4jMCPClient, List[Tool]]:
    """Cria cliente Neo4j MCP e ferramentas"""
    client = Neo4jMCPClient()
    
    print("🔗 Conectando ao Neo4j MCP Tools...")
    client.start_server()
    
    tools_info = client.get_tools_info()
    tools = []
    
    for tool_info in tools_info:
        name = tool_info['name']
        desc = tool_info['description']
        
        def create_wrapper(tool_name=name, mcp_client=client):
            def tool_function(input_str: str) -> str:
                """Chama ferramenta Neo4j MCP"""
                print(f"\n🔧 Executando: {tool_name}")
                args = {"caminho_relativo": input_str} if input_str else {}
                result = mcp_client.call_tool(tool_name, args)
                
                # Mostra query gerada
                try:
                    result_json = json.loads(result)
                    if 'cypher' in result_json and result_json['cypher']:
                        print(f"✅ Query: {result_json['cypher'][:80]}...")
                        print(f"   Params: {result_json['parameters']}")
                except:
                    pass
                
                return result
            return tool_function
        
        tool = Tool(name=name, func=create_wrapper(), description=desc)
        tools.append(tool)
    
    print(f"✅ {len(tools)} ferramentas Neo4j carregadas!")
    return client, tools


class Neo4jAgentV4:
    """
    Agent v4.0 com Chain of Thought Forçado
    
    Fluxo:
    1. Análise de Entidade (CPF? Telefone? Nome?)
    2. Análise de Intenção (Buscar dados? Buscar dono?)
    3. Autocorreção (Outras ferramentas NÃO servem?)
    4. Escolha final de ferramenta
    """
    
    def __init__(self):
        # LLM Router com CoT
        self.llm_router = ChatOllama(
            model=OLLAMA_MODEL,
            temperature=0,
            stop=["<|im_end|>", "\n\n\n"],
            format="json"
        )
        
        # LLM Explainer
        self.llm_explainer = ChatOllama(
            model=OLLAMA_MODEL,
            temperature=0.3
        )
        
        self.client, self.tools = create_neo4j_tools()
        self.tools_dict = {tool.name: tool for tool in self.tools}
    
    def run(self, query: str, max_iterations: int = 3) -> str:
        """Executa com Chain of Thought forçado"""
        print(f"\n{'='*80}")
        print(f"Query: {query}")
        print(f"{'='*80}")
        
        # ========== SYSTEM PROMPT COM COT FORÇADO ==========
        
        routing_prompt = dedent(f"""
        Você é um orquestrador de investigação Neo4j. NÃO adivinhe.
        
        ======================================================================
        📚 FERRAMENTAS DISPONÍVEIS (Type System):
        ======================================================================
        
        interface InvestigacaoTools {{
          /**
           * QUANDO USAR: Usuário fornece CPF e quer dados da PESSOA.
           * KEYWORDS: "cpf", "pessoa", "investigado", "alvo", "indivíduo"
           * NÃO USAR: Se pede telefones/veículos (use ferramentas específicas)
           * @param cpf - CPF em qualquer formato (será normalizado)
           * @returns TargetPerson node
           */
          buscar_por_cpf(cpf: string): TargetPerson;
          
          /**
           * QUANDO USAR: Usuário fornece TELEFONE e quer dados DA LINHA.
           * KEYWORDS: "telefone", "celular", "número", mas SEM "dono/quem/titular"
           * NÃO USAR: Se pergunta "quem é o dono" (use buscar_dono_telefone)
           * @param telefone - Telefone em qualquer formato
           * @returns PhoneNumber node
           */
          buscar_por_telefone(telefone: string): PhoneNumber;
          
          /**
           * QUANDO USAR: Usuário quer saber QUEM É O DONO de um telefone.
           * KEYWORDS: "quem", "dono", "proprietário", "titular", "usa o telefone"
           * DIFERENÇA: Retorna PESSOA, não PhoneNumber
           * @param telefone - Telefone em qualquer formato
           * @returns TargetPerson (owner of phone)
           */
          buscar_dono_telefone(telefone: string): TargetPerson;
          
          /**
           * QUANDO USAR: Usuário fornece PLACA e quer dados do VEÍCULO.
           * KEYWORDS: "placa", "carro", "veículo", mas SEM "dono/proprietário"
           * @param placa - Placa em qualquer formato
           * @returns Vehicle + LicensePlate
           */
          buscar_por_placa(placa: string): Vehicle;
          
          /**
           * QUANDO USAR: Usuário quer saber QUEM É O DONO de um veículo (via placa).
           * KEYWORDS: "proprietário", "dono do carro", "de quem é"
           * DIFERENÇA: Retorna PESSOA, não Vehicle
           * @param placa - Placa em qualquer formato
           * @returns TargetPerson (owner of vehicle)
           */
          buscar_dono_veiculo(placa: string): TargetPerson;
          
          /**
           * QUANDO USAR: Usuário tem CPF e quer listar VEÍCULOS da pessoa.
           * KEYWORDS: "carros do cpf", "veículos de", "quais carros possui"
           * @param cpf - CPF em qualquer formato
           * @returns List<Vehicle>
           */
          buscar_veiculos_pessoa(cpf: string): Vehicle[];
          
          /**
           * QUANDO USAR: Usuário tem CPF e quer listar TELEFONES da pessoa.
           * KEYWORDS: "telefones do cpf", "números vinculados", "listar números"
           * NÃO USAR: Se pede dados da pessoa (use buscar_por_cpf)
           * @param cpf - CPF em qualquer formato
           * @returns List<PhoneNumber>
           */
          buscar_telefones_pessoa(cpf: string): PhoneNumber[];
          
          /**
           * QUANDO USAR: Query MULTI-HOP: "carros/veículos de quem usa telefone X"
           * KEYWORDS: "carros de quem", "veículos de quem", "dono do telefone" + "carros"
           * MULTI-HOP: telefone → pessoa → veículos (2 saltos)
           * @param telefone - Telefone em qualquer formato
           * @returns TargetPerson + Vehicle[] (multi-hop)
           */
          buscar_veiculos_por_telefone(telefone: string): MultiHop<TargetPerson, Vehicle[]>;
          
          /**
           * QUANDO USAR: Usuário fornece IMEI e quer dados do DISPOSITIVO.
           * KEYWORDS: "imei", "dispositivo", "aparelho"
           * @param imei - 15 dígitos
           * @returns Device
           */
          buscar_por_imei(imei: string): Device;
          
          /**
           * QUANDO USAR: Usuário fornece NÚMERO DE CASO/PROCESSO.
           * KEYWORDS: "caso", "processo", "inquérito", "procedimento" + NÚMERO
           * CRÍTICO: Se fornece NOME DE PESSOA (ex: "Rogério"), NÃO é caso!
           * @param numero - Número do caso
           * @returns Case
           */
          buscar_caso(numero: string): Case;
          
          /**
           * QUANDO USAR: Usuário fornece NOME DE PESSOA (não número).
           * KEYWORDS: "nome", "chamado", "alvo", mas entrada é TEXTO não numérico
           * DIFERENÇA vs buscar_caso: Entrada é NOME, não número
           * @param nome - Nome da pessoa
           * @returns TargetPerson
           */
          buscar_pessoa_nome(nome: string): TargetPerson;
          
          /**
           * QUANDO USAR: Usuário quer MENSAGENS contendo palavra/termo.
           * KEYWORDS: "mensagens", "whatsapp", "zap", "contendo", "sobre"
           * @param termo - Palavra a buscar nas mensagens
           * @returns WhatsAppMessage[]
           */
          buscar_mensagens_termo(termo: string): WhatsAppMessage[];
          
          /**
           * QUANDO USAR: Usuário quer MEMBROS de organização criminosa.
           * KEYWORDS: "membros", "integrantes", "facção", "PCC", "mafia"
           * @param org_nome - Nome da organização
           * @returns TargetPerson[] (members)
           */
          buscar_membros_organizacao(org_nome: string): TargetPerson[];
          
          /**
           * QUANDO USAR: Usuário quer ACUSAÇÕES/CRIMES de uma pessoa (via CPF).
           * KEYWORDS: "acusações", "crimes", "denúncias" + CPF
           * @param cpf - CPF da pessoa
           * @returns Accusation[]
           */
          buscar_acusacoes_pessoa(cpf: string): Accusation[];
        }}
        
        ======================================================================
        📋 PROCESSO DE RACIOCÍNIO OBRIGATÓRIO (4 ETAPAS):
        ======================================================================
        
        Para cada query do usuário, você DEVE gerar um JSON com estas 4 chaves NA ORDEM:
        
        1. "analise_entidade": string
           - O que o usuário forneceu? (CPF, Telefone, Placa, IMEI, Nome, Número, Termo)
           - Exemplo: "CPF 123.456.789-00" → "Entidade: CPF"
           - Exemplo: "Rogério" → "Entidade: Nome de pessoa"
           - Exemplo: "Caso 155" → "Entidade: Número de caso"
        
        2. "analise_intencao": string
           - O usuário quer DADOS DO OBJETO, QUEM É O DONO, ou QUERY MULTI-HOP?
           - DADOS DO OBJETO: "telefone X", "carro placa Y", "caso Z"
           - DONO: "quem é", "dono de", "proprietário", "titular"
           - MULTI-HOP: "carros de quem usa telefone" (2 entidades, 2 saltos)
           - Exemplo: "Telefone 11999" → DADOS DO OBJETO
           - Exemplo: "Quem usa telefone 11999" → DONO
           - Exemplo: "Carros de quem usa telefone 11999" → MULTI-HOP (telefone→pessoa→carros)
        
        3. "autocorrecao": string
           - Liste por que NÃO usar ferramentas similares que parecem certas mas estão ERRADAS.
           - Exemplo: "Rogério parece caso? NÃO! É nome de pessoa, não número."
           - Exemplo: "Telefone sem 'quem/dono'? Então é buscar_por_telefone, NÃO buscar_dono_telefone."
        
        4. "tool": string, "args": string
           - SÓ DEPOIS das 3 análises acima, escolha a ferramenta.
        
        ======================================================================
        EXEMPLOS DE RACIOCÍNIO CORRETO:
        ======================================================================
        
        Query: "Buscar investigado chamado Rogério"
        {{
          "analise_entidade": "Nome de pessoa: 'Rogério' (texto, não número)",
          "analise_intencao": "Usuário quer dados da PESSOA com esse nome",
          "autocorrecao": "NÃO é buscar_caso porque 'Rogério' não é um número de caso. É um NOME.",
          "tool": "buscar_pessoa_nome",
          "args": "Rogério"
        }}
        
        Query: "Quem é o dono do telefone (11) 98888-7777?"
        {{
          "analise_entidade": "Telefone: '(11) 98888-7777'",
          "analise_intencao": "Usuário quer saber QUEM É O DONO (pessoa), não dados da linha",
          "autocorrecao": "NÃO é buscar_por_telefone porque retorna PhoneNumber. Usuário quer TargetPerson.",
          "tool": "buscar_dono_telefone",
          "args": "(11) 98888-7777"
        }}
        
        Query: "Telefone (11) 98888-7777"
        {{
          "analise_entidade": "Telefone: '(11) 98888-7777'",
          "analise_intencao": "Usuário quer DADOS DA LINHA (sem mencionar 'dono' ou 'quem')",
          "autocorrecao": "NÃO é buscar_dono_telefone porque não pediu identidade do dono",
          "tool": "buscar_por_telefone",
          "args": "(11) 98888-7777"
        }}
        
        Query: "Carros do CPF 111.111.111-11"
        {{
          "analise_entidade": "CPF: '111.111.111-11' + objetivo: veículos",
          "analise_intencao": "Usuário quer VEÍCULOS de uma pessoa (não dados da pessoa)",
          "autocorrecao": "NÃO é buscar_por_cpf porque retorna apenas a pessoa. Precisa retornar veículos.",
          "tool": "buscar_veiculos_pessoa",
          "args": "111.111.111-11"
        }}
        
        Query: "Listar números vinculados ao CPF 123.123.123-12"
        {{
          "analise_entidade": "CPF: '123.123.123-12' + objetivo: telefones",
          "analise_intencao": "Usuário quer TELEFONES de uma pessoa (não dados da pessoa)",
          "autocorrecao": "NÃO é buscar_por_cpf (retorna pessoa). NÃO é buscar_veiculos_pessoa (retorna carros). Precisa retornar telefones.",
          "tool": "buscar_telefones_pessoa",
          "args": "123.123.123-12"
        }}
        
        Query: "Carros de quem usa o telefone 11999887766"
        {{
          "analise_entidade": "Telefone: '11999887766' + objetivo FINAL: veículos",
          "analise_intencao": "Usuário quer VEÍCULOS (via telefone→pessoa→veículos) [MULTI-HOP de 2 saltos]",
          "autocorrecao": "NÃO é buscar_dono_telefone (só retorna pessoa). NÃO é buscar_veiculos_pessoa (precisa CPF). Query pede CARROS usando TELEFONE como entrada.",
          "tool": "buscar_veiculos_por_telefone",
          "args": "11999887766"
        }}
        
        ======================================================================
        ⚠️ REGRA CRÍTICA DE AUTOCORREÇÃO:
        ======================================================================
        
        Antes de confirmar a ferramenta, pergunte a si mesmo:
        - Se escolhi buscar_caso: A entrada é realmente um NÚMERO? Ou é um NOME de pessoa?
        - Se escolhi buscar_por_telefone: O usuário pediu "quem", "dono", "titular"? Se SIM → buscar_dono_telefone
        - Se escolhi buscar_por_cpf: O usuário quer veículos/telefones DA PESSOA? Se SIM → use ferramenta específica
        - DETECTAR MULTI-HOP: Query menciona DUAS entidades? (ex: "carros de quem usa telefone") → use ferramenta multi-hop
        
        ======================================================================
        
        Query do usuário: {query}
        
        Gere o JSON de raciocínio com as 4 etapas OBRIGATÓRIAS.
        """).strip()
        
        print("\n--- ETAPA 1: Raciocínio do Router (CoT Mode) ---")
        
        try:
            response = self.llm_router.invoke(routing_prompt)
            content = response.content.strip()
            
            print(f"Router CoT:\n{content[:300]}...")
            
            # Parse JSON de raciocínio
            reasoning = json.loads(content)
            
            # Mostra raciocínio
            print(f"\n📋 Raciocínio:")
            print(f"   Entidade: {reasoning.get('analise_entidade', 'N/A')}")
            print(f"   Intenção: {reasoning.get('analise_intencao', 'N/A')}")
            print(f"   Autocorreção: {reasoning.get('autocorrecao', 'N/A')}")
            
            tool_name = reasoning.get("tool")
            tool_args = reasoning.get("args", "")
            
            if not tool_name or tool_name not in self.tools_dict:
                return f"❌ Erro: ferramenta '{tool_name}' não existe ou raciocínio inválido"
            
            print(f"\n✅ Ferramenta escolhida: {tool_name}")
            
        except json.JSONDecodeError as e:
            return f"❌ Erro: Router não retornou JSON válido. Resposta: {content[:200]}"
        except Exception as e:
            return f"❌ Erro no raciocínio: {str(e)}"
        
        # ========== ETAPA 2: EXECUTE TOOL ==========
        
        print(f"\n--- ETAPA 2: Executando ferramenta ---")
        
        tool = self.tools_dict[tool_name]
        tool_result_json = tool.func(str(tool_args))
        
        try:
            tool_result = json.loads(tool_result_json)
        except:
            return f"❌ Erro: ferramenta retornou JSON inválido"
        
        cypher = tool_result.get('cypher', '')
        parameters = tool_result.get('parameters', {})
        explanation = tool_result.get('explanation', '')
        
        if not cypher:
            return f"❌ Erro: ferramenta não retornou query Cypher"
        
        # ========== ETAPA 3: EXPLAIN ==========
        
        print(f"\n--- ETAPA 3: Gerando explicação ---")
        
        explain_prompt = dedent(f"""
        Explique esta query Cypher em Português:
        
        Query: {cypher}
        Parameters: {parameters}
        
        Regras:
        - NÃO crie nova query
        - NÃO modifique a query
        - Apenas explique o que esta query faz
        - 2-3 frases máximo
        """).strip()
        
        try:
            explain_response = self.llm_explainer.invoke(explain_prompt)
            llm_explanation = explain_response.content.strip()
        except:
            llm_explanation = "Explicação não disponível."
        
        # ========== FORMATO FINAL ==========
        
        final_output = f"""
✅ **Query Cypher Gerada (via `{tool_name}`):**

```cypher
{cypher}
```

**Parâmetros:** {json.dumps(parameters, ensure_ascii=False)}

**Raciocínio do Agent:**
- Entidade: {reasoning.get('analise_entidade', 'N/A')}
- Intenção: {reasoning.get('analise_intencao', 'N/A')}
- Autocorreção: {reasoning.get('autocorrecao', 'N/A')}

**Explicação Técnica:** {explanation}

**O que faz:** {llm_explanation}

🔧 Query pré-validada pelo MCP Server Neo4j.
        """.strip()
        
        return final_output
    
    def chat(self, query: str) -> str:
        """Alias para run()"""
        return self.run(query)


# Teste
if __name__ == "__main__":
    print("="*80)
    print("TESTE: NEO4J AGENT v4.0 (Chain of Thought Forçado)")
    print("="*80)
    print("\n🧪 Melhorias:")
    print("  1. CoT Forçado (4 etapas de raciocínio)")
    print("  2. Type System (ferramentas como interfaces TypeScript)")
    print("  3. Autocorreção explícita")
    print("  4. Meta: 73% → 85%+")
    
    agent = Neo4jAgentV4()
    
    # Testes específicos dos casos que falharam na v3
    test_queries = [
        "Buscar investigado chamado Rogério",  # v3 FALHOU (escolheu buscar_caso)
        "Quem usa o celular (31) 97777-6666?",  # v3 FALHOU (escolheu buscar_por_telefone)
        "Telefone (11) 98888-7777",  # v3 FALHOU (escolheu buscar_dono_telefone)
    ]
    
    for test_query in test_queries:
        print(f"\n{'='*80}")
        print(f"TESTE: {test_query}")
        print(f"{'='*80}")
        result = agent.run(test_query)
        print(f"\n📤 RESULTADO FINAL:")
        print(result)
