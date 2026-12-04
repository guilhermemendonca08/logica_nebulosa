"""Migração única da issue #80: `tipo.praia` mede praia de MAR.

Destino que só tem praia de rio, lago ou represa fica com `tipo.praia` no máximo 4 (R1: "existe, mas é
secundário"). A nota de antes, com as mesmas fontes, vai para `extra.praia_fluvial` (o modelo ignora `extra.*`).

A lista abaixo foi classificada à mão (2026-11-28), lendo a evidência de cada destino com `tipo.praia` > 4.
Ficaram de fora os que também têm praia de mar no município (ex.: Linhares, São Mateus, Paranaguá pela Ilha do
Mel, Lençóis Maranhenses por Atins e Caburé). Belém e Barcarena entram: Mosqueiro, Outeiro e Caripi são praias
de rio, na baía de água doce do Guajará/Marajó.

O script é idempotente: um destino que já tem `extra.praia_fluvial` não é mexido.

Uso (da pasta banco_vivo/):  python scripts/migrar_praia_fluvial.py [--simular]
"""
import argparse
import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comum import gravar_destino, ler_destino  # noqa: E402

TETO = 4
SESSAO = "migrar_praia_fluvial"
SO_PRAIA_FLUVIAL = [
    "AM-iranduba", "BA-paulo-afonso", "GO-aragarcas", "GO-uruacu", "MA-imperatriz", "MG-sao-francisco",
    "MG-tres-marias", "MT-barra-do-garcas", "PA-altamira", "PA-barcarena", "PA-belem", "PA-maraba",
    "PA-santarem", "PE-petrolina", "RR-boa-vista", "SP-avare", "SP-miguelopolis", "SP-panorama",
    "SP-pauliceia", "SP-pereira-barreto", "SP-presidente-epitacio", "SP-rosana", "TO-palmas",
]


def migrar(d):
    """Aplica a regra ao destino d (in place). Devolve (antes, depois) ou None se nada mudou."""
    a = d["atributos"]
    r = a.get("tipo.praia") or {}
    if "extra.praia_fluvial" in a or r.get("valor") is None or r["valor"] <= TETO:
        return None
    antes = r["valor"]
    a["extra.praia_fluvial"] = copy.deepcopy(r)
    r["valor"] = TETO
    r["evidencia"] = (r.get("evidencia", "").rstrip() + f" Só praia de rio, lago ou represa: teto {TETO} em "
                      f"tipo.praia (issue #80); a nota anterior ({antes}) está em extra.praia_fluvial.")
    r["sessao"] = SESSAO
    return antes, TETO


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--simular", action="store_true", help="só mostra o que mudaria")
    args = ap.parse_args()
    mudados = 0
    for id_ in SO_PRAIA_FLUVIAL:
        d = ler_destino(id_)
        if d is None:
            print(f"{id_}: sem arquivo")
            continue
        res = migrar(d)
        if res is None:
            print(f"{id_}: nada a fazer")
            continue
        mudados += 1
        print(f"{id_}: tipo.praia {res[0]} -> {res[1]}")
        if not args.simular:
            gravar_destino(d)
    print(f"\n{mudados} destino(s) {'mudariam' if args.simular else 'migrados'}.")


if __name__ == "__main__":
    main()
