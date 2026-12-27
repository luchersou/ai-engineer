/** A tool que age: desligada por padrao, anunciada como destrutiva e gravada no servidor. */

import { mkdtemp, readFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";

import { expect, test } from "vitest";

import { chamadosEmArquivo } from "../src/chamados.ts";
import { criarServidor } from "../src/servidor.ts";
import { conectar, ragFalso } from "./falsos.ts";

const CHAMADO = { equipe: "Prisma", titulo: "RN-6305", descricao: "Pedido travado", prioridade: "alta" };

async function arquivoNovo() {
  return join(await mkdtemp(join(tmpdir(), "chamados-")), "estado", "chamados.jsonl");
}

test("sem `chamados`, o servidor so oferece a busca", async () => {
  const cliente = await conectar(criarServidor(ragFalso().rag));
  expect((await cliente.listTools()).tools.map((t) => t.name)).toEqual(["buscar_documentos"]);
});

test("anuncia que muda o mundo", async () => {
  const cliente = await conectar(criarServidor(ragFalso().rag, chamadosEmArquivo(await arquivoNovo())));
  const tool = (await cliente.listTools()).tools.find((t) => t.name === "abrir_chamado");
  expect(tool?.annotations).toMatchObject({ readOnlyHint: false, destructiveHint: true, idempotentHint: false });
});

test("grava no servidor e devolve o numero", async () => {
  const arquivo = await arquivoNovo();
  const cliente = await conectar(criarServidor(ragFalso().rag, chamadosEmArquivo(arquivo)));
  const r = await cliente.callTool({ name: "abrir_chamado", arguments: CHAMADO });
  expect(r.structuredContent).toEqual({ numero: "CH-0001" });
  expect(JSON.parse(await readFile(arquivo, "utf-8"))).toEqual({ numero: "CH-0001", ...CHAMADO });
});

test("pedidos ao mesmo tempo recebem numeros diferentes", async () => {
  const chamados = chamadosEmArquivo(await arquivoNovo());
  const numeros = await Promise.all([1, 2, 3].map(() => chamados.abrir(CHAMADO)));
  expect(numeros).toEqual(["CH-0001", "CH-0002", "CH-0003"]);
});

test("equipe que nao existe nao abre chamado", async () => {
  const arquivo = await arquivoNovo();
  const cliente = await conectar(criarServidor(ragFalso().rag, chamadosEmArquivo(arquivo)));
  const r = await cliente.callTool({ name: "abrir_chamado", arguments: { ...CHAMADO, equipe: "Financeiro" } });
  expect(r.isError).toBe(true);
  await expect(readFile(arquivo)).rejects.toThrow();
});
