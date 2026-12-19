/**
 * Um cliente MCP do zero, sem SDK: so processo filho, JSON e linhas.
 *
 *   node src/cliente-cru.ts "quem atende a Autopecas Sul?"
 *
 * MCP por stdio e JSON-RPC 2.0, uma mensagem por linha. Tres tipos de mensagem:
 *
 *   requisicao:  {"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}      espera resposta
 *   resposta:    {"jsonrpc":"2.0","id":1,"result":{...}}  ou  {"jsonrpc":"2.0","id":1,"error":{code,message}}
 *   notificacao: {"jsonrpc":"2.0","method":"notifications/initialized"}            sem id, sem resposta
 *
 * As respostas podem chegar FORA DE ORDEM. O `id` e o que liga cada resposta a sua requisicao.
 *
 * Este cliente fala a era "antiga" do protocolo (ate 2025-11-25), que comeca com um aperto de
 * mao: initialize. Na era 2026-07-28 nao ha initialize: cada requisicao leva versao e
 * capacidades no `_meta`. O SDK (cliente.ts) sabe as duas; este, so a primeira.
 */

import { spawn, type ChildProcessWithoutNullStreams } from "node:child_process";
import { createInterface } from "node:readline";
import { fileURLToPath } from "node:url";

export const VERSAO = "2025-11-25";

interface Pendente {
  resolve: (resultado: any) => void;
  reject: (erro: Error) => void;
}

export class ClienteCru {
  private processo: ChildProcessWithoutNullStreams;
  private proximoId = 1;
  private pendentes = new Map<number, Pendente>();
  /** Cada linha que passou pelo fio, para ver o protocolo acontecendo (--fio). */
  readonly fio: string[] = [];

  constructor(comando: string, args: string[]) {
    this.processo = spawn(comando, args, { stdio: ["pipe", "pipe", "pipe"] });
    createInterface({ input: this.processo.stdout }).on("line", (linha) => {
      this.fio.push(`<- ${linha}`);
      this.receber(linha);
    });
    this.processo.stderr.resume(); // o log do servidor; descartado para nao poluir a saida
    this.processo.on("exit", () => {
      for (const p of this.pendentes.values()) p.reject(new Error("O servidor fechou"));
      this.pendentes.clear();
    });
  }

  private escrever(mensagem: object): void {
    const linha = JSON.stringify(mensagem);
    this.fio.push(`-> ${linha}`);
    this.processo.stdin.write(linha + "\n");
  }

  /** PRONTO. Notificacao: sem id, ninguem responde. */
  notificar(method: string, params?: object): void {
    this.escrever({ jsonrpc: "2.0", method, ...(params && { params }) });
  }

  /**
   * TODO 4 (parte 1): manda uma requisicao e devolve uma Promise com o `result` da resposta.
   *
   *   - pegue um id novo (this.proximoId++);
   *   - guarde { resolve, reject } em this.pendentes com esse id;
   *   - escreva {"jsonrpc":"2.0", id, method, params}.
   *
   * Quem resolve a Promise e o `receber`, quando a resposta com o mesmo id chegar.
   */
  requisitar(method: string, params: object = {}): Promise<any> {
    return Promise.reject(new Error("TODO 4: requisitar"));
  }

  /**
   * TODO 4 (parte 2): trata uma linha que chegou do servidor.
   *
   *   - JSON.parse na linha.
   *   - Tem `id` e esta em this.pendentes (e uma resposta): tire de pendentes e
   *       - com `error`: reject(new Error(`${error.code}: ${error.message}`))
   *       - senao: resolve(result)
   *   - Qualquer outra coisa (notificacao do servidor, como um log): ignore.
   *
   * O servidor tambem pode MANDAR requisicoes (sampling, elicitation, roots/list). Este cliente
   * nao declarou nenhuma dessas capacidades no initialize, entao um servidor correto nao manda.
   */
  receber(linha: string): void {
    // TODO 4
  }

  /**
   * TODO 5: o aperto de mao. Nada funciona antes dele.
   *
   *   1. requisitar("initialize", {
   *        protocolVersion: VERSAO,
   *        capabilities: {},                                   // o que ESTE cliente sabe fazer: nada extra
   *        clientInfo: { name: "cliente-cru", version: "0.1.0" },
   *      })
   *   2. A resposta traz o protocolVersion que o SERVIDOR escolheu. Se for diferente de VERSAO,
   *      este cliente nao sabe falar essa versao: feche (this.fechar()) e lance um Error que diga
   *      as duas versoes. (Um cliente de verdade aceitaria qualquer uma da lista que ele conhece.)
   *   3. notificar("notifications/initialized"): "recebi, pode comecar".
   *   4. Devolva o result do initialize (serverInfo, capabilities, instructions).
   */
  async iniciar(): Promise<any> {
    throw new Error("TODO 5: iniciar");
  }

  /** PRONTO. Fechar o stdin e o jeito educado de encerrar um servidor stdio. */
  fechar(): void {
    this.processo.stdin.end();
  }
}

if (import.meta.main) {
  const args = process.argv.slice(2);
  const pergunta = args.filter((a) => a !== "--fio").join(" ") || "Quem atende a Autopecas Sul?";
  const cliente = new ClienteCru(process.execPath, [fileURLToPath(new URL("./stdio.ts", import.meta.url))]);
  try {
    const info = await cliente.iniciar();
    console.log("servidor:", info.serverInfo.name, "| versao:", info.protocolVersion);
    console.log("capacidades:", Object.keys(info.capabilities).join(", "));

    const { tools } = await cliente.requisitar("tools/list");
    console.log("tools:", tools.map((t: any) => t.name));

    const resultado = await cliente.requisitar("tools/call", {
      name: "buscar_documentos",
      arguments: { consulta: pergunta, k: 3 },
    });
    console.log(`\nbuscar_documentos("${pergunta}"):\n`);
    for (const bloco of resultado.content) console.log(bloco.text);
  } finally {
    cliente.fechar();
    if (args.includes("--fio")) console.log("\n--- o que passou pelo fio ---\n" + cliente.fio.join("\n"));
  }
}
