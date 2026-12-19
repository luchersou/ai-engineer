/**
 * O RAG, visto pelo servidor MCP. PRONTO.
 *
 * A busca de verdade e Python (modulo 6). Em vez de reescrever em TypeScript, a pasta `py/`
 * expoe essa busca numa API HTTP pequena (a "ponte"), e aqui so a chamamos.
 *
 * Por que uma interface: o servidor depende de `Rag`, nao da ponte. Nos testes entra um
 * `Rag` falso, em memoria, e nada de Python precisa estar rodando.
 */

export interface Trecho {
  referencia: string; // "equipes.md, Prisma": o que o modelo cita
  texto: string;
}

export interface Rag {
  buscar(consulta: string, k: number): Promise<Trecho[]>;
  /** Nomes dos arquivos em documentos/ (beneficios.html, equipes.md, ...). */
  documentos(): Promise<string[]>;
  /** O documento ja convertido para markdown, ou null se nao existir. */
  documento(nome: string): Promise<string | null>;
}

export const PONTE_URL = process.env.PONTE_URL ?? "http://127.0.0.1:8010";

export function ragHttp(base: string = PONTE_URL): Rag {
  async function pegar(caminho: string): Promise<Response> {
    let resposta: Response;
    try {
      resposta = await fetch(new URL(caminho, base));
    } catch (erro) {
      throw new Error(`A ponte nao respondeu em ${base}. Ela esta rodando? (cd py; uv run ponte)`, { cause: erro });
    }
    if (!resposta.ok && resposta.status !== 404) throw new Error(`A ponte respondeu ${resposta.status}`);
    return resposta;
  }

  return {
    async buscar(consulta, k) {
      const params = new URLSearchParams({ consulta, k: String(k) });
      return (await (await pegar(`/buscar?${params}`)).json()) as Trecho[];
    },
    async documentos() {
      return (await (await pegar("/documentos")).json()) as string[];
    },
    async documento(nome) {
      const resposta = await pegar(`/documentos/${encodeURIComponent(nome)}`);
      return resposta.status === 404 ? null : await resposta.text();
    },
  };
}
