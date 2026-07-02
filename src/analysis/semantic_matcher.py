"""
semantic_matcher.py
--------------------
Matching semántico entre comentarios y categorías de la KB.

Complementa al KnowledgeBaseMatcher léxico (scoring por palabras clave)
con similitud coseno en el espacio de embeddings SBERT.

Cuándo el semántico gana al léxico:
    - Paráfrasis: "no carga" ≈ "app falla" ≈ "error al abrir"
    - Vocabulario no cubierto por la KB: "plataforma pésima"
    - Comentarios cortos donde pocas palabras clave coinciden

Cuándo el léxico gana al semántico:
    - Términos muy específicos del dominio: "retención 7%", "biométrica"
    - Comentarios donde las palabras exactas importan más que el contexto

El resultado final combina ambas señales (ver match_with_fallback).

Uso típico desde clustering.py:
    matcher = SemanticMatcher(transformer)
    matcher.build_category_index()   # Una vez al inicio

    # Para un centroide de cluster:
    result = matcher.match_centroid(centroid_vector)
    print(result.category_name, result.score, result.confidence)

    # Con fallback léxico integrado:
    label = matcher.match_with_fallback(
        centroid_vector,
        comentarios_del_cluster,
        kb_matcher
    )
"""

import logging
import numpy as np
from dataclasses import dataclass, field
from typing import Optional, List, Dict, Tuple

logger = logging.getLogger("semantic_matcher")


# ═══════════════════════════════════════════════════════════════════════════════
# RESULTADO DE MATCH
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class SemanticMatchResult:
    """
    Resultado de un match semántico.

    Atributos:
        category_name : Nombre de la categoría KB más cercana
        cluster_name  : Nombre del cluster padre
        score         : Similitud coseno [0.0 - 1.0]
        confidence    : 'high' (>0.50), 'medium' (0.35-0.50), 'low' (<0.35)
        top3          : Las 3 categorías más cercanas con sus scores
        method        : 'semantic', 'lexical', o 'keywords' (cómo se obtuvo)
    """
    category_name: str = "Otros comentarios"
    cluster_name: str = "OTROS"
    score: float = 0.0
    confidence: str = "low"
    top3: List[Tuple[str, float]] = field(default_factory=list)
    method: str = "semantic"

    def __str__(self):
        conf_icon = {"high": "🟢", "medium": "🟡", "low": "🔴"}.get(self.confidence, "⚪")
        return (
            f"{conf_icon} [{self.cluster_name}] {self.category_name} "
            f"(score={self.score:.3f}, conf={self.confidence})"
        )


# ═══════════════════════════════════════════════════════════════════════════════
# SEMANTIC MATCHER
# ═══════════════════════════════════════════════════════════════════════════════

class SemanticMatcher:
    """
    Matching semántico entre vectores de comentarios/centroides y categorías KB.

    Flujo interno:
        1. build_category_index() — embebe los nombres de todas las categorías KB
           usando el mismo modelo SBERT que usó clustering. Se hace UNA SOLA VEZ
           y se cachea en memoria.

        2. match_centroid(vector) — dado el centroide de un cluster, calcula
           similitud coseno con todos los embeddings de categorías y retorna
           la más cercana.

        3. match_with_fallback(vector, comentarios, kb_matcher) — orquesta
           semántico + léxico + keywords y elige la señal más confiable.

    Umbrales por defecto:
        HIGH_CONFIDENCE  = 0.50  → usar directamente la categoría semántica
        MED_CONFIDENCE   = 0.35  → usar semántica pero registrar duda
        LOW_CONFIDENCE   = <0.35 → caer al léxico (KB matcher)
    """

    THRESHOLD_HIGH: float = 0.50
    THRESHOLD_MED: float = 0.35

    def __init__(self, transformer):
        self.transformer = transformer
        self._category_embeddings: Optional[np.ndarray] = None
        self._category_names: List[str] = []
        self._cluster_names: List[str] = []
        self._index_built: bool = False

    # ─── Construcción del índice ──────────────────────────────────────────────

    def build_category_index(self, knowledge_base=None) -> bool:
        """
        Construye el índice de embeddings de categorías KB.
        Solo necesita ejecutarse UNA VEZ por sesión.

        Returns:
            True si el índice se construyó correctamente.
        """
        if self._index_built:
            return True

        if knowledge_base is None:
            try:
                from src.analysis.knowledge_base import KNOWLEDGE_BASE
                knowledge_base = KNOWLEDGE_BASE
            except ImportError:
                try:
                    from knowledge_base import KNOWLEDGE_BASE
                    knowledge_base = KNOWLEDGE_BASE
                except ImportError:
                    logger.error("No se pudo importar KNOWLEDGE_BASE.")
                    return False

        self._category_names = []
        self._cluster_names = []

        for cat in knowledge_base:
            if cat.name != "Otros comentarios":
                self._category_names.append(cat.name)
                self._cluster_names.append(cat.cluster)

        if not self._category_names:
            logger.error("No se encontraron categorías en la KB")
            return False

        logger.info(
            f"Construyendo índice semántico con {len(self._category_names)} categorías KB..."
        )

        embeddings = self.transformer.embed_texts(
            self._category_names,
            normalize_output=True
        )

        if embeddings is None:
            logger.error("embed_texts falló. SBERT no disponible.")
            return False

        self._category_embeddings = embeddings
        self._index_built = True

        logger.info(
            f"Índice semántico listo: {len(self._category_names)} categorías x "
            f"{embeddings.shape[1]} dims"
        )
        return True

    # ─── Match de centroide ───────────────────────────────────────────────────

    def match_centroid(self, centroid: np.ndarray) -> SemanticMatchResult:
        """
        Encuentra la categoría KB más cercana a un centroide de cluster.

        Args:
            centroid: vector 1D (dim,) normalizado L2.

        Returns:
            SemanticMatchResult con la categoría más cercana y metadata.
        """
        if not self._index_built:
            logger.warning("Índice no construido. Llama build_category_index() primero.")
            return SemanticMatchResult()

        centroid = np.array(centroid).flatten()
        norm = np.linalg.norm(centroid)
        if norm > 0:
            centroid = centroid / norm

        # Similitud coseno = producto punto (vectores normalizados)
        similarities = self._category_embeddings @ centroid

        top_indices = np.argsort(similarities)[::-1][:3]
        top3 = [
            (self._category_names[i], float(similarities[i]))
            for i in top_indices
        ]

        best_idx = top_indices[0]
        best_score = float(similarities[best_idx])
        best_name = self._category_names[best_idx]
        best_cluster = self._cluster_names[best_idx]

        if best_score >= self.THRESHOLD_HIGH:
            confidence = "high"
        elif best_score >= self.THRESHOLD_MED:
            confidence = "medium"
        else:
            confidence = "low"

        logger.debug(
            f"match_centroid: '{best_name}' score={best_score:.3f} conf={confidence}"
        )

        return SemanticMatchResult(
            category_name=best_name,
            cluster_name=best_cluster,
            score=best_score,
            confidence=confidence,
            top3=top3,
            method="semantic"
        )

    # ─── Match con fallback integrado ─────────────────────────────────────────

    def match_with_fallback(
        self,
        centroid: np.ndarray,
        comentarios: List[str],
        kb_matcher,
    ) -> SemanticMatchResult:
        """
        Estrategia híbrida: semántico + léxico + keywords.

        Lógica:
            1. Semántico >= HIGH (0.50)  → usar directamente
            2. Semántico >= MED  (0.35)  → usar (confidence=medium)
            3. Si LOW → KB léxico sobre comentarios del cluster
            4. Si ambos fallan → retornar low (clustering.py usará keywords)
        """
        # Paso 1 y 2: semántico
        semantic_result = self.match_centroid(centroid)

        if semantic_result.confidence in ("high", "medium"):
            return semantic_result

        # Paso 3: fallback léxico
        if kb_matcher and comentarios:
            try:
                lexical_name = kb_matcher.match_category(comentarios)

                if lexical_name and lexical_name != "Otros comentarios":
                    cluster = kb_matcher._get_cluster(lexical_name)
                    logger.debug(
                        f"Léxico fallback: '{lexical_name}' "
                        f"(semántico low={semantic_result.score:.3f})"
                    )
                    return SemanticMatchResult(
                        category_name=lexical_name,
                        cluster_name=cluster,
                        score=semantic_result.score,
                        confidence="medium",
                        top3=semantic_result.top3,
                        method="lexical"
                    )
            except Exception as e:
                logger.warning(f"KB léxico falló: {e}")

        # Paso 4: sin match confiable
        return SemanticMatchResult(
            category_name="Otros comentarios",
            cluster_name="OTROS",
            score=semantic_result.score,
            confidence="low",
            top3=semantic_result.top3,
            method="keywords"
        )

    # ─── Anchor centroids para KMeans ────────────────────────────────────────

    def get_anchor_centroids(
        self,
        knowledge_base=None,
        n_anchors: Optional[int] = None,
    ) -> Optional[np.ndarray]:
        """
        Retorna centroides de referencia por cluster padre para inicializar KMeans.

        En lugar de inicializar KMeans con k-means++ (aleatorio),
        usa el promedio de embeddings de categorías de cada cluster padre
        como punto de partida. Orienta el clustering hacia temas conocidos
        del dominio AFP desde la primera iteración.

        Args:
            n_anchors: cuántos anchors retornar. Si None, retorna todos.

        Returns:
            np.ndarray de shape (n_anchors, embedding_dim), o None si falla.
        """
        if not self._index_built:
            return None

        # Agrupar embeddings por cluster padre
        cluster_embeddings: Dict[str, List[np.ndarray]] = {}
        for i, cluster in enumerate(self._cluster_names):
            cluster_embeddings.setdefault(cluster, []).append(
                self._category_embeddings[i]
            )

        # Centroide de cada cluster padre
        anchor_list = []
        for embs in cluster_embeddings.values():
            centroid = np.mean(embs, axis=0)
            norm = np.linalg.norm(centroid)
            if norm > 0:
                centroid = centroid / norm
            anchor_list.append(centroid)

        if not anchor_list:
            return None

        anchors = np.array(anchor_list)

        if n_anchors is not None and n_anchors < len(anchors):
            anchors = self._select_diverse_anchors(anchors, n_anchors)
        elif n_anchors is not None and n_anchors > len(anchors):
            anchors = self._expand_anchors(anchors, n_anchors)

        logger.info(f"Anchors: {anchors.shape[0]} centroides de referencia KB")
        return anchors

    def _select_diverse_anchors(self, anchors: np.ndarray, n: int) -> np.ndarray:
        """Selecciona n anchors maximizando diversidad (farthest-point sampling)."""
        selected = [0]
        while len(selected) < n:
            dists = []
            for i in range(len(anchors)):
                if i in selected:
                    dists.append(-1.0)
                    continue
                min_sim = max(float(anchors[i] @ anchors[s]) for s in selected)
                dists.append(1.0 - min_sim)
            selected.append(int(np.argmax(dists)))
        return anchors[selected]

    def _expand_anchors(self, anchors: np.ndarray, n: int) -> np.ndarray:
        """Expande anchors con ruido gaussiano cuando se necesitan más que clusters disponibles."""
        result = list(anchors)
        rng = np.random.default_rng(42)
        while len(result) < n:
            base = anchors[len(result) % len(anchors)]
            noisy = base + rng.normal(0, 0.05, base.shape)
            norm = np.linalg.norm(noisy)
            if norm > 0:
                noisy = noisy / norm
            result.append(noisy)
        return np.array(result[:n])

    @property
    def is_ready(self) -> bool:
        return self._index_built

    @property
    def n_categories(self) -> int:
        return len(self._category_names)