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

  /** Notificacao: sem id, ninguem responde. */
  notificar(method: string, params?: object): void {
    this.escrever({ jsonrpc: "2.0", method, ...(params && { params }) });
  }

  /**
   * Manda uma requisicao e devolve uma Promise com o `result`. Quem resolve a Promise e o
   * `receber`, quando a resposta com o mesmo id chegar.
   */
  requisitar(method: string, params: object = {}): Promise<any> {
    const id = this.proximoId++;
    return new Promise((resolve, reject) => {
      this.pendentes.set(id, { resolve, reject }); // antes de escrever: a resposta pode vir rapido
      this.escrever({ jsonrpc: "2.0", id, method, params });
    });
  }

  /**
   * Trata uma linha que chegou do servidor: casa a resposta com a requisicao pelo `id`.
   *
   * O resto (notificacoes, como um log) e ignorado. O servidor tambem pode MANDAR requisicoes
   * (sampling, elicitation, roots/list), mas este cliente nao declarou essas capacidades no
   * initialize, entao um servidor correto nao manda.
   */
  receber(linha: string): void {
    const { id, result, error } = JSON.parse(linha);
    const pendente = this.pendentes.get(id);
    if (!pendente) return;
    this.pendentes.delete(id);
    if (error) pendente.reject(new Error(`${error.code}: ${error.message}`));
    else pendente.resolve(result);
  }

  /** O aperto de mao. Nada funciona antes dele. Devolve serverInfo, capabilities e instructions. */
  async iniciar(): Promise<any> {
    const info = await this.requisitar("initialize", {
      protocolVersion: VERSAO,
      capabilities: {}, // o que ESTE cliente sabe fazer: nada extra
      clientInfo: { name: "cliente-cru", version: "0.1.0" },
    });
    // O servidor responde com a versao que ELE escolheu. Um cliente de verdade aceitaria qualquer
    // uma da lista que conhece; este so conhece uma.
    if (info.protocolVersion !== VERSAO) {
      this.fechar();
      throw new Error(`O servidor fala ${info.protocolVersion}; este cliente so fala ${VERSAO}`);
    }
    this.notificar("notifications/initialized"); // "recebi, pode comecar"
    return info;
  }

  /** Fechar o stdin e o jeito educado de encerrar um servidor stdio. */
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
