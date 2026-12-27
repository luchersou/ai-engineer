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

Aqui não há servidor de autorização: os tokens são uma tabela fixa (`tokensDev` em [http.ts](ts/src/http.ts)). Os passos 1, 2 e 4 são de verdade; o 3 é você passando o token na mão. Trocar a tabela por um servidor de autorização de verdade muda só o verificador ([auth.ts](ts/src/auth.ts)): em vez de olhar a tabela, ele valida a assinatura de um JWT.

A última pergunta do passo 4 ("foi emitido para mim?") é a que mais se esquece. Sem ela, um servidor MCP malicioso que você conectou no mesmo cliente recebe um token e o reusa contra este servidor (*token passthrough*). Por isso o `AuthInfo` leva `resource`, e o `requireBearerAuth` compara com `expectedResource`.

### Lado a lado: cliente com SDK e cliente à mão

```ts
// cliente.ts (SDK)                               // cliente-cru.ts (à mão)
const c = new Client({ name, version });          const c = new ClienteCru("node", ["src/stdio.ts"]);
await c.connect(new StdioClientTransport(...));   await c.iniciar();
const { tools } = await c.listTools();            const { tools } = await c.requisitar("tools/list");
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
| Lista de sensíveis | escrita à mão (`SENSIVEIS`) | lida das anotações do servidor |
| Quando a tool muda | você muda o agente | o servidor muda, e o agente pega na próxima conexão |

Essa última linha é a razão de `sensiveis` ler as anotações: se as tools podem mudar sem você mexer no agente, uma lista escrita à mão fica velha sem ninguém perceber.

## O que foi feito

```
modulo-10-mcp/
  ts/                     o servidor MCP e os clientes (TypeScript, Node 24 roda .ts direto)
    src/rag.ts            o RAG visto pelo servidor: interface + cliente HTTP da ponte
    src/servidor.ts       as 3 primitivas: tool, resources e prompt
    src/auth.ts           o verificador de tokens
    src/chamados.ts       onde a tool abrir_chamado grava (opcional, ligada com MCP_ACOES=1)
    src/stdio.ts          servidor por stdio
    src/http.ts           servidor por HTTP, com Host/Origin, token, escopo e audiência
    src/cliente.ts        cliente com o SDK
    src/cliente-cru.ts    cliente à mão, JSON-RPC puro
  py/                     o lado Python
    src/ponte/            a busca do módulo 6 em 3 rotas HTTP (FastAPI)
    src/agente_mcp/       o agente do módulo 9 com a busca vinda do MCP
    tests/servidor_falso.py   um servidor MCP em Python (FastMCP), para comparar com o TS
```

Decisões que valem revisar:

| Arquivo | Decisão |
|---|---|
| [servidor.ts](ts/src/servidor.ts) | Falha na busca volta com `isError: true`, para o modelo reagir. Documento que não existe é erro do protocolo |
| [servidor.ts](ts/src/servidor.ts) | Os documentos são um template com lista e autocompletar, não um resource por arquivo escrito à mão |
| [auth.ts](ts/src/auth.ts) | A tabela é consultada com `Object.hasOwn`: sem isso, um token chamado `constructor` acharia algo no protótipo do objeto |
| [cliente-cru.ts](ts/src/cliente-cru.ts) | Cada resposta é casada com o pedido pelo `id`, porque elas podem chegar fora de ordem |
| [ferramentas.py](py/src/agente_mcp/ferramentas.py) | Toda tool pede aprovação, menos a que declara `readOnlyHint: true` |
| [chamados.ts](ts/src/chamados.ts) | Uma fila grava um chamado por vez, para dois pedidos juntos não pegarem o mesmo número |

`py/tests/test_2_servidor_ts.py` é o teste de integração: Python falando com o servidor TypeScript de verdade.

O agente usa o `create_agent` pronto, e não o grafo do módulo 9, porque aqui o assunto é de onde vêm as tools.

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

## Para revisar

O protocolo foi conferido aqui, com a ponte e os dois servidores no ar. O que depende do modelo (Claude Code, `agente-mcp`) está marcado.

**O que passa pelo fio?** `node src/cliente-cru.ts --fio "RN-6305"`:

```
-> {"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25",...}}
<- {"result":{"protocolVersion":"2025-11-25","capabilities":{"tools":...,"resources":...,"prompts":...}},...}
-> {"jsonrpc":"2.0","method":"notifications/initialized"}
-> {"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}
```

O `notifications/initialized` não tem `id` porque é um aviso: ninguém vai responder. O `id` existe para casar a resposta com o pedido.

**O mesmo servidor falou duas versões?** Sim. O cliente cru mostra "2025-11-25", e o do SDK, "era modern". Se o `http.ts` precisasse guardar sessão, teria que manter um servidor por `Mcp-Session-Id` na memória, e o balanceador teria que mandar cada cliente sempre para a mesma cópia.

**E um `console.log` no servidor stdio?** Ele escreve no canal do protocolo, e o cliente recebe uma linha que não é JSON. O `console.error` vai para o stderr e não atrapalha.

**A ponte caiu. O que o modelo vê?** "A busca falhou: ...", como resultado da tool. Ele pode avisar a pessoa ou tentar de novo. (Reação do modelo: não medida.)

**Um servidor que só escuta em 127.0.0.1 precisa conferir o Host?** Precisa. Uma página aberta no seu navegador pode apontar o próprio domínio para 127.0.0.1 (*DNS rebinding*) e falar com o servidor. Medido:

| Requisição | Resposta |
|---|---|
| `curl -i -X POST localhost:3010/mcp` | `401`, com `resource_metadata` e `scope="rag:ler"` no `WWW-Authenticate` |
| a mesma, com `-H "Host: evil.com"` | `403 Invalid Host: evil.com`, antes de olhar o token |

No `resource_metadata`, `authorization_servers` vem vazio: aqui ninguém emite tokens. Num servidor de verdade, é ali que o cliente descobre onde fazer login.

**Uma tool `apagar_tudo` com `readOnlyHint=True` pede aprovação?** Não, e esse é o limite das anotações: é o **servidor** falando dele mesmo. Para um servidor que não é seu, a lista do que roda sem pedir tem que ser sua, escrita no agente e revisada quando o servidor muda.

**E uma `description` vaga?** É o mesmo problema do módulo 2, só que agora em todos os hosts de uma vez. Ela é a única coisa que o modelo sabe da tool.

### A tool `abrir_chamado` no servidor

Com `MCP_ACOES=1`, o servidor stdio oferece também uma tool que **muda** alguma coisa (`destructiveHint: true`), e o agente troca a local por ela.

- **A gravação fica no servidor.** Se cada agente gravasse o seu, haveria dois CH-0001.
- **A aprovação fica no host.** Só ele tem uma pessoa para perguntar. Como a tool não declara `readOnlyHint`, ela pede aprovação sem ninguém mexer no agente.
- **Desligada por padrão**: quem conecta só para buscar não ganha uma ação de brinde.

## Próximo passo

Módulo 11 (memória e contexto): o agente lembra da conversa (checkpoint do módulo 9), mas não lembra da pessoa entre conversas. E as tools MCP ocupam contexto a cada chamada: o que entra, em que ordem, e o que o cache de prompt economiza.
