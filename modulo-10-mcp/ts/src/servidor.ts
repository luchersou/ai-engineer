/**
 * O servidor MCP da Rota Norte: as tres primitivas do protocolo em cima do RAG.
 *
 *   | Primitiva | Quem decide usar | Aqui                                           |
 *   |-----------|------------------|------------------------------------------------|
 *   | tool      | o MODELO         | buscar_documentos (TODO 1)                     |
 *   | resource  | o APP / a pessoa | documento://{nome}, um por arquivo (TODO 2)    |
 *   | prompt    | a PESSOA         | resumir_documento (pronto, para copiar o jeito)|
 *
 * Este arquivo nao sabe se vai rodar por stdio ou HTTP: quem escolhe e stdio.ts ou http.ts.
 * E nao sabe de onde vem a busca: recebe um `Rag` (a ponte, ou um falso nos testes).
 */

import { completable, McpServer, ResourceNotFoundError, ResourceTemplate } from "@modelcontextprotocol/server";
import * as z from "zod/v4";

import type { Rag } from "./rag.ts";

export const INSTRUCOES = `Documentos internos da Rota Norte Logistica: manuais, beneficios, contratos,
clientes, equipes, sistemas e codigos de erro. Use buscar_documentos com termos especificos (um nome,
um codigo, um assunto), uma busca por elo quando a pergunta liga varias coisas. Cite a referencia
entre colchetes, como vem no resultado.`;

export function criarServidor(rag: Rag): McpServer {
  const servidor = new McpServer({ name: "rota-norte-rag", version: "0.1.0" }, { instructions: INSTRUCOES });
  registrarBusca(servidor, rag);
  registrarDocumentos(servidor, rag);
  registrarPrompts(servidor, rag);
  return servidor;
}

// --- TODOs ---------------------------------------------------------------------------------

/**
 * TODO 1: a tool `buscar_documentos`.
 *
 *   servidor.registerTool("buscar_documentos", { ...config }, async ({ consulta, k }) => ({ ...resultado }))
 *
 * Config:
 *   - description: e o que o modelo le para decidir quando chamar. Diga O QUE tem nos documentos
 *     e COMO consultar (termos especificos). Compare com a do modulo 9 (ferramentas.py).
 *   - inputSchema: z.object com `consulta` (texto nao vazio) e `k` (inteiro de 1 a 10, padrao 4).
 *     Use .describe() em cada campo: vira a descricao do parametro no JSON Schema.
 *   - outputSchema: z.object({ trechos: z.array(z.object({ referencia, texto })) }).
 *   - annotations: { readOnlyHint: true, openWorldHint: false }. Diz ao cliente que a tool so le
 *     e nao fala com o mundo de fora. O agente da pasta py/ usa isso (TODO 6).
 *
 * Resultado:
 *   - content: UM bloco de texto com os trechos no formato do modulo 9, "[referencia]\ntexto",
 *     separados por linha em branco. Sem trechos: "Nada encontrado.".
 *   - structuredContent: { trechos }. O SDK confere contra o outputSchema antes de mandar.
 *   - Se rag.buscar lancar erro (ponte fora do ar): NAO lance. Devolva
 *     { content: [texto com "A busca falhou: " + mensagem], isError: true }.
 *     Erro de tool e resultado, nao excecao: assim o MODELO le o erro e pode reagir.
 */
function registrarBusca(servidor: McpServer, rag: Rag): void {
  // TODO 1. Enquanto estiver vazio, o servidor sobe, mas sem a tool.
}

/**
 * TODO 2: cada documento como um resource, pelo template `documento://{nome}`.
 *
 *   servidor.registerResource("documento", new ResourceTemplate("documento://{nome}", { list, complete }),
 *                             { description, mimeType: "text/markdown" }, ler)
 *
 *   - list: async () => ({ resources: [...] }), um item por nome de rag.documentos():
 *     { uri: `documento://${nome}`, name: nome, mimeType: "text/markdown" }.
 *     Sem `list`, o template existe mas nenhum documento aparece em resources/list.
 *   - complete: { nome: async (parcial) => nomes que comecam com `parcial` }. E o autocompletar
 *     que o cliente mostra quando a pessoa digita o nome.
 *   - ler: async (uri, { nome }) => ({ contents: [{ uri: uri.href, mimeType: "text/markdown", text }] }),
 *     com text = await rag.documento(String(nome)).
 *     Se vier null, lance new ResourceNotFoundError(uri.href). Aqui e excecao mesmo: quem pediu
 *     o resource foi o app, e o protocolo tem um erro proprio para isso.
 *
 * Por que resource e nao mais uma tool: o documento inteiro e CONTEXTO que a pessoa escolhe anexar
 * (no Claude Desktop, pelo "+"), nao uma acao que o modelo decide tomar.
 */
function registrarDocumentos(servidor: McpServer, rag: Rag): void {
  // TODO 2. Enquanto estiver vazio, o servidor sobe, mas sem resources.
}

// --- Pronto ---------------------------------------------------------------------------------

/**
 * PRONTO. Um prompt e um modelo de mensagem que a PESSOA escolhe (no Claude Code, vira
 * /mcp__rota-norte__resumir_documento). Este anexa o documento inteiro como resource embutido,
 * e o argumento `nome` tem autocompletar (`completable`).
 */
function registrarPrompts(servidor: McpServer, rag: Rag): void {
  servidor.registerPrompt(
    "resumir_documento",
    {
      title: "Resumir um documento",
      description: "Resume um documento interno em topicos, para quem vai ler pela primeira vez",
      argsSchema: z.object({
        nome: completable(z.string().describe("Arquivo em documentos/"), async (parcial) =>
          (await rag.documentos()).filter((n) => n.startsWith(parcial)),
        ),
      }),
    },
    async ({ nome }) => {
      const texto = (await rag.documento(nome)) ?? `(o documento ${nome} nao existe)`;
      return {
        messages: [
          {
            role: "user",
            content: { type: "resource", resource: { uri: `documento://${nome}`, mimeType: "text/markdown", text: texto } },
          },
          {
            role: "user",
            content: {
              type: "text",
              text: "Resuma o documento acima em ate 7 topicos curtos. Destaque prazos, valores e quem procurar.",
            },
          },
        ],
      };
    },
  );
}
