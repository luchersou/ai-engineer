/**
 * Onde os chamados ficam gravados: no SERVIDOR, um JSON por linha.
 *
 * Por que aqui e nao no agente: com a tool no servidor, qualquer host (Claude Code, o agente de py/)
 * abre chamados no mesmo lugar, com a mesma numeracao. Se cada agente gravasse o seu, haveria dois
 * CH-0001. A APROVACAO continua no host: so ele tem uma pessoa para perguntar.
 */

import { appendFile, mkdir, readFile } from "node:fs/promises";
import { dirname } from "node:path";
import { fileURLToPath } from "node:url";

export interface Chamado {
  equipe: string;
  titulo: string;
  descricao: string;
  prioridade: string;
}

export interface Chamados {
  /** Grava e devolve o numero: "CH-0001". */
  abrir(chamado: Chamado): Promise<string>;
}

export function chamadosEmArquivo(arquivo: string): Chamados {
  let fila: Promise<unknown> = Promise.resolve();

  async function gravar(chamado: Chamado): Promise<string> {
    await mkdir(dirname(arquivo), { recursive: true });
    const atual = await readFile(arquivo, "utf-8").catch((erro) => {
      if (erro.code === "ENOENT") return ""; // o primeiro chamado
      throw erro;
    });
    const numero = `CH-${String(atual.split("\n").filter(Boolean).length + 1).padStart(4, "0")}`;
    await appendFile(arquivo, JSON.stringify({ numero, ...chamado }) + "\n", "utf-8");
    return numero;
  }

  return {
    abrir(chamado) {
      // Um de cada vez: ler o total e gravar sao dois passos, e dois pedidos juntos pegariam o mesmo
      // numero. Vale para um processo; com varias copias do servidor, seria a sequencia de um banco.
      const vez = fila.then(() => gravar(chamado));
      fila = vez.catch(() => {});
      return vez;
    },
  };
}

/** Ligado com MCP_ACOES=1. */
export function chamadosDoAmbiente(): Chamados | undefined {
  if (process.env.MCP_ACOES !== "1") return undefined;
  const padrao = fileURLToPath(new URL("../estado/chamados.jsonl", import.meta.url));
  return chamadosEmArquivo(process.env.MCP_CHAMADOS ?? padrao);
}
