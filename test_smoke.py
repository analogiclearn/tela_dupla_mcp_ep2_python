"""
Teste rápido (smoke test) para rodar 5 minutos antes de apertar REC.
Valida:
  1. Conexão real cliente <-> servidor MCP via stdio
  2. Descoberta das 3 ferramentas
  3. Execução de consultar_estoque e calcular_frete via protocolo MCP
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def run_smoke_test() -> None:
    server_path = Path(__file__).parent / "mcp_server.py"
    params = StdioServerParameters(command=sys.executable, args=[str(server_path)])

    async with stdio_client(params) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()

            tools = await session.list_tools()
            nomes = sorted(t.name for t in tools.tools)
            esperados = ["calcular_frete", "consultar_estoque", "registrar_pedido"]
            assert nomes == esperados, f"Esperado {esperados}, veio {nomes}"

            res_estoque = await session.call_tool(
                "consultar_estoque", arguments={"produto_id": "cafe_especial"}
            )
            dados_estoque = json.loads(res_estoque.content[0].text)
            assert dados_estoque["encontrado"] is True
            assert dados_estoque["preco_unitario"] == 48.0

            res_frete = await session.call_tool(
                "calcular_frete", arguments={"cep": "06020-010", "quantidade_itens": 2}
            )
            dados_frete = json.loads(res_frete.content[0].text)
            assert dados_frete["valido"] is True
            assert dados_frete["valor_frete"] == 18.0

            print("✅ TUDO OK! Servidor e cliente MCP conversando perfeitamente.")
            print(f"   Tools descobertas: {', '.join(nomes)}")
            print(f"   Estoque teste: {dados_estoque['nome']} (R$ {dados_estoque['preco_unitario']:.2f})")
            print(f"   Frete teste:   R$ {dados_frete['valor_frete']:.2f} ({dados_frete['regiao']})")


if __name__ == "__main__":
    asyncio.run(run_smoke_test())
