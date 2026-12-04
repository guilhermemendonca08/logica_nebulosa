"""Resumo do banco: destinos por status na fila e cobertura por atributo (% com valor não nulo).

Uso:  python scripts/relatorio.py            (texto em Markdown)
"""
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comum import PASTA_DESTINOS, ler_destino, ler_fila  # noqa: E402
from validar import CATALOGO  # noqa: E402


def main():
    fila = ler_fila()
    st = Counter(l["status"] for l in fila)
    print("### Fila por status\n")
    print("| status | destinos |\n|---|---|")
    for s in ("completo", "parcial", "em_andamento", "pendente", "descartado"):
        print(f"| {s} | {st.get(s, 0)} |")
    print(f"| **total** | {len(fila)} |\n")
    destinos = [ler_destino(p.stem) for p in sorted(PASTA_DESTINOS.glob("*.json"))]
    n = len(destinos)
    if not n:
        return
    print(f"### Cobertura por atributo ({n} destinos com arquivo)\n")
    print("| atributo | com valor | % | confiança média |\n|---|---|---|---|")
    extras = sorted({k for d in destinos for k in d["atributos"] if k.startswith("extra.")})
    for nome in sorted(CATALOGO) + extras:
        regs = [d["atributos"].get(nome) for d in destinos]
        com = [r for r in regs if r and r.get("valor") is not None]
        conf = sum(r["confianca"] for r in com) / len(com) if com else 0
        print(f"| `{nome}` | {len(com)} | {100 * len(com) / n:.0f}% | {conf:.2f} |")


if __name__ == "__main__":
    main()
