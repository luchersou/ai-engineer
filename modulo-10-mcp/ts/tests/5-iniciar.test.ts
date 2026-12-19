/** TODO 5: o aperto de mao. */

import { fileURLToPath } from "node:url";

import { afterEach, expect, test } from "vitest";

import { ClienteCru, VERSAO } from "../src/cliente-cru.ts";

const ECO = fileURLToPath(new URL("./servidor-eco.ts", import.meta.url));
let cliente: ClienteCru;

afterEach(() => cliente?.fechar());

test("initialize, depois initialized, e devolve quem e o servidor", async () => {
  cliente = new ClienteCru(process.execPath, [ECO]);
  const info = await cliente.iniciar();
  expect(info).toMatchObject({ protocolVersion: VERSAO, serverInfo: { name: "eco" }, instructions: "Repete o que recebe." });
  expect(info.capabilities).toHaveProperty("tools");

  const enviadas = cliente.fio.filter((l) => l.startsWith("->")).map((l) => JSON.parse(l.slice(3)));
  expect(enviadas[0]).toMatchObject({
    method: "initialize",
    params: { protocolVersion: VERSAO, capabilities: {}, clientInfo: { name: "cliente-cru" } },
  });
  expect(enviadas[1]).toEqual({ jsonrpc: "2.0", method: "notifications/initialized" });

  const { tools } = await cliente.requisitar("tools/list");
  expect(tools.map((t: any) => t.name)).toEqual(["eco"]);
});

test("versao que o cliente nao fala: recusa em vez de seguir", async () => {
  cliente = new ClienteCru(process.execPath, [ECO]);
  // Finge que o servidor respondeu outra versao: troca a resposta antes de chegar ao iniciar.
  const original = cliente.receber.bind(cliente);
  cliente.receber = (linha) => original(linha.replace(`"protocolVersion":"${VERSAO}"`, '"protocolVersion":"1999-01-01"'));
  await expect(cliente.iniciar()).rejects.toThrow(/1999-01-01/);
  expect(cliente.fio.some((l) => l.includes("notifications/initialized"))).toBe(false);
});
