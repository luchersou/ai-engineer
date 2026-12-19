/** Um servidor stdio minimo, so para testar o cliente cru (TODOs 4 e 5) sem depender dos outros. */

import { McpServer } from "@modelcontextprotocol/server";
import { serveStdio } from "@modelcontextprotocol/server/stdio";
import * as z from "zod/v4";

serveStdio(() => {
  const servidor = new McpServer({ name: "eco", version: "1.0.0" }, { instructions: "Repete o que recebe." });
  servidor.registerTool(
    "eco",
    { description: "Repete o texto", inputSchema: z.object({ texto: z.string(), demora: z.number().default(0) }) },
    async ({ texto, demora }) => {
      await new Promise((r) => setTimeout(r, demora));
      return { content: [{ type: "text", text: texto }] };
    },
  );
  return servidor;
});
