import json
from collections import Counter
from typing import Any, Dict, List

from data_access import DATA_FILE, LOG_FILE


def summarize() -> None:
    if not LOG_FILE.exists():
        raise SystemExit("Log ainda nao existe. Gere chamadas ao servico primeiro.")

    entries: List[Dict[str, Any]] = [
        json.loads(line)
        for line in LOG_FILE.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    catalog = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    all_product_ids = {product["product_id"] for product in catalog}

    calls = Counter(entry["function"] for entry in entries)
    errors = [entry for entry in entries if entry["status"] == "error"]
    consultations = Counter(
        product_id
        for entry in entries
        for product_id in entry.get("record_ids", [])
    )
    most_consulted = sorted(
        consultations.items(), key=lambda item: (-item[1], item[0])
    )
    never_consulted = sorted(all_product_ids - set(consultations))

    print("Chamadas por funcao:")
    for function, count in sorted(calls.items()):
        print(f"  {function}: {count}")
    print(f"Erros: {len(errors)}")
    for entry in errors:
        print(f"  {entry['function']} ({entry['caller']}): {entry['error']}")
    print("Registros mais consultados (product_id: chamadas):")
    if most_consulted:
        for product_id, count in most_consulted[:5]:
            print(f"  {product_id}: {count}")
    else:
        print("  Nenhum registro retornado.")
    print("Registros nunca consultados:")
    print("  " + (", ".join(never_consulted) if never_consulted else "Nenhum"))


if __name__ == "__main__":
    summarize()
