/**
 * O servidor MCP da Rota Norte: as tres primitivas do protocolo em cima do RAG.
 *
 *   | Primitiva | Quem decide usar | Aqui                                           |
 *   |-----------|------------------|------------------------------------------------|
 *   | tool      | o MODELO         | buscar_documentos (e abrir_chamado, opcional)  |
 *   | resource  | o APP / a pessoa | documento://{nome}, um por arquivo             |
 *   | prompt    | a PESSOA         | resumir_documento                              |
 *
 * Este arquivo nao sabe se vai rodar por stdio ou HTTP: quem escolhe e stdio.ts ou http.ts.
 * E nao sabe de onde vem a busca: recebe um `Rag` (a ponte, ou um falso nos testes).
 */

import { completable, McpServer, ResourceNotFoundError, ResourceTemplate } from "@modelcontextprotocol/server";
import * as z from "zod/v4";

import type { Chamados } from "./chamados.ts";
import type { Rag } from "./rag.ts";

export const INSTRUCOES = `Documentos internos da Rota Norte Logistica: manuais, beneficios, contratos,
clientes, equipes, sistemas e codigos de erro. Use buscar_documentos com termos especificos (um nome,
um codigo, um assunto), uma busca por elo quando a pergunta liga varias coisas. Cite a referencia
entre colchetes, como vem no resultado.`;

export function criarServidor(rag: Rag, chamados?: Chamados): McpServer {
  const servidor = new McpServer({ name: "rota-norte-rag", version: "0.1.0" }, { instructions: INSTRUCOES });
  registrarBusca(servidor, rag);
  registrarDocumentos(servidor, rag);
  registrarPrompts(servidor, rag);
  if (chamados) registrarChamados(servidor, chamados);
  return servidor;
}

/**
 * A tool de busca. Quem decide chamar e o MODELO, e ele so tem a `description` para decidir:
 * por isso ela diz O QUE ha nos documentos e COMO consultar.
 */
function registrarBusca(servidor: McpServer, rag: Rag): void {
  servidor.registerTool(
    "buscar_documentos",
    {
      title: "Buscar nos documentos da Rota Norte",
      description:
        "Busca nos documentos internos da Rota Norte: manuais, beneficios, contratos, clientes, equipes, " +
        "sistemas e codigos de erro. Use termos especificos (um nome, um codigo, um assunto). Para " +
        "perguntas que ligam varias coisas, faca uma busca por vez.",
      // O SDK valida a entrada contra este schema ANTES de chamar o handler.
      inputSchema: z.object({
        consulta: z.string().min(1).describe("O que procurar, com termos especificos: 'RN-6305', 'reembolso de taxi'"),
        k: z.number().int().min(1).max(10).default(4).describe("Quantos trechos devolver"),
      }),
      outputSchema: z.object({
        trechos: z.array(z.object({ referencia: z.string(), texto: z.string() })),
      }),
      // So le e nao fala com o mundo de fora. O agente (py/) usa isto para decidir o que pede aprovacao.
      annotations: { readOnlyHint: true, openWorldHint: false },
    },
    async ({ consulta, k }) => {
      try {
        const trechos = await rag.buscar(consulta, k);
        const texto = trechos.map((t) => `[${t.referencia}]\n${t.texto}`).join("\n\n") || "Nada encontrado.";
        // `content` e para o modelo ler; `structuredContent`, para um programa usar sem interpretar texto.
        return { content: [{ type: "text", text: texto }], structuredContent: { trechos } };
      } catch (erro) {
        // Erro de tool e RESULTADO, nao excecao: assim o modelo le o motivo e pode reagir.
        return erroDeTool("A busca falhou", erro);
      }
    },
  );
}

function erroDeTool(contexto: string, erro: unknown) {
  const mensagem = erro instanceof Error ? erro.message : String(erro);
  return { content: [{ type: "text" as const, text: `${contexto}: ${mensagem}` }], isError: true };
}

/**
 * Cada documento como um resource. Por que nao mais uma tool: o documento inteiro e CONTEXTO que a
 * pessoa escolhe anexar (no Claude Desktop, pelo "+"), nao uma acao que o modelo decide tomar.
 */
function registrarDocumentos(servidor: McpServer, rag: Rag): void {
  servidor.registerResource(
    "documento",
    new ResourceTemplate("documento://{nome}", {
      // Sem `list`, o template existe mas nenhum documento aparece em resources/list.
      list: async () => ({
        resources: (await rag.documentos()).map((nome) => ({
          uri: `documento://${nome}`,
          name: nome,
          mimeType: "text/markdown",
        })),
      }),
      // O autocompletar que o cliente mostra enquanto a pessoa digita o nome.
      complete: { nome: async (parcial) => (await rag.documentos()).filter((n) => n.startsWith(parcial)) },
    }),
    { description: "Um documento interno da Rota Norte, inteiro, em markdown", mimeType: "text/markdown" },
    async (uri, { nome }) => {
      const texto = await rag.documento(String(nome));
      // Aqui e excecao mesmo: quem pediu foi o app, e o protocolo tem um erro proprio para isso.
      if (texto === null) throw new ResourceNotFoundError(uri.href);
      return { contents: [{ uri: uri.href, mimeType: "text/markdown", text: texto }] };
    },
  );
}

/**
 * A unica tool que MUDA alguma coisa. So existe se o servidor subir com `chamados` (MCP_ACOES=1).
 *
 * Por que desligada por padrao: quem conecta um servidor de busca nao espera que ele aja. As
 * anotacoes dizem o oposto das da busca, e e por elas que o agente pede aprovacao.
 */
function registrarChamados(servidor: McpServer, chamados: Chamados): void {
  servidor.registerTool(
    "abrir_chamado",
    {
      title: "Abrir chamado",
      description:
        "Abre um chamado para uma equipe de tecnologia da Rota Norte. Use so depois de confirmar nos " +
        "documentos qual equipe e a responsavel.",
      inputSchema: z.object({
        equipe: z.enum(["Atlas", "Prisma", "Sentinela"]).describe("A equipe responsavel pelo sistema"),
        titulo: z.string().min(1).describe("O problema em uma linha"),
        descricao: z.string().min(1).describe("O que aconteceu, com o codigo do erro e as fontes"),
        prioridade: z.enum(["baixa", "media", "alta"]),
      }),
      outputSchema: z.object({ numero: z.string() }),
      // idempotentHint false: chamar duas vezes abre dois chamados. O cliente nao deve repetir sozinho.
      annotations: { readOnlyHint: false, destructiveHint: true, idempotentHint: false, openWorldHint: false },
    },
    async (chamado) => {
      try {
        const numero = await chamados.abrir(chamado);
        return {
          content: [{ type: "text", text: `Chamado ${numero} aberto para a equipe ${chamado.equipe}.` }],
          structuredContent: { numero },
        };
      } catch (erro) {
        return erroDeTool("O chamado nao foi aberto", erro);
      }
    },
  );
}

/**
 * Um prompt e um modelo de mensagem que a PESSOA escolhe (no Claude Code, vira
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
