/**
 * O servidor por stdio. PRONTO.
 *
 * O cliente (Claude Code, Claude Desktop, o seu cliente) INICIA este processo e conversa pelo
 * stdin/stdout, uma mensagem JSON-RPC por linha. Por isso: NUNCA escreva no stdout aqui.
 * Um console.log no meio corrompe o protocolo. Log vai para o stderr (console.error).
 *
 *   node src/stdio.ts
 */

import { serveStdio } from "@modelcontextprotocol/server/stdio";

import { ragHttp } from "./rag.ts";
import { criarServidor } from "./servidor.ts";

const rag = ragHttp();
const conexao = serveStdio(() => criarServidor(rag));
console.error("rota-norte-rag no ar (stdio). A busca vem da ponte em", process.env.PONTE_URL ?? "http://127.0.0.1:8010");

process.on("SIGINT", () => void conexao.close());
