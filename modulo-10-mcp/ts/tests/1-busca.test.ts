/** TODO 1: a tool buscar_documentos. */

import { expect, test } from "vitest";

import { criarServidor } from "../src/servidor.ts";
import { conectar, ragFalso, ragQuebrado } from "./falsos.ts";

async function busca() {
  const cliente = await conectar(criarServidor(ragFalso().rag));
  const { tools } = await cliente.listTools();
  const tool = tools.find((t) => t.name === "buscar_documentos");
  expect(tool, "a tool buscar_documentos nao foi registrada").toBeDefined();
  return tool!;
}

test("o modelo ve descricao, parametros e o que a tool devolve", async () => {
  const tool = await busca();
  expect(tool.description!.length).toBeGreaterThan(40);
  expect(tool.inputSchema.required).toEqual(["consulta"]); // k tem padrao, entao e opcional
  const props = tool.inputSchema.properties as Record<string, any>;
  expect(props.consulta.description).toBeTruthy();
  expect(props.k).toMatchObject({ type: "integer", minimum: 1, maximum: 10, default: 4 });
  expect(tool.outputSchema?.properties).toHaveProperty("trechos");
});

test("anuncia que so le", async () => {
  const tool = await busca();
  expect(tool.annotations).toMatchObject({ readOnlyHint: true, openWorldHint: false });
});

test("devolve texto para o modelo e dados para o programa", async () => {
  const { rag, consultas } = ragFalso([
    { referencia: "equipes.md, Prisma", texto: "Liderada por Marcos." },
    { referencia: "sistemas.md, Cofre", texto: "Cuidado pela Prisma." },
  ]);
  const cliente = await conectar(criarServidor(rag));
  const r = await cliente.callTool({ name: "buscar_documentos", arguments: { consulta: "Prisma" } });

  expect(consultas).toEqual([["Prisma", 4]]); // k padrao
  expect(r.isError).toBeFalsy();
  expect(r.content).toEqual([
    { type: "text", text: "[equipes.md, Prisma]\nLiderada por Marcos.\n\n[sistemas.md, Cofre]\nCuidado pela Prisma." },
  ]);
  expect(r.structuredContent).toEqual({ trechos: [
    { referencia: "equipes.md, Prisma", texto: "Liderada por Marcos." },
    { referencia: "sistemas.md, Cofre", texto: "Cuidado pela Prisma." },
  ] });
});

test("sem resultado, diz que nao achou", async () => {
  const cliente = await conectar(criarServidor(ragFalso([]).rag));
  const r = await cliente.callTool({ name: "buscar_documentos", arguments: { consulta: "xyz", k: 2 } });
  expect(r.content).toEqual([{ type: "text", text: "Nada encontrado." }]);
  expect(r.structuredContent).toEqual({ trechos: [] });
});

test("argumento invalido volta como erro de tool, sem chamar a busca", async () => {
  const { rag, consultas } = ragFalso();
  const cliente = await conectar(criarServidor(rag));
  const r = await cliente.callTool({ name: "buscar_documentos", arguments: { consulta: "x", k: 50 } });
  expect(r.isError).toBe(true);
  expect(consultas).toEqual([]);
});

test("ponte fora do ar: erro para o modelo ler, nao excecao", async () => {
  const cliente = await conectar(criarServidor(ragQuebrado));
  const r = await cliente.callTool({ name: "buscar_documentos", arguments: { consulta: "Prisma" } });
  expect(r.isError).toBe(true);
  expect((r.content as any)[0].text).toMatch(/^A busca falhou: .*ponte/);
});
