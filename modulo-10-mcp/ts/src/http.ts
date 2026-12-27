/**
 * O servidor por Streamable HTTP, com token (o verificador esta em auth.ts).
 *
 *   node src/http.ts            -> http://127.0.0.1:3010/mcp
 *
 * Diferenca para o stdio: aqui o servidor e um processo que ja esta rodando, e qualquer um que
 * alcance a porta pode chamar. Por isso entram tres protecoes que o stdio nao precisava:
 *   - Host/Origin: so aceita localhost. Sem isso, uma pagina aberta no navegador poderia chamar o
 *     servidor local (DNS rebinding). O SDK nao confere sozinho em node:http puro.
 *   - Bearer token: quem e voce (auth.ts).
 *   - Escopo e audiencia: o que voce pode fazer, e se o token e mesmo para este servidor.
 *
 * Cada requisicao cria um McpServer novo (createMcpHandler chama a fabrica a cada vez): nada fica
 * guardado entre requisicoes, entao da para por varias copias atras de um balanceador.
 */

import { createServer } from "node:http";

import { localhostHostValidation, localhostOriginValidation, toNodeHandler } from "@modelcontextprotocol/node";
import { createMcpHandler, getOAuthProtectedResourceMetadataUrl, requireBearerAuth } from "@modelcontextprotocol/server";

import { criarVerificador, type Concessao } from "./auth.ts";
import { chamadosDoAmbiente, type Chamados } from "./chamados.ts";
import { ragHttp, type Rag } from "./rag.ts";
import { criarServidor } from "./servidor.ts";

export const PORTA = Number(process.env.PORTA ?? 3010);
export const URL_MCP = new URL(`http://127.0.0.1:${PORTA}/mcp`);
export const ESCOPO = "rag:ler";

/** Os tokens de desenvolvimento. Num servidor de verdade, isto e o servidor de autorizacao. */
export function tokensDev(): Record<string, Concessao> {
  const oitoHoras = Math.floor(Date.now() / 1000) + 8 * 3600;
  return {
    [process.env.MCP_TOKEN ?? "dev-rota-norte"]: {
      cliente: "dev", escopos: [ESCOPO], recurso: URL_MCP.href, expiraEm: oitoHoras,
    },
  };
}

/**
 * A aplicacao inteira como uma funcao Request -> Response (padrao web). Os testes chamam esta
 * funcao direto, sem abrir porta.
 */
export function criarApp(rag: Rag, tokens: Record<string, Concessao>, url: URL = URL_MCP, chamados?: Chamados) {
  const mcp = createMcpHandler(() => criarServidor(rag, chamados));
  const metadados = getOAuthProtectedResourceMetadataUrl(url);
  const portao = requireBearerAuth({
    verifier: criarVerificador(tokens),
    requiredScopes: [ESCOPO],
    resourceMetadataUrl: metadados,
    expectedResource: url,
  });

  async function fetch(request: Request): Promise<Response> {
    const caminho = new URL(request.url).pathname;
    if (caminho === new URL(metadados).pathname) {
      // RFC 9728: "eu sou este recurso, e estes servidores emitem tokens para mim".
      // Aqui a lista esta vazia porque os tokens sao fixos; em producao viria a URL do Keycloak etc.
      return Response.json({
        resource: url.href,
        authorization_servers: [],
        scopes_supported: [ESCOPO],
        bearer_methods_supported: ["header"],
      });
    }
    if (caminho !== url.pathname) return new Response("Nao encontrado", { status: 404 });
    const auth = await portao(request);
    if (auth instanceof Response) return auth; // 401 ou 403, com o desafio pronto
    return mcp.fetch(request, { authInfo: auth });
  }

  return { fetch, close: () => mcp.close() };
}

if (import.meta.main) {
  const app = criarApp(ragHttp(), tokensDev(), URL_MCP, chamadosDoAmbiente());
  const node = toNodeHandler(app);
  const hostOk = localhostHostValidation();
  const origemOk = localhostOriginValidation();
  createServer((req, res) => {
    if (!hostOk(req, res) || !origemOk(req, res)) return;
    void node(req, res);
  }).listen(PORTA, "127.0.0.1", () => {
    console.error(`rota-norte-rag no ar: ${URL_MCP.href}`);
    console.error(`token de desenvolvimento: ${process.env.MCP_TOKEN ?? "dev-rota-norte"}`);
  });
  process.on("SIGINT", async () => {
    await app.close();
    process.exit(0);
  });
}
