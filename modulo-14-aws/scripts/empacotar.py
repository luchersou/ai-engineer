"""Monta dist/lambda: o codigo de src/rag_aws + numpy para Linux ARM (a Lambda roda la). PRONTO.

    uv run python scripts/empacotar.py

O numpy tem partes em C: a versao instalada no seu Windows nao roda na Lambda. O uv baixa a roda
(wheel) certa para Linux ARM, sem Docker. manylinux_2_28: o runtime python3.12 da Lambda roda no
Amazon Linux 2023 (glibc 2.34), e o numpy 2.3+ so publica rodas ARM para glibc 2.28 ou mais nova. O boto3 ja vem no runtime da Lambda, mas numa versao
que pode ser antiga para o Bedrock: vai junto tambem.
"""

import shutil
import subprocess
from pathlib import Path

RAIZ = Path(__file__).parents[1]
DESTINO = RAIZ / "dist" / "lambda"

shutil.rmtree(DESTINO, ignore_errors=True)
subprocess.run(
    ["uv", "pip", "install", "--target", str(DESTINO), "--python-platform", "aarch64-manylinux_2_28",
     "--python-version", "3.12", "--only-binary", ":all:", "numpy>=2.3", "boto3>=1.40"],
    check=True,
)
shutil.copytree(RAIZ / "src" / "rag_aws", DESTINO / "rag_aws", ignore=shutil.ignore_patterns("__pycache__", "local.py", "indexar.py"))
tamanho = sum(f.stat().st_size for f in DESTINO.rglob("*") if f.is_file()) / 1024 / 1024
print(f"{DESTINO}: {tamanho:.0f} MB descompactado (limite da Lambda em zip: 250 MB)")
