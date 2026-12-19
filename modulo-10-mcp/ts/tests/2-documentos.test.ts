/** TODO 2: cada documento como um resource. */

import { ProtocolError } from "@modelcontextprotocol/client";
import { expect, test } from "vitest";

import { criarServidor } from "../src/servidor.ts";
import { conectar, ragFalso } from "./falsos.ts";

test("o template aparece para o cliente", async () => {
  const cliente = await conectar(criarServidor(ragFalso().rag));
  const { resourceTemplates } = await cliente.listResourceTemplates();
  expect(resourceTemplates).toEqual([expect.objectContaining({ uriTemplate: "documento://{nome}", mimeType: "text/markdown" })]);
});

test("cada documento e listado", async () => {
  const cliente = await conectar(criarServidor(ragFalso().rag));
  const { resources } = await cliente.listResources();
  expect(resources.map((r) => [r.uri, r.name, r.mimeType])).toEqual([
    ["documento://equipes.md", "equipes.md", "text/markdown"],
    ["documento://sistemas.md", "sistemas.md", "text/markdown"],
    ["documento://seguranca.md", "seguranca.md", "text/markdown"],
  ]);
});

test("ler devolve o documento inteiro", async () => {
  const cliente = await conectar(criarServidor(ragFalso().rag));
  const { contents } = await cliente.readResource({ uri: "documento://sistemas.md" });
  expect(contents).toEqual([
    { uri: "documento://sistemas.md", mimeType: "text/markdown", text: "# Sistemas\n\n## Cofre\n\nCuidado pela Prisma." },
  ]);
});

test("documento que nao existe e erro do protocolo", async () => {
  const cliente = await conectar(criarServidor(ragFalso().rag));
  const erro = await cliente.readResource({ uri: "documento://nao-existe.md" }).catch((e) => e);
  expect(erro).toBeInstanceOf(ProtocolError);
  expect(erro.message).toMatch(/nao-existe/);
});

test("autocompleta o nome", async () => {
  const cliente = await conectar(criarServidor(ragFalso().rag));
  const { completion } = await cliente.complete({
    ref: { type: "ref/resource", uri: "documento://{nome}" },
    argument: { name: "nome", value: "s" },
  });
  expect(completion.values).toEqual(["sistemas.md", "seguranca.md"]);
});
