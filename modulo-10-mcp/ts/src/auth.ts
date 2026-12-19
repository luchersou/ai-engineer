/**
 * Quem pode chamar o servidor HTTP.
 *
 * No OAuth do MCP o servidor e so o "resource server": ele NAO emite tokens, so confere os que
 * chegam. Quem emite e um servidor de autorizacao (Auth0, Keycloak, Entra, Cognito...). O fluxo:
 *
 *   1. cliente -> POST /mcp sem token            servidor -> 401 + WWW-Authenticate: resource_metadata=...
 *   2. cliente -> GET /.well-known/oauth-protected-resource/mcp   (RFC 9728: quem emite tokens daqui?)
 *   3. cliente -> servidor de autorizacao: login da pessoa (authorization code + PKCE), recebe o token
 *   4. cliente -> POST /mcp com Authorization: Bearer <token>   servidor -> confere -> responde
 *
 * Aqui nao ha servidor de autorizacao: os tokens sao uma tabela fixa (TOKENS_DEV em http.ts).
 * A conferencia e a mesma; so muda de onde vem a verdade (tabela aqui, assinatura JWT de verdade).
 */

import { OAuthError, OAuthErrorCode } from "@modelcontextprotocol/server";
import type { AuthInfo, OAuthTokenVerifier } from "@modelcontextprotocol/server";

export interface Concessao {
  cliente: string; // quem recebeu o token
  escopos: string[]; // o que pode fazer: "rag:ler"
  recurso: string; // para QUAL servidor o token foi emitido (a "audiencia", RFC 8707)
  expiraEm: number; // segundos desde 1970, como o `exp` de um JWT
}

/**
 * TODO 3: o verificador de tokens.
 *
 * Devolva { verifyAccessToken: async (token) => AuthInfo }, que:
 *   - token fora de `tokens`: lanca new OAuthError(OAuthErrorCode.InvalidToken, "mensagem").
 *     Tem que ser OAuthError: o SDK transforma em 401 com o desafio WWW-Authenticate. Qualquer
 *     outro erro vira 500, e o cliente nao sabe que precisa de outro token.
 *   - token conhecido: devolve o AuthInfo
 *       { token, clientId: cliente, scopes: escopos, expiresAt: expiraEm, resource: new URL(recurso) }
 *
 * Repare no que o verificador NAO faz: conferir escopo, validade e audiencia. Isso e do
 * requireBearerAuth (http.ts), que recebe `requiredScopes` e `expectedResource` e compara com o
 * que voce devolveu. O verificador so responde "de quem e este token e o que ele diz".
 *
 * Por que a audiencia importa: sem ela, um token emitido para OUTRO servidor MCP (que voce
 * conectou no mesmo cliente) passaria aqui. Esse servidor poderia pegar o token que recebeu e
 * usar contra este ("token passthrough"). A spec do MCP proibe aceitar token de outra audiencia.
 */
export function criarVerificador(tokens: Record<string, Concessao>): OAuthTokenVerifier {
  return {
    async verifyAccessToken(token: string): Promise<AuthInfo> {
      throw new Error("TODO 3: verifyAccessToken");
    },
  };
}
