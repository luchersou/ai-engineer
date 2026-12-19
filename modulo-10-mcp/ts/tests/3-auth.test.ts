/**
 * TODO 3: o verificador de tokens, e o servidor HTTP inteiro em volta dele.
 *
 * Nenhuma porta e aberta: o cliente do SDK manda as requisicoes direto para a funcao `fetch` do app.
 */

import { Client, StreamableHTTPClientTransport } from "@modelcontextprotocol/client";
import { OAuthError } from "@modelcontextprotocol/server";
import { expect, test } from "vitest";

import { criarVerificador, type Concessao } from "../src/auth.ts";
import { criarApp } from "../src/http.ts";
import { ragFalso } from "./falsos.ts";

const URL_MCP = new URL("http://127.0.0.1:3010/mcp");
const DAQUI_A_UMA_HORA = Math.floor(Date.now() / 1000) + 3600;

const TOKENS: Record<string, Concessao> = {
  bom: { cliente: "ana", escopos: ["rag:ler"], recurso: URL_MCP.href, expiraEm: DAQUI_A_UMA_HORA },
  "sem-escopo": { cliente: "bia", escopos: ["outra:coisa"], recurso: URL_MCP.href, expiraEm: DAQUI_A_UMA_HORA },
  vencido: { cliente: "caio", escopos: ["rag:ler"], recurso: URL_MCP.href, expiraEm: 1_000_000_000 },
  "de-outro-servidor": {
    cliente: "dani", escopos: ["rag:ler"], recurso: "https://outro.exemplo.com/mcp", expiraEm: DAQUI_A_UMA_HORA,
  },
};

test("verificador: token conhecido vira AuthInfo", async () => {
  const info = await criarVerificador(TOKENS).verifyAccessToken("bom");
  expect(info).toEqual({ token: "bom", clientId: "ana", scopes: ["rag:ler"], expiresAt: DAQUI_A_UMA_HORA, resource: URL_MCP });
});

test("verificador: token desconhecido e OAuthError, nao um erro qualquer", async () => {
  const erro = await criarVerificador(TOKENS).verifyAccessToken("inventado").catch((e) => e);
  expect(erro).toBeInstanceOf(OAuthError);
  expect(erro.code).toBe("invalid_token");
});

function pedir(token?: string) {
  const app = criarApp(ragFalso().rag, TOKENS, URL_MCP);
  return app.fetch(
    new Request(URL_MCP, {
      method: "POST",
      headers: {
        "content-type": "application/json",
        accept: "application/json, text/event-stream",
        ...(token && { authorization: `Bearer ${token}` }),
      },
      body: JSON.stringify({ jsonrpc: "2.0", id: 1, method: "ping" }),
    }),
  );
}

test.each([
  [undefined, 401, "sem token"],
  ["inventado", 401, "token desconhecido"],
  ["vencido", 401, "token vencido"],
  ["de-outro-servidor", 401, "token emitido para outro servidor"],
  ["sem-escopo", 403, "token sem o escopo rag:ler"],
])("token %s -> %i (%s)", async (token, status, _motivo) => {
  const resposta = await pedir(token);
  expect(resposta.status).toBe(status);
  // O desafio aponta para os metadados: e assim que o cliente descobre onde pegar um token.
  expect(resposta.headers.get("www-authenticate")).toMatch(/oauth-protected-resource\/mcp/);
});

test("metadados do recurso (RFC 9728) sao publicos", async () => {
  const app = criarApp(ragFalso().rag, TOKENS, URL_MCP);
  const resposta = await app.fetch(new Request("http://127.0.0.1:3010/.well-known/oauth-protected-resource/mcp"));
  expect(await resposta.json()).toMatchObject({ resource: URL_MCP.href, scopes_supported: ["rag:ler"] });
});

test("com token bom, o cliente do SDK fala com o servidor (era nova, sem initialize)", async () => {
  const app = criarApp(ragFalso().rag, TOKENS, URL_MCP);
  const transporte = new StreamableHTTPClientTransport(URL_MCP, {
    fetch: (url, init) => app.fetch(new Request(url, init)),
    authProvider: { token: async () => "bom" },
  });
  const cliente = new Client({ name: "teste", version: "0.0.0" }, { versionNegotiation: { mode: "auto" } });
  await cliente.connect(transporte);
  expect(cliente.getProtocolEra()).toBe("modern");
  expect(cliente.getServerVersion()?.name).toBe("rota-norte-rag");
  await cliente.close();
});
