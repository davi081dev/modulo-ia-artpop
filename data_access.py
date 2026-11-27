import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, TypeVar, Union


DATA_FILE = Path(__file__).with_name("catalogo.json")
LOG_FILE = Path(__file__).with_name("logs") / "data_access.jsonl"

Product = Dict[str, Any]
AccessResult = Union[Product, List[Product]]
Result = TypeVar("Result", Product, List[Product])


class ProductNotFoundError(LookupError):
    pass


def _read_catalog() -> List[Product]:
    records = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    if not isinstance(records, list):
        raise ValueError("O catalogo precisa ser uma lista JSON.")
    return records


def _record_ids(result: AccessResult) -> List[str]:
    records = result if isinstance(result, list) else [result]
    return [record["product_id"] for record in records]


def _append_log(
    function: str,
    caller: str,
    params: Dict[str, Any],
    record_ids: List[str],
    status: str,
    error: Optional[str] = None,
) -> None:
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "function": function,
        "caller": caller,
        "params": params,
        "records_returned": len(record_ids),
        "record_ids": record_ids,
        "status": status,
        "error": error,
    }
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    with LOG_FILE.open("a", encoding="utf-8") as log_file:
        log_file.write(json.dumps(entry, ensure_ascii=False) + "\n")


def _logged_access(
    function: str,
    caller: str,
    params: Dict[str, Any],
    operation: Callable[[], Result],
) -> Result:
    try:
        result = operation()
    except Exception as error:
        _append_log(function, caller, params, [], "error", str(error))
        raise

    record_ids = _record_ids(result)
    status = "success" if record_ids else "error"
    message = None if record_ids else "Nenhum registro encontrado."
    _append_log(function, caller, params, record_ids, status, message)
    return result


def buscar_produto_por_id(product_id: str, *, caller: str) -> Product:
    """Busca um produto por identificador ou informa claramente que ele nao existe."""
    params = {"product_id": product_id}

    def find_product() -> Product:
        for product in _read_catalog():
            if product["product_id"] == product_id:
                return product
        raise ProductNotFoundError(f"Produto nao encontrado: {product_id}")

    return _logged_access("buscar_produto_por_id", caller, params, find_product)


def buscar_produtos(
    *,
    typology: Optional[str] = None,
    creative_pole: Optional[str] = None,
    exclude_product_id: Optional[str] = None,
    caller: str,
) -> List[Product]:
    """Busca produtos da mesma tipologia ou polo criativo."""
    params = {
        "typology": typology,
        "creative_pole": creative_pole,
        "exclude_product_id": exclude_product_id,
    }

    def find_products() -> List[Product]:
        if not typology and not creative_pole:
            return []

        matches = []
        for product in _read_catalog():
            if product["product_id"] == exclude_product_id:
                continue
            same_typology = bool(typology) and product["typology"].casefold() == typology.casefold()
            same_pole = bool(creative_pole) and product["creative_pole"].casefold() == creative_pole.casefold()
            if same_typology or same_pole:
                matches.append(product)
        return matches

    return _logged_access("buscar_produtos", caller, params, find_products)


def listar_produtos(*, exclude_product_id: Optional[str] = None, caller: str) -> List[Product]:
    """Lista o catalogo, opcionalmente sem o produto que originou a recomendacao."""
    params = {"exclude_product_id": exclude_product_id}

    def list_products() -> List[Product]:
        return [
            product
            for product in _read_catalog()
            if product["product_id"] != exclude_product_id
        ]

    return _logged_access("listar_produtos", caller, params, list_products)


def listar_produtos_populares(*, limit: int, caller: str) -> List[Product]:
    """Retorna os produtos mais bem avaliados para visitantes sem historico."""
    params = {"limit": limit}

    def list_popular() -> List[Product]:
        products = sorted(
            _read_catalog(),
            key=lambda product: product["avaliacao"],
            reverse=True,
        )
        return products[:limit]

    return _logged_access("listar_produtos_populares", caller, params, list_popular)


def buscar_produtos_do_mestre(mestre_id: str, *, caller: str) -> List[Product]:
    """Retorna as obras de um mestre; lista vazia indica que nao ha correspondencias."""
    params = {"mestre_id": mestre_id}

    def find_master_products() -> List[Product]:
        return [
            product
            for product in _read_catalog()
            if product["mestre_id"] == mestre_id
        ]

    return _logged_access(
        "buscar_produtos_do_mestre", caller, params, find_master_products
    )
