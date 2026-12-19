/**
 * TODO 4: requisitar e receber. Sobe o servidor-eco.ts como processo de verdade.
 *
 * O aperto de mao (TODO 5) e feito aqui "na mao", para este teste nao depender dele.
 */

import { fileURLToPath } from "node:url";

import { afterEach, expect, test } from "vitest";

import { ClienteCru, VERSAO } from "../src/cliente-cru.ts";

const ECO = fileURLToPath(new URL("./servidor-eco.ts", import.meta.url));
let cliente: ClienteCru;

afterEach(() => cliente?.fechar());

async function conectado() {
  cliente = new ClienteCru(process.execPath, [ECO]);
  const info = await cliente.requisitar("initialize", {
    protocolVersion: VERSAO, capabilities: {}, clientInfo: { name: "teste", version: "0" },
  });
  cliente.notificar("notifications/initialized");
  return info;
}

test("a resposta do initialize chega", async () => {
  const info = await conectado();
  expect(info.serverInfo).toMatchObject({ name: "eco" });
});

test("ids crescem e cada mensagem e uma linha JSON-RPC", async () => {
  await conectado();
  await cliente.requisitar("tools/list");
  const enviadas = cliente.fio.filter((l) => l.startsWith("->")).map((l) => JSON.parse(l.slice(3)));
  expect(enviadas.map((m) => [m.jsonrpc, m.id, m.method])).toEqual([
    ["2.0", 1, "initialize"],
    ["2.0", undefined, "notifications/initialized"],
    ["2.0", 2, "tools/list"],
  ]);
});

test("chama uma tool", async () => {
  await conectado();
  const r = await cliente.requisitar("tools/call", { name: "eco", arguments: { texto: "oi" } });
  expect(r.content).toEqual([{ type: "text", text: "oi" }]);
});

test("respostas fora de ordem vao para a requisicao certa", async () => {
  await conectado();
  const lenta = cliente.requisitar("tools/call", { name: "eco", arguments: { texto: "lenta", demora: 300 } });
  const rapida = cliente.requisitar("tools/call", { name: "eco", arguments: { texto: "rapida" } });
  const chegou: string[] = [];
  lenta.then(() => chegou.push("lenta"));
  rapida.then(() => chegou.push("rapida"));
  const [l, r] = await Promise.all([lenta, rapida]);
  expect([l.content[0].text, r.content[0].text]).toEqual(["lenta", "rapida"]);
  expect(chegou).toEqual(["rapida", "lenta"]);
});

test("erro JSON-RPC vira Promise rejeitada com o codigo", async () => {
  await conectado();
  await expect(cliente.requisitar("tools/call", { name: "nao-existe", arguments: {} })).rejects.toThrow(/^-32602:/);
  await expect(cliente.requisitar("metodo/inventado")).rejects.toThrow(/^-32601:/);
});
