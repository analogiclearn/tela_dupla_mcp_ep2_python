"""
Analogic Ep. 02 — Servidor MCP (Model Context Protocol) em Python
-----------------------------------------------------------------
Este arquivo expõe 3 ferramentas ("mãos") de uma loja fictícia usando
o padrão oficial MCP via FastMCP.

Analogia do vídeo:
  Este servidor é um dispositivo com entrada USB-C.
  Qualquer cliente MCP (nosso agente em Python, Claude Desktop, IDEs etc.)
  consegue plugar aqui, descobrir automaticamente as ferramentas disponíveis
  e chamá-las sem precisar escrever código de integração proprietário.
"""

from __future__ import annotations

import json
from datetime import datetime
from mcp.server.fastmcp import FastMCP

# 1. Inicializa o servidor MCP com um nome amigável
mcp = FastMCP("analogic-cafeteria-mcp")

# 2. Base de dados simples em memória (simula o ERP / banco da empresa)
CATALOGO_ESTOQUE: dict[str, dict] = {
    "cafe_especial": {
        "nome": "Café Especial Analogic 250g",
        "preco_unitario": 48.00,
        "estoque": 15,
    },
    "caneca_analogic": {
        "nome": "Caneca Grafite Analogic",
        "preco_unitario": 65.00,
        "estoque": 8,
    },
    "maquina_espresso": {
        "nome": "Máquina de Espresso Profissional",
        "preco_unitario": 890.00,
        "estoque": 12,
    },
}

PEDIDOS_REGISTRADOS: list[dict] = []


@mcp.tool()
def consultar_estoque(produto_id: str) -> str:
    """
    Consulta preço e quantidade disponível em estoque de um produto.
    Use valores como: 'cafe_especial', 'caneca_analogic' ou 'maquina_espresso'.
    """
    item = CATALOGO_ESTOQUE.get(produto_id.strip().lower())
    if not item:
        return json.dumps(
            {
                "encontrado": False,
                "erro": f"Produto '{produto_id}' não existe no catálogo.",
                "produtos_disponiveis": list(CATALOGO_ESTOQUE.keys()),
            },
            ensure_ascii=False,
        )

    return json.dumps(
        {
            "encontrado": True,
            "produto_id": produto_id,
            "nome": item["nome"],
            "preco_unitario": item["preco_unitario"],
            "estoque_disponivel": item["estoque"],
        },
        ensure_ascii=False,
    )


@mcp.tool()
def calcular_frete(cep: str, quantidade_itens: int) -> str:
    """
    Calcula o valor do frete e o prazo em dias úteis para um CEP brasileiro.
    """
    cep_limpo = "".join(c for c in cep if c.isdigit())
    if len(cep_limpo) != 8:
        return json.dumps(
            {"valido": False, "erro": "CEP inválido. Informe 8 dígitos (ex: 06020-010)."},
            ensure_ascii=False,
        )

    # Regra didática: CEPs de SP (iniciados em 0) têm frete mais rápido e barato
    if cep_limpo.startswith("0"):
        frete_base = 18.00
        prazo_dias = 2
        regiao = "Grande São Paulo"
    else:
        frete_base = 34.00
        prazo_dias = 5
        regiao = "Demais regiões do Brasil"

    # Pequeno acréscimo por volume acima de 2 itens
    adicional_volume = max(0, quantidade_itens - 2) * 4.50
    valor_frete = round(frete_base + adicional_volume, 2)

    return json.dumps(
        {
            "valido": True,
            "cep": f"{cep_limpo[:5]}-{cep_limpo[5:]}",
            "regiao": regiao,
            "valor_frete": valor_frete,
            "prazo_dias_uteis": prazo_dias,
        },
        ensure_ascii=False,
    )


@mcp.tool()
def registrar_pedido(
    produto_id: str,
    quantidade: int,
    cep: str,
    valor_total: float,
) -> str:
    """
    Registra oficialmente o pedido e dá baixa no estoque (ação de escrita!).
    """
    item = CATALOGO_ESTOQUE.get(produto_id.strip().lower())
    if not item:
        return json.dumps(
            {"sucesso": False, "erro": f"Produto '{produto_id}' não encontrado."},
            ensure_ascii=False,
        )

    if quantidade <= 0 or quantidade > item["estoque"]:
        return json.dumps(
            {
                "sucesso": False,
                "erro": f"Estoque insuficiente. Disponível: {item['estoque']}.",
            },
            ensure_ascii=False,
        )

    # Efetiva a baixa no estoque
    item["estoque"] -= quantidade
    pedido_id = f"PED-{len(PEDIDOS_REGISTRADOS) + 1:04d}"

    pedido = {
        "sucesso": True,
        "pedido_id": pedido_id,
        "produto": item["nome"],
        "quantidade": quantidade,
        "cep": cep,
        "valor_total": round(valor_total, 2),
        "estoque_restante": item["estoque"],
        "criado_em": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    PEDIDOS_REGISTRADOS.append(pedido)
    return json.dumps(pedido, ensure_ascii=False)


if __name__ == "__main__":
    # Roda o servidor MCP escutando em STDIO (entrada/saída padrão),
    # o transporte mais comum para servidores MCP locais.
    mcp.run(transport="stdio")
