/** Ja passa: o prompt pronto, o cliente HTTP da ponte e o servidor de pe sem os TODOs. */

import { describe, expect, test } from "vitest";

import { ragHttp } from "../src/rag.ts";
import { criarServidor, INSTRUCOES } from "../src/servidor.ts";
import { conectar, ragFalso } from "./falsos.ts";

describe("servidor", () => {
  test("sobe e se apresenta, mesmo com TODOs abertos", async () => {
    const cliente = await conectar(criarServidor(ragFalso().rag));
    expect(cliente.getServerVersion()?.name).toBe("rota-norte-rag");
    expect(cliente.getInstructions()).toBe(INSTRUCOES);
  });

  test("prompt resumir_documento anexa o documento inteiro", async () => {
    const cliente = await conectar(criarServidor(ragFalso().rag));
    const { prompts } = await cliente.listPrompts();
    expect(prompts.map((p) => p.name)).toContain("resumir_documento");

    const { messages } = await cliente.getPrompt({ name: "resumir_documento", arguments: { nome: "equipes.md" } });
    expect(messages[0].content).toMatchObject({
      type: "resource",
      resource: { uri: "documento://equipes.md", text: expect.stringContaining("Marcos") },
    });
    expect(messages[1].content).toMatchObject({ type: "text" });
  });

  test("prompt completa o nome do documento", async () => {
    const cliente = await conectar(criarServidor(ragFalso().rag));
    const { completion } = await cliente.complete({
      ref: { type: "ref/prompt", name: "resumir_documento" },
      argument: { name: "nome", value: "s" },
    });
    expect(completion.values).toEqual(["sistemas.md", "seguranca.md"]);
  });
});

describe("ponte", () => {
  test("sem a ponte no ar, o erro diz o que fazer", async () => {
    await expect(ragHttp("http://127.0.0.1:9").buscar("x", 1)).rejects.toThrow(/ponte nao respondeu/);
  });
});
