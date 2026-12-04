"""Roda todos os test_* de test_modelo.py sem precisar de pytest.
Uso (dentro de modelo_fuzzy/): python testes/rodar_testes.py"""
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import test_modelo  # noqa: E402

falhas = 0
for nome in [n for n in dir(test_modelo) if n.startswith("test_")]:
    try:
        getattr(test_modelo, nome)()
        print(f"ok     {nome}")
    except Exception:
        falhas += 1
        print(f"FALHOU {nome}")
        traceback.print_exc()
print(f"\n{falhas} falha(s)." if falhas else "\nTodos os testes passaram.")
sys.exit(1 if falhas else 0)
