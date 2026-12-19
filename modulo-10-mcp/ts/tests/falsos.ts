/** Um RAG em memoria e um atalho para conectar um cliente do SDK a um servidor, sem processo. */

import { Client, InMemoryTransport } from "@modelcontextprotocol/client";
import type { McpServer } from "@modelcontextprotocol/server";

import type { Rag, Trecho } from "../src/rag.ts";

export const DOCUMENTOS: Record<string, string> = {
  "equipes.md": "# Equipes\n\n## Prisma\n\nLiderada por Marcos.",
  "sistemas.md": "# Sistemas\n\n## Cofre\n\nCuidado pela Prisma.",
  "seguranca.md": "# Seguranca\n\nUse capacete.",
};

export function ragFalso(trechos: Trecho[] = [{ referencia: "equipes.md, Prisma", texto: "Liderada por Marcos." }]) {
  const consultas: [string, number][] = [];
  const rag: Rag = {
    async buscar(consulta, k) {
      consultas.push([consulta, k]);
      return trechos.slice(0, k);
    },
    async documentos() {
      return Object.keys(DOCUMENTOS);
    },
    async documento(nome) {
      return DOCUMENTOS[nome] ?? null;
    },
  };
  return { rag, consultas };
}

export const ragQuebrado: Rag = {
  buscar: async () => {
    throw new Error("A ponte nao respondeu");
  },
  documentos: async () => [],
  documento: async () => null,
};

/** Cliente e servidor ligados por um "cano" em memoria (era 2025, com initialize). */
export async function conectar(servidor: McpServer): Promise<Client> {
  const [lado_cliente, lado_servidor] = InMemoryTransport.createLinkedPair();
  const cliente = new Client({ name: "teste", version: "0.0.0" });
  await servidor.connect(lado_servidor);
  await cliente.connect(lado_cliente);
  return cliente;
}
