"""Gerador de carga: enche o painel do Grafana.

    uv run python experimentos/carga.py                    # 60 s contra http://localhost:8000
    uv run python experimentos/carga.py --segundos 300 --url http://localhost:8000

O que ele faz, de proposito:
  - varios clientes "educados" (X-Cliente diferente), cada um perguntando a cada ~3 s;
  - perguntas que se REPETEM, iguais ou com outras palavras. Com o limiar padrao (0,95) so as
    iguais acertam o cache: as reformulacoes ficam entre 0,73 e 0,83 com este embedding. Suba a
    API com CACHE_LIMIAR=0.8 e compare a taxa de acerto (e o risco de resposta errada);
  - um cliente "afobado", que manda uma rajada a cada 2 s: e ele que leva os 429.

Com o provedor eco:instavel na frente (o padrao do docker compose), uns 30% das geracoes caem
no fallback, e o painel de fallbacks se mexe.
"""

import argparse
import random
import threading
import time
from collections import Counter

import httpx

PERGUNTAS = [
    ["Qual o prazo de entrega para a Farmácias Vida?", "Em quanto tempo a Farmácias Vida recebe as entregas?"],
    ["Qual a multa por atraso nas entregas do Mercados Boa Praça?", "Quanto o Mercados Boa Praça cobra de multa por atraso?"],
    ["Qual o custo por entrega na filial de Recife?", "Quanto custa cada entrega em Recife?"],
    ["Qual filial tem mais avarias?", "Em qual filial acontecem mais avarias?"],
    ["Qual o valor máximo da diária de hotel em São Paulo?", "Até quanto posso pagar de hotel em São Paulo?"],
    ["Como falo com o suporte de TI?", "Qual o ramal do suporte de TI?"],
]

contagem: Counter = Counter()
trava = threading.Lock()


def perguntar(cliente: httpx.Client, quem: str, stream: bool) -> None:
    pergunta = random.choice(random.choice(PERGUNTAS))
    rota = "/perguntar/stream" if stream else "/perguntar"
    try:
        r = cliente.post(rota, json={"pergunta": pergunta}, headers={"X-Cliente": quem})
        chave = str(r.status_code)
        if stream and "event: erro" in r.text:
            chave += " (erro no stream)"
    except httpx.HTTPError as erro:
        chave = type(erro).__name__
    with trava:
        contagem[chave] += 1


def educado(url: str, quem: str, ate: float) -> None:
    with httpx.Client(base_url=url, timeout=120) as cliente:
        while time.time() < ate:
            perguntar(cliente, quem, stream=random.random() < 0.5)
            time.sleep(random.uniform(1.5, 4.5))


def afobado(url: str, ate: float) -> None:
    with httpx.Client(base_url=url, timeout=120) as cliente:
        while time.time() < ate:
            for _ in range(8):  # rajada maior que a capacidade do balde (5, por padrao)
                perguntar(cliente, "afobado", stream=False)
            time.sleep(2)


def main() -> None:
    args = argparse.ArgumentParser()
    args.add_argument("--url", default="http://localhost:8000")
    args.add_argument("--segundos", type=int, default=60)
    args.add_argument("--clientes", type=int, default=4)
    a = args.parse_args()

    ate = time.time() + a.segundos
    threads = [threading.Thread(target=educado, args=(a.url, f"cliente-{i}", ate)) for i in range(a.clientes)]
    threads.append(threading.Thread(target=afobado, args=(a.url, ate)))
    for t in threads:
        t.start()
    print(f"Carga por {a.segundos}s em {a.url}. Abra o Grafana: http://localhost:3000")
    while any(t.is_alive() for t in threads):
        time.sleep(5)
        with trava:
            print("  ", dict(sorted(contagem.items())))
    for t in threads:
        t.join()


if __name__ == "__main__":
    main()
