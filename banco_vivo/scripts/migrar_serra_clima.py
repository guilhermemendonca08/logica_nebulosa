"""Migração única da issue #86: `tipo.serra` pede clima de montanha.

`tipo.serra` mede destino de serra no sentido turístico: relevo de montanha E clima de montanha. Se a temperatura
média do mês mais frio (`clima.temp_media_mensal`, medida) é de 20 °C ou mais, o destino tem o relevo, mas não o
clima: `tipo.serra` fica no máximo 4 (R1: "existe, mas é secundário"), e a nota de antes, com as mesmas fontes, vai
para `extra.serra_relevo` (o modelo ignora `extra.*`). O relevo continua contando em `tipo.natureza`.

A regra é automática (não há lista à mão) e o `validar.py` a confere. O script é idempotente: um destino que já
tem `extra.serra_relevo` não é mexido.

Uso (da pasta banco_vivo/):  python scripts/migrar_serra_clima.py [--simular]
"""
import argparse
import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comum import PASTA_DESTINOS, gravar_destino, ler_destino  # noqa: E402

TETO = 4
LIMITE_C = 20.0       # média do mês mais frio a partir da qual não há clima de serra
SESSAO = "migrar_serra_clima"


def mes_mais_frio(d):
    tm = (d["atributos"].get("clima.temp_media_mensal") or {}).get("valor")
    return min(tm) if tm else None


def migrar(d):
    """Aplica a regra ao destino d (in place). Devolve (antes, frio) ou None se nada mudou."""
    a = d["atributos"]
    r = a.get("tipo.serra") or {}
    frio = mes_mais_frio(d)
    if "extra.serra_relevo" in a or r.get("valor") is None or r["valor"] <= TETO or frio is None or frio < LIMITE_C:
        return None
    antes = r["valor"]
    a["extra.serra_relevo"] = copy.deepcopy(r)
    r["valor"] = TETO
    graus = f"{frio:.1f}".replace(".", ",")
    r["evidencia"] = (r.get("evidencia", "").rstrip() + f" Sem clima de serra (mês mais frio com média de "
                      f"{graus} °C, ≥ {LIMITE_C:.0f} °C): teto {TETO} em tipo.serra (issue #86); a nota do relevo "
                      f"({antes}) está em extra.serra_relevo.")
    r["sessao"] = SESSAO
    return antes, frio


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--simular", action="store_true", help="só mostra o que mudaria")
    args = ap.parse_args()
    mudados = 0
    for arq in sorted(PASTA_DESTINOS.glob("*.json")):
        d = ler_destino(arq.stem)
        res = migrar(d)
        if res is None:
            continue
        mudados += 1
        print(f"{d['id']}: tipo.serra {res[0]} -> {TETO} (mes mais frio {res[1]:.1f} C)")
        if not args.simular:
            gravar_destino(d)
    print(f"\n{mudados} destino(s) {'mudariam' if args.simular else 'migrados'}.")


if __name__ == "__main__":
    main()
