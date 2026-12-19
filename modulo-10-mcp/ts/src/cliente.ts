/**
 * Cliente MCP com o SDK. PRONTO. Compare com cliente-cru.ts, que faz o mesmo na mao.
 *
 *   node src/cliente.ts "quem atende a Autopecas Sul?"            # sobe o servidor por stdio
 *   node src/cliente.ts --http "quem atende a Autopecas Sul?"     # usa o servidor http ja rodando
 *
 * O cliente e a parte que mora dentro do "host" (Claude Desktop, Claude Code, o agente da pasta
 * py/). O host cria UM cliente por servidor e e ele quem decide o que fazer com tools, resources
 * e prompts: as tools vao para o modelo; resources e prompts, para a pessoa escolher.
 */

import { fileURLToPath } from "node:url";

import { Client, StreamableHTTPClientTransport } from "@modelcontextprotocol/client";
import { StdioClientTransport } from "@modelcontextprotocol/client/stdio";

const args = process.argv.slice(2);
const http = args.includes("--http");
const pergunta = args.filter((a) => a !== "--http").join(" ") || "Quem atende a Autopecas Sul?";

// mode "auto": tenta a era nova do protocolo (2026-07-28, sem initialize) e cai para a antiga
// se o servidor nao souber. O cliente-cru.ts fala so a antiga, com initialize.
const cliente = new Client({ name: "cliente-sdk", version: "0.1.0" }, { versionNegotiation: { mode: "auto" } });

const transporte = http
  ? new StreamableHTTPClientTransport(new URL(process.env.MCP_URL ?? "http://127.0.0.1:3010/mcp"), {
      authProvider: { token: async () => process.env.MCP_TOKEN ?? "dev-rota-norte" },
    })
  : new StdioClientTransport({ command: process.execPath, args: [fileURLToPath(new URL("./stdio.ts", import.meta.url))] });

await cliente.connect(transporte);
console.log("servidor:", cliente.getServerVersion()?.name, "| era do protocolo:", cliente.getProtocolEra());
console.log("instrucoes:", cliente.getInstructions()?.split("\n")[0], "...");

const { tools } = await cliente.listTools();
console.log("\ntools:", tools.map((t) => `${t.name} ${JSON.stringify(t.annotations ?? {})}`));
const { resources } = await cliente.listResources();
console.log("resources:", resources.map((r) => r.uri));
const { prompts } = await cliente.listPrompts();
console.log("prompts:", prompts.map((p) => p.name));

console.log(`\nbuscar_documentos("${pergunta}"):\n`);
const resultado = await cliente.callTool({ name: "buscar_documentos", arguments: { consulta: pergunta, k: 3 } });
for (const bloco of resultado.content as { type: string; text?: string }[]) console.log(bloco.text);
if (resultado.isError) console.log("(a tool devolveu erro)");

await cliente.close();
