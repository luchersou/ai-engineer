"""Dataset de instrucao para fine-tune de LLM (SFT). So o dataset: o treino nao cabe nesta maquina.

Treinar um LLM de 1 bilhao de parametros com LoRA ja pede uma GPU; em CPU levaria dias. O que
cabe aqui, e e o que mais se erra na pratica, e montar o dataset e a mascara da perda.
O README mostra o treino com `peft` + `trl`, para rodar no Colab.
"""

import json
from collections.abc import Callable
from pathlib import Path

from rag.tipos import Trecho

from .corpus import Pergunta
from .dados import montar_pares

SYSTEM = "Responda em uma frase, só com base na fonte. Se a fonte não responde, diga: Não encontrei isso nos documentos."
NAO_SEI = "Não encontrei isso nos documentos."
IGNORAR = -100  # o valor que o cross_entropy do PyTorch pula (ignore_index)


def para_mensagens(pergunta: str, fonte: str, resposta: str) -> dict:
    """Um exemplo no formato de chat que quase todo treinador aceita (JSONL, um por linha)."""
    return {
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": f"<fonte>\n{fonte}\n</fonte>\n\nPergunta: {pergunta}"},
            {"role": "assistant", "content": resposta},
        ]
    }


def montar_dataset(perguntas: list[Pergunta], trechos: list[Trecho]) -> list[dict]:
    """Dois exemplos por pergunta:

      - com o trecho certo -> a resposta de referencia
      - com o hard negative -> "Nao encontrei". Sem estes, o modelo aprende que a fonte SEMPRE
        responde, e inventa quando ela nao responde. E o erro classico de dataset de RAG.
    """
    saida = []
    for p, par in zip(perguntas, montar_pares(perguntas, trechos)):
        saida.append(para_mensagens(p.pergunta, par.positivo, p.resposta))
        saida.append(para_mensagens(p.pergunta, par.negativo, NAO_SEI))
    return saida


def renderizar(mensagem: dict) -> tuple[str, str]:
    """O "chat template": (cabecalho, corpo) de uma mensagem.

    Cada familia de modelo tem o seu (o do Llama usa <|start_header_id|>, o do Qwen usa
    <|im_start|>). Treinar com um template e usar com outro estraga o modelo em silencio. Na
    pratica: `tokenizer.apply_chat_template(...)` do proprio modelo. Este e um de brinquedo.
    O marcador de fim fica no CORPO: o modelo precisa aprender a parar.
    """
    return f"<|{mensagem['role']}|>\n", f"{mensagem['content']}<|fim|>\n"


def mascara_de_perda(mensagens: list[dict], tokenizar: Callable[[str], list[int]]) -> tuple[list[int], list[int]]:
    """(ids, rotulos) de uma conversa, com perda so no que o assistente escreve.

    Por que mascarar? Sem mascara, o modelo tambem e treinado a escrever o system e a pergunta
    do usuario, e a maior parte do sinal vai para decorar o prompt (aqui, o trecho da fonte).

    Por que o cabecalho do assistant fica de fora? Quem escreve "<|assistant|>" e o codigo que
    chama o modelo, nao o modelo. Ja o "<|fim|>" do corpo entra: e assim que ele aprende a parar.

    (Os treinadores deslocam os rotulos uma posicao, para prever o PROXIMO token. Isso e feito
    dentro do modelo; aqui o rotulo de cada posicao e o proprio token.)
    """
    ids, rotulos = [], []
    for m in mensagens:
        # Separados: tokenizados juntos, um token poderia cair metade no cabecalho, metade no corpo.
        cabecalho, corpo = (tokenizar(parte) for parte in renderizar(m))
        ids += cabecalho + corpo
        rotulos += [IGNORAR] * len(cabecalho)
        rotulos += corpo if m["role"] == "assistant" else [IGNORAR] * len(corpo)
    return ids, rotulos


def gravar_jsonl(exemplos: list[dict], caminho: Path) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in exemplos), encoding="utf-8")
