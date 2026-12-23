"""
Analogic Ep. 02 — Cliente MCP + Agente ReAct com Freio (Human-in-the-Loop)
--------------------------------------------------------------------------
O que este script demonstra ao vivo no vídeo:
  1. Conexão real via protocolo MCP (`stdio_client` + `ClientSession`)
     com o servidor `mcp_server.py`.
  2. Descoberta dinâmica de ferramentas (`session.list_tools()`):
     o agente pergunta ao servidor "o que você sabe fazer?" — igual USB-C.
  3. Loop ReAct explícito no terminal:
       [PENSAR] -> [AGIR via MCP] -> [OBSERVAR] -> ... -> [RESPONDER]
  4. Freios de engenharia em produção:
       - MAX_PASSOS (evita loop infinito / conta de token explodindo)
       - LIMITE_APROVACAO_AUTOMATICA (analogia do cartão corporativo:
         acima de R$ 500, o agente PARA e pede aprovação humana!).

Como rodar:
  python agent_client.py            # Demo guiada 100% local (sem precisar de API key)
  python agent_client.py --llm      # Bônus: usa Gemini real como cérebro (requer GEMINI_API_KEY)
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

# =============================================================================
# FREIOS DE PRODUÇÃO (Bloco 4 do roteiro!)
# =============================================================================
MAX_PASSOS = 6
LIMITE_APROVACAO_AUTOMATICA = 500.00  # Acima de R$ 500 -> Human-in-the-Loop!

# Cores ANSI para ficar lindo e super legível no terminal (zoom 150%)
COR_RESET = "\033[0m"
COR_BOLD = "\033[1m"
COR_CORAL = "\033[38;5;209m"   # Laranja/coral parecido com #F2643D da Analogic
COR_CIANO = "\033[96m"
COR_VERDE = "\033[92m"
COR_AMARELO = "\033[93m"
COR_VERMELHO = "\033[91m"
COR_CINZA = "\033[90m"


def titulo_secao(texto: str) -> None:
    print(f"\n{COR_CORAL}{COR_BOLD}{'=' * 70}")
    print(f"  {texto}")
    print(f"{'=' * 70}{COR_RESET}\n")


def extrair_json_do_retorno_mcp(result: Any) -> dict[str, Any]:
    """Lê o texto retornado por uma chamada `session.call_tool(...)` do MCP."""
    if not result.content:
        return {}
    texto = result.content[0].text
    try:
        return json.loads(texto)
    except json.JSONDecodeError:
        return {"raw": texto}


async def chamar_ferramenta_mcp(
    session: ClientSession,
    nome_tool: str,
    argumentos: dict[str, Any],
) -> dict[str, Any]:
    """Executa uma chamada real ao servidor MCP e imprime o log didático."""
    print(f"{COR_CORAL}{COR_BOLD}[AGIR via MCP]{COR_RESET} {nome_tool}({json.dumps(argumentos, ensure_ascii=False)})")
    resultado = await session.call_tool(nome_tool, arguments=argumentos)
    dados = extrair_json_do_retorno_mcp(resultado)
    print(f"{COR_CIANO}{COR_BOLD}[OBSERVAR]{COR_RESET}     {json.dumps(dados, ensure_ascii=False)}")
    return dados


def pedir_aprovacao_humana(resumo_acao: str, valor_total: float) -> bool:
    """
    Trava de Human-in-the-Loop (analogia do cartão corporativo).
    Impede o agente de efetivar ações caras ou irreversíveis sozinho.
    """
    print(f"\n{COR_AMARELO}{COR_BOLD}⚠️  TRAVA HUMAN-IN-THE-LOOP ACIONADA!{COR_RESET}")
    print(
        f"{COR_AMARELO}   Motivo: valor de R$ {valor_total:,.2f} ultrapassa o limite "
        f"automático de R$ {LIMITE_APROVACAO_AUTOMATICA:,.2f}.{COR_RESET}"
    )
    print(f"{COR_AMARELO}   Ação pendente: {resumo_acao}{COR_RESET}")

    # Permite rodar em modo não-interativo (ex: CI/testes) se stdin não for tty
    if not sys.stdin.isatty():
        print(f"{COR_CINZA}   (Terminal não interativo: simulando recusa segura 'n'){COR_RESET}")
        return False

    resposta = input(f"{COR_BOLD}   Você aprova o agente registrar esse pedido? [s/n]: {COR_RESET}").strip().lower()
    return resposta in {"s", "sim", "y", "yes"}


async def executar_loop_react(
    session: ClientSession,
    objetivo: str,
    produto_id: str,
    quantidade: int,
    cep: str,
) -> None:
    """
    Executa o ciclo ReAct (Pensar -> Agir -> Observar) usando chamadas
    reais ao Servidor MCP conectado.
    """
    print(f"{COR_BOLD}🎯 Objetivo recebido pelo Agente:{COR_RESET} \"{objetivo}\"\n")

    passo = 0
    estoque_info: dict[str, Any] | None = None
    frete_info: dict[str, Any] | None = None

    while passo < MAX_PASSOS:
        passo += 1
        print(f"{COR_CINZA}--- Passo {passo}/{MAX_PASSOS} ---{COR_RESET}")

        # PASSO 1: Checar estoque
        if estoque_info is None:
            print(
                f"{COR_BOLD}[PENSAR]{COR_RESET}       "
                f"Antes de prometer qualquer compra, preciso conferir preço e estoque de '{produto_id}'."
            )
            estoque_info = await chamar_ferramenta_mcp(
                session, "consultar_estoque", {"produto_id": produto_id}
            )
            if not estoque_info.get("encontrado") or estoque_info["estoque_disponivel"] < quantidade:
                print(
                    f"\n{COR_VERMELHO}{COR_BOLD}[RESPOSTA]{COR_RESET}     "
                    f"Não consigo fechar o pedido: estoque indisponível para '{produto_id}'."
                )
                return
            continue

        # PASSO 2: Calcular frete
        if frete_info is None:
            print(
                f"{COR_BOLD}[PENSAR]{COR_RESET}       "
                f"Tem {estoque_info['estoque_disponivel']} unidades em estoque (R$ {estoque_info['preco_unitario']:.2f}/un). "
                f"Agora preciso calcular o frete pro CEP {cep}."
            )
            frete_info = await chamar_ferramenta_mcp(
                session,
                "calcular_frete",
                {"cep": cep, "quantidade_itens": quantidade},
            )
            if not frete_info.get("valido"):
                print(
                    f"\n{COR_VERMELHO}{COR_BOLD}[RESPOSTA]{COR_RESET}     "
                    f"CEP inválido ({cep}). Por favor, confirme o CEP para continuar."
                )
                return
            continue

        # PASSO 3: Decidir se pode agir sozinho ou precisa acionar o freio humano
        subtotal = estoque_info["preco_unitario"] * quantidade
        total = round(subtotal + frete_info["valor_frete"], 2)
        print(
            f"{COR_BOLD}[PENSAR]{COR_RESET}       "
            f"Subtotal R$ {subtotal:,.2f} + frete R$ {frete_info['valor_frete']:,.2f} = "
            f"Total R$ {total:,.2f}. Vou verificar se posso registrar sozinho."
        )

        if total > LIMITE_APROVACAO_AUTOMATICA:
            aprovado = pedir_aprovacao_humana(
                f"Registrar {quantidade}x {estoque_info['nome']} para CEP {frete_info['cep']}",
                valor_total=total,
            )
            if not aprovado:
                print(
                    f"\n{COR_VERMELHO}{COR_BOLD}[RESPOSTA]{COR_RESET}     "
                    f"Pedido cancelado pela trava humana! Nenhuma cobrança foi feita e o estoque segue intacto."
                )
                return
            print(f"{COR_VERDE}   ✅ Aprovação humana concedida! Seguindo com o registro...{COR_RESET}")
        else:
            print(
                f"{COR_VERDE}[FREIO OK]{COR_RESET}     "
                f"Valor R$ {total:,.2f} está dentro do limite automático (<= R$ {LIMITE_APROVACAO_AUTOMATICA:,.2f})."
            )

        pedido = await chamar_ferramenta_mcp(
            session,
            "registrar_pedido",
            {
                "produto_id": produto_id,
                "quantidade": quantidade,
                "cep": frete_info["cep"],
                "valor_total": total,
            },
        )

        print(
            f"\n{COR_VERDE}{COR_BOLD}[RESPOSTA]{COR_RESET}     "
            f"Pedido {pedido['pedido_id']} confirmado! "
            f"{quantidade}x {pedido['produto']} por R$ {pedido['valor_total']:,.2f} "
            f"(entrega em {frete_info['prazo_dias_uteis']} dias úteis para {frete_info['regiao']})."
        )
        return

    print(
        f"\n{COR_VERMELHO}{COR_BOLD}[FREIO MAX_PASSOS]{COR_RESET} "
        f"Agente interrompido após {MAX_PASSOS} passos para evitar loop infinito."
    )


async def executar_modo_llm_gemini(session: ClientSession, objetivo: str) -> None:
    """
    Modo bônus opcional (--llm): entrega as ferramentas descobertas via MCP
    diretamente para o Gemini decidir quais chamar!
    """
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        print(f"{COR_VERMELHO}Defina a variável GEMINI_API_KEY para usar o modo --llm.{COR_RESET}")
        return

    try:
        from google import genai
        from google.genai import types
    except ImportError:
        print(f"{COR_VERMELHO}Instale o SDK opcional com: pip install google-genai{COR_RESET}")
        return

    client = genai.Client(api_key=api_key)
    tools_mcp = await session.list_tools()

    # Converte o schema JSON das ferramentas MCP para FunctionDeclarations
    declaracoes = [
        types.FunctionDeclaration(
            name=t.name,
            description=t.description or "",
            parameters=t.inputSchema,
        )
        for t in tools_mcp.tools
    ]

    print(f"{COR_BOLD}🎯 Objetivo enviado ao Gemini + MCP:{COR_RESET} \"{objetivo}\"\n")
    mensagens: list[Any] = [objetivo]

    for passo in range(1, MAX_PASSOS + 1):
        print(f"{COR_CINZA}--- Passo LLM {passo}/{MAX_PASSOS} ---{COR_RESET}")
        resp = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=mensagens,
            config=types.GenerateContentConfig(
                system_instruction=(
                    "Você é um agente de vendas. Sempre consulte o estoque e calcule o frete "
                    "antes de chamar registrar_pedido. Responda em português de forma clara."
                ),
                tools=[types.Tool(function_declarations=declaracoes)],
            ),
        )

        if not resp.function_calls:
            print(f"\n{COR_VERDE}{COR_BOLD}[RESPOSTA LLM]{COR_RESET} {resp.text}")
            return

        mensagens.append(resp.candidates[0].content)
        partes_resposta = []

        for call in resp.function_calls:
            args = dict(call.args or {})
            if call.name == "registrar_pedido":
                valor = float(args.get("valor_total", 0))
                if valor > LIMITE_APROVACAO_AUTOMATICA:
                    if not pedir_aprovacao_humana(f"{call.name}({args})", valor):
                        retorno = {"sucesso": False, "erro": "Recusado pela aprovação humana."}
                        partes_resposta.append(
                            types.Part.from_function_response(name=call.name, response=retorno)
                        )
                        continue

            retorno = await chamar_ferramenta_mcp(session, call.name, args)
            partes_resposta.append(
                types.Part.from_function_response(name=call.name, response=retorno)
            )

        mensagens.append(types.Content(role="user", parts=partes_resposta))


async def main() -> None:
    usar_llm = "--llm" in sys.argv
    caminho_servidor = Path(__file__).parent / "mcp_server.py"

    # Configura o processo do Servidor MCP que vamos "plugar" via STDIO
    server_params = StdioServerParameters(
        command=sys.executable,
        args=[str(caminho_servidor)],
    )

    titulo_secao("ANALOGIC EP. 02 — CONECTANDO AO SERVIDOR MCP (O USB-C DA IA)")
    print(f"{COR_CINZA}Subindo servidor MCP em subprocesso via stdio: {caminho_servidor.name}{COR_RESET}")

    async with stdio_client(server_params) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            # 1. Handshake oficial do protocolo MCP
            await session.initialize()
            print(f"{COR_VERDE}✅ Conexão MCP estabelecida com sucesso!{COR_RESET}")

            # 2. Descoberta dinâmica de ferramentas (o cliente não sabia o que existia!)
            resposta_tools = await session.list_tools()
            print(f"\n{COR_BOLD}🔌 Ferramentas descobertas automaticamente via MCP ({len(resposta_tools.tools)}):{COR_RESET}")
            for tool in resposta_tools.tools:
                primeira_linha = (tool.description or "").strip().splitlines()[0]
                print(f"   • {COR_CORAL}{tool.name}{COR_RESET} — {primeira_linha}")

            if usar_llm:
                titulo_secao("MODO BÔNUS — AGENTE COM GEMINI REAL + MCP")
                await executar_modo_llm_gemini(
                    session,
                    "Quero comprar 2 pacotes de cafe_especial com entrega no CEP 06020-010.",
                )
                return

            # 3. Cenário 1: Loop ReAct completo dentro do limite automático
            titulo_secao("CENÁRIO 1 — LOOP REACT COMPLETO (ABAIXO DO LIMITE)")
            await executar_loop_react(
                session,
                objetivo="Quero comprar 2 pacotes de café especial para o CEP 06020-010.",
                produto_id="cafe_especial",
                quantidade=2,
                cep="06020-010",
            )

            # 4. Cenário 2: Trava Human-in-the-Loop (analogia do cartão corporativo!)
            titulo_secao("CENÁRIO 2 — ONDE O FREIO ENTRA (HUMAN-IN-THE-LOOP)")
            await executar_loop_react(
                session,
                objetivo="Quero comprar 10 máquinas de espresso para o escritório no CEP 06020-010.",
                produto_id="maquina_espresso",
                quantidade=10,
                cep="06020-010",
            )


if __name__ == "__main__":
    asyncio.run(main())
