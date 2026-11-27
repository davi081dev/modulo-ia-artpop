from typing import Any, Dict

import bentoml

from data_access import (
    ProductNotFoundError,
    buscar_produto_por_id,
    buscar_produtos,
    buscar_produtos_do_mestre,
    listar_produtos,
    listar_produtos_populares,
)


def _produto_recomendado(product: Dict[str, Any], score: float) -> Dict[str, Any]:
    return {
        "product_id": product["product_id"],
        "artisan_name": product["artisan_name"],
        "score": score,
    }


@bentoml.service(name="modulo_ia_artpop")
class ModuloArtPopService:
    @bentoml.api
    def recomendar_tipologia_regiao(
        self,
        user_id: str,
        current_product_id: str,
        context: Dict[str, str],
        limit: int = 4,
    ) -> Dict[str, Any]:
        """Recomenda produtos da mesma tipologia ou polo criativo."""
        try:
            buscar_produto_por_id(
                current_product_id, caller="recomendar_tipologia_regiao"
            )
        except ProductNotFoundError as error:
            return {
                "status": "error",
                "message": str(error),
                "recommended_products": [],
            }

        typology = (context.get("typology") or "").strip()
        creative_pole = (context.get("creative_pole") or "").strip()
        products = buscar_produtos(
            typology=typology or None,
            creative_pole=creative_pole or None,
            exclude_product_id=current_product_id,
            caller="recomendar_tipologia_regiao",
        )
        strategy = "cultural_typology_matching"

        if not products:
            products = listar_produtos(
                exclude_product_id=current_product_id,
                caller="recomendar_tipologia_regiao",
            )
            strategy = "catalog_fallback"

        return {
            "status": "success",
            "strategy_applied": strategy,
            "recommended_products": [
                _produto_recomendado(product, product["score_base"])
                for product in products[:limit]
            ],
        }

    @bentoml.api
    def recomendar_mestre_artesao(
        self, mestre_id: str, limit: int = 4
    ) -> Dict[str, Any]:
        """Sugere obras do mesmo mestre artesao."""
        products = buscar_produtos_do_mestre(
            mestre_id, caller="recomendar_mestre_artesao"
        )
        if not products:
            return {
                "status": "not_found",
                "message": f"Nenhuma obra encontrada para o mestre: {mestre_id}",
                "mestre_id": mestre_id,
                "recommended_products": [],
            }

        return {
            "status": "success",
            "strategy_applied": "master_artisan_focus",
            "mestre_id": mestre_id,
            "recommended_products": [
                _produto_recomendado(product, 0.98) for product in products[:limit]
            ],
        }

    @bentoml.api
    def cold_start_populares(self, user_id: str, limit: int = 6) -> Dict[str, Any]:
        """Retorna os produtos mais bem avaliados para um visitante sem historico."""
        products = listar_produtos_populares(
            limit=limit, caller="cold_start_populares"
        )
        return {
            "status": "success",
            "strategy_applied": "cold_start_popular_items",
            "user_id": user_id,
            "recommended_products": [
                _produto_recomendado(product, round(product["avaliacao"] / 5.0, 2))
                for product in products
            ],
        }

    @bentoml.api
    def fallback_cache(self) -> Dict[str, Any]:
        """Retorna uma peca do catalogo para cada polo criativo."""
        products = listar_produtos(caller="fallback_cache")
        poles_seen = set()
        recommendations = []
        for product in products:
            if product["creative_pole"] in poles_seen:
                continue
            poles_seen.add(product["creative_pole"])
            recommendations.append(
                {
                    "product_id": product["product_id"],
                    "creative_pole": product["creative_pole"],
                    "artisan_name": product["artisan_name"],
                }
            )

        return {
            "status": "fallback_ativo",
            "message": (
                "Servico principal de IA indisponivel. "
                "Retornando cache por polo criativo."
            ),
            "recommended_products": recommendations,
        }
