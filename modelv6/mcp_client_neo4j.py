"""
MCP Server especializado para gerar queries Cypher do Neo4j.
Cliente simplificado que expõe ferramentas de geração de queries.
"""
import json
from pathlib import Path
from typing import Dict, List
import neo4j_tools


class Neo4jMCPClient:
    """Cliente MCP simplificado para ferramentas Neo4j Cypher"""
    
    def __init__(self):
        self.tools_map = {
            "buscar_por_cpf": {
                "func": neo4j_tools.buscar_por_cpf,
                "description": "Gera query para buscar pessoa por CPF (qualquer formato)"
            },
            "buscar_por_telefone": {
                "func": neo4j_tools.buscar_por_telefone,
                "description": "Gera query para buscar telefone (qualquer formato)"
            },
            "buscar_dono_telefone": {
                "func": neo4j_tools.buscar_dono_telefone,
                "description": "Gera query para encontrar dono de um telefone"
            },
            "buscar_por_placa": {
                "func": neo4j_tools.buscar_por_placa,
                "description": "Gera query para buscar veículo por placa"
            },
            "buscar_dono_veiculo": {
                "func": neo4j_tools.buscar_dono_veiculo,
                "description": "Gera query para encontrar proprietário de veículo"
            },
            "buscar_veiculos_pessoa": {
                "func": neo4j_tools.buscar_veiculos_pessoa,
                "description": "Gera query para listar veículos de uma pessoa (por CPF)"
            },
            "buscar_telefones_pessoa": {
                "func": neo4j_tools.buscar_telefones_pessoa,
                "description": "Gera query para listar telefones de uma pessoa (por CPF)"
            },
            "buscar_veiculos_por_telefone": {
                "func": neo4j_tools.buscar_veiculos_por_telefone,
                "description": "Gera query multi-hop: veículos da pessoa que possui um telefone"
            },
            "buscar_telefones_por_placa": {
                "func": neo4j_tools.buscar_telefones_por_placa,
                "description": "Gera query multi-hop: telefones de quem possui veículo (via placa)"
            },
            "buscar_mensagens_por_cpf": {
                "func": neo4j_tools.buscar_mensagens_por_cpf,
                "description": "Gera query multi-hop: mensagens WhatsApp de pessoa (via CPF)"
            },
            "buscar_acusacoes_por_telefone": {
                "func": neo4j_tools.buscar_acusacoes_por_telefone,
                "description": "Gera query multi-hop: acusações de quem possui telefone"
            },
            "buscar_por_imei": {
                "func": neo4j_tools.buscar_por_imei,
                "description": "Gera query para buscar dispositivo por IMEI"
            },
            "buscar_caso": {
                "func": neo4j_tools.buscar_caso,
                "description": "Gera query para buscar caso por número"
            },
            "buscar_pessoa_nome": {
                "func": neo4j_tools.buscar_pessoa_nome,
                "description": "Gera query para buscar pessoa por nome"
            },
            "buscar_mensagens_termo": {
                "func": neo4j_tools.buscar_mensagens_termo,
                "description": "Gera query para buscar mensagens WhatsApp por termo"
            },
            "buscar_membros_organizacao": {
                "func": neo4j_tools.buscar_membros_organizacao,
                "description": "Gera query para listar membros de organização criminosa"
            },
            "buscar_acusacoes_pessoa": {
                "func": neo4j_tools.buscar_acusacoes_pessoa,
                "description": "Gera query para listar acusações de uma pessoa (por CPF)"
            }
        }
    
    def start_server(self):
        """Simula start do servidor (não precisa para este cliente)"""
        print("🚀 Carregando ferramentas Neo4j Cypher...")
    
    def get_tools_info(self) -> List[Dict]:
        """Retorna informações sobre ferramentas disponíveis"""
        return [
            {
                "name": name,
                "description": info["description"]
            }
            for name, info in self.tools_map.items()
        ]
    
    def call_tool(self, tool_name: str, args: Dict) -> str:
        """
        Chama ferramenta e retorna JSON com query Cypher.
        
        Args:
            tool_name: Nome da ferramenta
            args: Dicionário com argumentos (geralmente {"caminho_relativo": valor})
        
        Returns:
            JSON string com cypher, parameters, explanation
        """
        print(f"🔧 Chamando ferramenta REAL Neo4j: {tool_name}")
        print(f"   Argumentos: {args}")
        
        if tool_name not in self.tools_map:
            return json.dumps({
                "erro": f"Ferramenta '{tool_name}' não existe",
                "ferramentas_disponiveis": list(self.tools_map.keys())
            })
        
        # Extrai argumento (pode vir como 'caminho_relativo' ou direto)
        input_value = args.get("caminho_relativo") or args.get("input") or ""
        
        # Chama função
        try:
            tool_func = self.tools_map[tool_name]["func"]
            result = tool_func(input_value)
            print(f"✅ Query gerada com sucesso")
            return result
        except Exception as e:
            return json.dumps({
                "erro": f"Erro ao gerar query: {str(e)}",
                "tool": tool_name,
                "input": input_value
            })


# Teste rápido
if __name__ == "__main__":
    print("="*80)
    print("TESTE: NEO4J MCP CLIENT")
    print("="*80)
    
    client = Neo4jMCPClient()
    client.start_server()
    
    print("\nFerramentas disponíveis:")
    for tool in client.get_tools_info():
        print(f"  - {tool['name']}: {tool['description']}")
    
    print("\n" + "="*80)
    print("TESTE 1: Buscar por CPF")
    print("="*80)
    result1 = client.call_tool("buscar_por_cpf", {"caminho_relativo": "123.456.789-00"})
    print(result1)
    
    print("\n" + "="*80)
    print("TESTE 2: Buscar dono de veículo")
    print("="*80)
    result2 = client.call_tool("buscar_dono_veiculo", {"caminho_relativo": "ABC-1234"})
    print(result2)
    
    print("\n" + "="*80)
    print("TESTE 3: Buscar mensagens")
    print("="*80)
    result3 = client.call_tool("buscar_mensagens_termo", {"caminho_relativo": "droga"})
    print(result3)
