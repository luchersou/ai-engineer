"""A Lambda na sua maquina, atras de um servidor HTTP minimo que imita o API Gateway. PRONTO.

    uv run indexar && uv run local                       eco + palavras, nada da AWS
    uv run indexar --embedder local && EMBEDDER=local INDICE=estado/indice-local.npz uv run local
    curl -X POST localhost:8014/perguntar -d '{"pergunta": "Qual o ramal do suporte de TI?"}'

O servidor converte cada requisicao HTTP no evento que o API Gateway mandaria (payload 2.0) e
chama o mesmo handler(event, context) que roda na AWS. Com --evento, mostra o evento.
"""

import argparse
import base64
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def evento(metodo: str, caminho: str, corpo: bytes, cabecalhos: dict) -> dict:
    """O formato (resumido) do evento do API Gateway HTTP API. O corpo vai sempre em base64, para
    exercitar esse caso: na AWS, o API Gateway so codifica quando o conteudo nao parece texto."""
    return {
        "version": "2.0",
        "routeKey": f"{metodo} {caminho}",
        "rawPath": caminho,
        "headers": {k.lower(): v for k, v in cabecalhos.items()},
        "requestContext": {"http": {"method": metodo, "path": caminho, "sourceIp": "127.0.0.1"}},
        "body": base64.b64encode(corpo).decode() if corpo else None,
        "isBase64Encoded": bool(corpo),
    }


def main() -> None:
    args = argparse.ArgumentParser()
    args.add_argument("--porta", type=int, default=8014)
    args.add_argument("--evento", action="store_true", help="mostra o evento de cada requisicao")
    a = args.parse_args()
    os.environ.setdefault("INDICE", "estado/indice-palavras.npz")
    os.environ.setdefault("EMBEDDER", "palavras")
    os.environ.setdefault("GERADOR", "eco")

    from .handler import handler

    class Ponte(BaseHTTPRequestHandler):
        def _tratar(self) -> None:
            corpo = self.rfile.read(int(self.headers.get("content-length") or 0))
            ev = evento(self.command, self.path, corpo, dict(self.headers))
            if a.evento:
                print(json.dumps(ev, indent=2, ensure_ascii=False))
            r = handler(ev, None)
            dados = r["body"].encode("utf-8")
            self.send_response(r["statusCode"])
            for k, v in r["headers"].items():
                self.send_header(k, v)
            self.send_header("content-length", str(len(dados)))
            self.end_headers()
            self.wfile.write(dados)

        do_GET = do_POST = _tratar

    print(f"Lambda local em http://127.0.0.1:{a.porta} (GERADOR={os.environ['GERADOR']}, EMBEDDER={os.environ['EMBEDDER']})")
    ThreadingHTTPServer(("127.0.0.1", a.porta), Ponte).serve_forever()
