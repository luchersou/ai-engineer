# Módulo 10: MCP (Model Context Protocol)

O agente do módulo 9 tinha a busca como uma função Python, colada nele. Se o Claude Code ou o Claude Desktop quisessem a mesma busca, alguém teria que reescrever a integração para cada um.

O MCP resolve isso com um protocolo: você escreve a busca **uma vez**, como um *servidor MCP*, e qualquer *host* que fale MCP a usa: o Claude Code, o Claude Desktop, o seu agente LangGraph ou um cliente de 100 linhas escrito à mão.

```
  Claude Desktop ─┐
  Claude Code ────┤  MCP (stdio ou HTTP)   ┌──────────────────────┐  HTTP   ┌─────────────────┐
  agente (py/) ───┼───────────────────────>│ servidor MCP (ts/)   │────────>│ ponte (py/)     │
  cliente-cru.ts ─┘                        │ tool, resource,      │         │ RAG do módulo 6 │
                                           │ prompt               │         │ (config MODULO_5)│
                                           └──────────────────────┘         └─────────────────┘
```

Por que uma ponte: a busca é Python e o servidor é TypeScript. Reescrever a busca em TS seria trabalho jogado fora. A ponte expõe a busca numa API HTTP de 3 rotas, e o servidor MCP só traduz MCP para essa API. É o caso mais comum na vida real: o servidor MCP é uma camada fina em cima de uma API que já existe.

## Conceito

### Host, cliente, servidor

| Peça | O que é | Aqui |
|---|---|---|
| **Host** | O app que a pessoa usa. Tem o modelo e decide o que fazer com cada coisa | Claude Desktop, Claude Code, o agente de `py/` |
| **Cliente** | Mora dentro do host. **Um por servidor**, mantém a conexão | `cliente.ts` (SDK), `cliente-cru.ts` (à mão), o `langchain-mcp-adapters` |
| **Servidor** | Expõe capacidades. Não sabe qual modelo está do outro lado | `servidor.ts` |

O servidor não chama o modelo, e o modelo não fala com o servidor. Quem fica no meio é o host: ele mostra as tools ao modelo, executa as chamadas que o modelo pede e devolve os resultados. É o loop do módulo 2, com o "executar" do outro lado de um protocolo.

### As três primitivas: quem decide usar

| Primitiva | Quem decide | Exemplo aqui | No Claude Code |
|---|---|---|---|
| **Tool** | o **modelo** | `buscar_documentos` | o modelo chama sozinho |
| **Resource** | o **app / a pessoa** | `documento://equipes.md` | `@rota-norte:documento://equipes.md` |
| **Prompt** | a **pessoa** | `resumir_documento` | `/mcp__rota-norte__resumir_documento` |

A pergunta para escolher é "quem decide que isso entra no contexto?". A busca é tool porque o modelo sabe quando precisa pesquisar. O documento inteiro é resource porque é a pessoa que diz "leia este aqui". O resumo é prompt porque é um atalho que a pessoa escolhe num menu.

### Erros: de tool ou do protocolo

```ts
// Erro de TOOL: resultado normal, o MODELO lê e pode reagir ("a busca falhou, vou tentar outro termo")
return { content: [{ type: "text", text: "A busca falhou: ..." }], isError: true };

// Erro do PROTOCOLO: exceção, o CLIENTE recebe (o modelo nem fica sabendo)
throw new ResourceNotFoundError(uri.href);
```

Argumento inválido (o `k: 50` que o schema não aceita) também volta como erro de tool: o SDK valida antes de chamar o seu código, e o modelo vê o motivo.

### Transportes: stdio e Streamable HTTP

| | stdio | Streamable HTTP |
|---|---|---|
| Quem inicia o servidor | o cliente, como processo filho | alguém antes; o servidor já está no ar |
| Quantos clientes | um | muitos |
| Mensagens | uma linha JSON por mensagem no stdin/stdout | `POST /mcp`, resposta em JSON (ou SSE, se houver progresso) |
| Autenticação | não precisa: quem iniciou é dono do processo | precisa: qualquer um que alcance a porta pode chamar |
| Uso típico | ferramentas locais (Claude Desktop, Claude Code) | servidores remotos, compartilhados |

Uma regra que quebra muito servidor stdio: **nada de `console.log`**. O stdout é o canal do protocolo; um log no meio vira uma "mensagem" inválida. Log vai para o stderr (`console.error`).

O mesmo `criarServidor` serve os dois transportes. Quem escolhe é `stdio.ts` ou `http.ts`.

### Duas eras do protocolo

O SDK v2 fala duas versões do protocolo, e o cliente negocia qual usar:

| | Até 2025-11-25 ("legacy") | 2026-07-28 ("modern") |
|---|---|---|
| Começo | `initialize` + `notifications/initialized` | nenhum: `server/discover` se quiser saber o que o servidor tem |
| Versão e capacidades | combinadas uma vez, no `initialize` | vão no `_meta` de **cada** requisição |
| Sessão HTTP | `Mcp-Session-Id`, o servidor guarda estado | não existe: cada requisição se basta |

O `cliente-cru.ts` fala a antiga (é a mais fácil de entender, e todo servidor ainda aceita). O `cliente.ts` usa `mode: "auto"`: tenta a nova e cai para a antiga. Rode os dois e compare a linha "era do protocolo".

A era nova existe por causa do HTTP: sem sessão, qualquer cópia do servidor atrás de um balanceador atende qualquer requisição. Por isso o `http.ts` cria um `McpServer` novo a cada requisição e não guarda nada entre elas.

### Autenticação (OAuth)

No MCP, o servidor HTTP é só o **resource server** do OAuth: ele confere tokens, não emite. Quem emite é um servidor de autorização (Keycloak, Auth0, Entra, Cognito). O fluxo completo:

```
1. cliente -> POST /mcp (sem token)
   servidor -> 401  WWW-Authenticate: Bearer resource_metadata=".../.well-known/oauth-protected-resource/mcp"
2. cliente -> GET  /.well-known/oauth-protected-resource/mcp      (RFC 9728: quem emite tokens para você?)
3. cliente -> servidor de autorização: login da pessoa no navegador (authorization code + PKCE), recebe o token
4. cliente -> POST /mcp  Authorization: Bearer <token>
   servidor -> confere: conhece o token? venceu? tem o escopo rag:ler? foi emitido PARA MIM?
```

Aqui não há servidor de autorização: os tokens são uma tabela fixa (`tokensDev` em [http.ts](ts/src/http.ts)). Os passos 1, 2 e 4 são de verdade; o 3 é você passando o token na mão. Trocar a tabela por um servidor de autorização de verdade muda só o verificador (TODO 3): em vez de olhar a tabela, ele valida a assinatura de um JWT.

A última pergunta do passo 4 ("foi emitido para mim?") é a que mais se esquece. Sem ela, um servidor MCP malicioso que você conectou no mesmo cliente recebe um token e o reusa contra este servidor (*token passthrough*). Por isso o `AuthInfo` leva `resource`, e o `requireBearerAuth` compara com `expectedResource`.

### Lado a lado: cliente com SDK e cliente à mão

```ts
// cliente.ts (SDK)                               // cliente-cru.ts (à mão)
const c = new Client({ name, version });          const c = new ClienteCru("node", ["src/stdio.ts"]);
await c.connect(new StdioClientTransport(...));   await c.iniciar();               // TODO 5
const { tools } = await c.listTools();            const { tools } = await c.requisitar("tools/list");  // TODO 4
await c.callTool({ name, arguments });            await c.requisitar("tools/call", { name, arguments });
```

O cliente à mão cabe em ~60 linhas e funciona. O que o SDK faz que ele não faz:

- negocia a era do protocolo e fala as duas;
- valida cada mensagem contra o schema e confere o `structuredContent` contra o `outputSchema`;
- segue a paginação (`nextCursor`) dos `list*` sozinho;
- tem timeout, cancelamento e progresso por requisição;
- responde requisições que o **servidor** manda (sampling, elicitation, roots);
- faz o fluxo OAuth inteiro no HTTP (descoberta, PKCE, refresh).

Escrever o cru uma vez serve para entender o protocolo. Para usar, o SDK.

### Lado a lado: tool local e tool MCP

| | Módulo 9 (tool local) | Este módulo (tool MCP) |
|---|---|---|
| Onde a tool roda | no processo do agente | em outro processo, talvez outra máquina e outra linguagem |
| Quem mais usa | ninguém | qualquer host MCP |
| Custo por chamada | uma chamada de função | uma mensagem JSON-RPC (stdio: ~ms; HTTP: uma ida e volta de rede) |
| Lista de sensíveis | escrita à mão (`SENSIVEIS`) | lida das anotações do servidor (TODO 6) |
| Quando a tool muda | você muda o agente | o servidor muda, e o agente pega na próxima conexão |

Essa última linha é a razão do TODO 6: se as tools podem mudar sem você mexer no agente, uma lista escrita à mão fica velha sem ninguém perceber.

## O que foi feito

```
modulo-10-mcp/
  ts/                     o servidor MCP e os clientes (TypeScript, Node 24 roda .ts direto)
    src/rag.ts            o RAG visto pelo servidor: interface + cliente HTTP da ponte
    src/servidor.ts       as 3 primitivas (TODOs 1 e 2; o prompt está pronto)
    src/auth.ts           o verificador de tokens (TODO 3)
    src/stdio.ts          servidor por stdio
    src/http.ts           servidor por HTTP, com Host/Origin, token, escopo e audiência
    src/cliente.ts        cliente com o SDK
    src/cliente-cru.ts    cliente à mão, JSON-RPC puro (TODOs 4 e 5)
  py/                     o lado Python
    src/ponte/            a busca do módulo 6 em 3 rotas HTTP (FastAPI)
    src/agente_mcp/       o agente do módulo 9 com a busca vinda do MCP (TODO 6)
    tests/servidor_falso.py   um servidor MCP em Python (FastMCP), para comparar com o TS
```

| # | Arquivo | O que fazer |
|---|---|---|
| 1 | [servidor.ts](ts/src/servidor.ts) | a tool `buscar_documentos`: schemas, anotações, resultado e erro |
| 2 | [servidor.ts](ts/src/servidor.ts) | os documentos como resources, por template, com lista e autocompletar |
| 3 | [auth.ts](ts/src/auth.ts) | o verificador de tokens |
| 4 | [cliente-cru.ts](ts/src/cliente-cru.ts) | `requisitar` e `receber`: casar cada resposta com a requisição pelo `id` |
| 5 | [cliente-cru.ts](ts/src/cliente-cru.ts) | `iniciar`: o aperto de mão |
| 6 | [ferramentas.py](py/src/agente_mcp/ferramentas.py) | quem pede aprovação, a partir das anotações MCP |

Os TODOs 1 a 3 são independentes; 4 vem antes de 5. O 6 é Python e não depende dos outros. `py/tests/test_2_servidor_ts.py` é o teste de integração: Python falando com o servidor TypeScript de verdade. Ele fica verde quando os TODOs 1 e 2 estiverem prontos.

Por que o agente usa o `create_agent` pronto em vez do grafo do módulo 9: para este módulo não depender dos TODOs de lá.

## Como rodar

Precisa de Node 24 ou mais novo (`node -v`) e do `uv`.

```bash
# TypeScript
cd ts
npm install
npm test                     # ou: npm test -- tests/1-busca.test.ts
npm run tipos                # confere os tipos (tsc)

# Python
cd py
uv sync
uv run pytest                # ou: uv run pytest tests/test_1_sensiveis.py
```

Os testes não precisam da ponte nem de chave: usam um RAG falso, um modelo falso e um servidor eco. Os testes do cliente cru sobem um processo de verdade e conversam com ele por stdio.

Com tudo de verdade (3 terminais):

```bash
cd py && uv run ponte                          # 1. a busca: http://127.0.0.1:8010/docs

cd ts && node src/cliente.ts "RN-6305"         # 2. cliente SDK (sobe o servidor stdio sozinho)
cd ts && node src/cliente-cru.ts --fio "RN-6305"   #    cliente cru, mostrando cada linha que passou

cd ts && node src/http.ts                      # 3. servidor HTTP em http://127.0.0.1:3010/mcp
cd ts && node src/cliente.ts --http "Prisma"

cd py && uv run agente-mcp "RN-6305 travou meu pedido. Abra um chamado para a equipe certa."
cd py && uv run agente-mcp --http "Quem atende a Autopeças Sul?"
```

O agente usa a Anthropic (`ant auth login` ou `ANTHROPIC_API_KEY`), com o modelo do módulo 9 (`RAG_MODELO` troca).

Para olhar o servidor por dentro, com interface: `npm run inspetor` (abre o MCP Inspector no navegador).

### No Claude Code

```bash
# stdio: o Claude Code sobe o servidor. Use o caminho absoluto.
claude mcp add rota-norte -- node C:/caminho/para/AI/modulo-10-mcp/ts/src/stdio.ts

# ou HTTP, com o servidor já rodando (node src/http.ts)
claude mcp add --transport http rota-norte http://127.0.0.1:3010/mcp --header "Authorization: Bearer dev-rota-norte"
```

Nos dois casos, a ponte precisa estar no ar. Dentro do Claude Code: `/mcp` mostra o servidor, `@rota-norte:documento://equipes.md` anexa um documento e `/mcp__rota-norte__resumir_documento` roda o prompt.

### No Claude Desktop

Em Settings > Developer > Edit Config (`claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "rota-norte": {
      "command": "node",
      "args": ["C:\\caminho\\para\\AI\\modulo-10-mcp\\ts\\src\\stdio.ts"]
    }
  }
}
```

Reinicie o Claude Desktop. A tool aparece no ícone de ferramentas, e os documentos, no "+" > rota-norte.

## O que testar

1. Rode `node src/cliente-cru.ts --fio "RN-6305"`. Ache no fio: o `initialize`, a versão que o servidor escolheu, as `capabilities` dele e o `id` de cada resposta. Por que o `notifications/initialized` não tem `id`?
2. Rode `node src/cliente.ts` e `node src/cliente-cru.ts`. Um diz "era modern", o outro "versão 2025-11-25". O mesmo servidor falou as duas. O que mudaria no `http.ts` se ele precisasse guardar uma sessão?
3. Ponha um `console.log("oi")` dentro do handler da tool em `servidor.ts` e rode o cliente cru. O que acontece? Troque por `console.error`.
4. Desligue a ponte (Ctrl+C) e peça uma busca pelo Claude Code. O que o modelo faz com o "A busca falhou"? Agora troque o `isError: true` por um `throw` e repita. Qual dos dois o modelo entende melhor?
5. Com `node src/http.ts` no ar, faça a requisição do passo 1 do fluxo OAuth com `curl -i -X POST http://127.0.0.1:3010/mcp`. Leia o `WWW-Authenticate` e siga o `resource_metadata`. Depois tente `-H "Host: evil.com"`. Por que um servidor que só escuta em 127.0.0.1 ainda precisa conferir o Host?
6. No TODO 6, as anotações são o **servidor** falando dele mesmo. Acrescente ao `py/tests/servidor_falso.py` uma tool `apagar_tudo` com `readOnlyHint=True` e rode `test_1_sensiveis.py`. O agente pede aprovação? (Depois, desfaça.) Como você protegeria o agente de um servidor que não é seu? (Pista: de quem você confia as anotações, e quem decide isso.)
7. Mude a `description` da `buscar_documentos` para algo vago ("busca coisas") e faça no Claude Code a mesma pergunta de antes. O modelo ainda chama a tool? Com que termos?
8. Desafio: acrescente uma tool `abrir_chamado` ao servidor MCP (com `destructiveHint: true`) e tire a local do agente. O que muda na aprovação? E onde o chamado deveria ser gravado: no servidor ou no agente?

## Próximo passo

Módulo 11 (memória e contexto): o agente lembra da conversa (checkpoint do módulo 9), mas não lembra da pessoa entre conversas. E as tools MCP ocupam contexto a cada chamada: o que entra, em que ordem, e o que o cache de prompt economiza.
