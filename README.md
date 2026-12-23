# Analogic Ep. 02 — Agente de IA + MCP em Python (do Zero)

Projeto enxuto, real e 100% funcional para demonstrar na prática:
1. Um **Servidor MCP real** (`mcp_server.py`) usando o SDK oficial `mcp` (`FastMCP`), expondo 3 ferramentas de uma cafeteria/loja fictícia (`consultar_estoque`, `calcular_frete` e `registrar_pedido`).
2. Um **Cliente MCP + Agente ReAct real** (`agent_client.py`) que se conecta ao servidor via protocolo **MCP (`stdio`)**, descobre as ferramentas dinamicamente (`session.list_tools()`), executa o ciclo **Pensar → Agir → Observar** e aplica uma trava de **Human-in-the-Loop** (a analogia do cartão corporativo!) para compras acima de `R$ 500,00`.

> **Pensado para gravar vídeo sem estresse:** por padrão o cliente roda o protocolo MCP 100% real com um cérebro didático local — ou seja, **não precisa de chave de API paga nem falha se a internet oscilar durante a gravação**. E, se você quiser plugar o Gemini real como cérebro do agente, o script já suporta a flag `--llm`!

---

## Passo a passo DESDE O ZERO (macOS / Linux / Windows)

### 1. Confira se tem Python 3.10+ instalado
No terminal:
```bash
python3 --version
```
*(No Windows, pode ser `python --version`. Se não tiver, baixe em https://www.python.org/downloads/)*

### 2. Entre na pasta do projeto e crie o ambiente virtual (`venv`)
```bash
cd 02_projeto_mcp_python
python3 -m venv .venv
```

### 3. Ative o ambiente virtual
- **macOS / Linux:**
  ```bash
  source .venv/bin/activate
  ```
- **Windows (PowerShell):**
  ```powershell
  .venv\Scripts\Activate.ps1
  ```

### 4. Instale o SDK oficial do MCP
```bash
pip install --upgrade pip
pip install -r requirements.txt
```

### 5. Rode o teste rápido (smoke test) antes de gravar
```bash
python test_smoke.py
```
Se aparecer `TUDO OK! Servidor e cliente MCP conversando perfeitamente.`, está pronto pra gravar!

### 6. Rode a demonstração ao vivo do vídeo
```bash
python agent_client.py
```

Você vai ver ao vivo no terminal:
1. O handshake real do protocolo MCP conectando `agent_client.py` ↔ `mcp_server.py`.
2. A descoberta automática das 3 ferramentas via `session.list_tools()` (*o "USB-C" plugando!*).
3. **Cenário 1 (fluxo automático):** *"Quero comprar 2 pacotes de café especial para o CEP 06020-010"* → o agente consulta estoque, calcula frete, vê que o total é baixo (`<= R$ 500`) e registra o pedido sozinho.
4. **Cenário 2 (freio Human-in-the-Loop):** *"Quero comprar 10 máquinas de espresso para o CEP 06020-010"* → o agente consulta estoque e frete, vê que o valor passa de `R$ 500` e **trava pedindo sua aprovação humana (`[s/n]`)** antes de chamar `registrar_pedido` via MCP!

---

## Bônus opcional: rodando com LLM real (Gemini)

Se quiser mostrar também com um modelo de IA decidindo as chamadas:
```bash
pip install google-genai
export GEMINI_API_KEY="sua-chave-aqui"
python agent_client.py --llm
```

---

## Como mostrar isso em 3–5 minutos no vídeo (cola rápida)

1. Abra `mcp_server.py` (zoom 150%) e mostre apenas os 3 `@mcp.tool()` — destaque que o servidor não sabe qual IA vai chamá-lo.
2. Abra `agent_client.py` e mostre `stdio_client`, `session.list_tools()` e a constante `LIMITE_APROVACAO_AUTOMATICA = 500.0`.
3. Rode `python agent_client.py` no terminal e narre cada etapa `[PENSAR]`, `[AGIR via MCP]`, `[OBSERVAR]` e o momento em que o freio humano dispara no Cenário 2!
