/**
 * O servidor por stdio.
 *
 * O cliente (Claude Code, Claude Desktop, o cliente-cru.ts) INICIA este processo e conversa pelo
 * stdin/stdout, uma mensagem JSON-RPC por linha. Por isso: NUNCA escreva no stdout aqui.
 * Um console.log no meio corrompe o protocolo. Log vai para o stderr (console.error).
 *
 *   node src/stdio.ts
 */

import { serveStdio } from "@modelcontextprotocol/server/stdio";

import { chamadosDoAmbiente } from "./chamados.ts";
import { ragHttp } from "./rag.ts";
import { criarServidor } from "./servidor.ts";

const rag = ragHttp();
const chamados = chamadosDoAmbiente(); // undefined, a menos que MCP_ACOES=1
const conexao = serveStdio(() => criarServidor(rag, chamados));
console.error("rota-norte-rag no ar (stdio). A busca vem da ponte em", process.env.PONTE_URL ?? "http://127.0.0.1:8010");

process.on("SIGINT", () => void conexao.close());
