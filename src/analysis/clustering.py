"""
clustering.py — v2.0
---------------------
Clustering jerárquico de comentarios — PROTECCIÓN AFP
Autor: Práctica Profesional

CAMBIOS v2.0 vs v1:
    - Eliminada toda dependencia de Claude API
    - Naming 100% local: semántico (SBERT) + léxico (KB) + keywords (TF-IDF)
    - Anchor embeddings: KMeans se inicializa con centroides KB
    - K dinámico: auto_k_range escala según tamaño del grupo
    - Columnas nuevas: cluster_padre, etiquetas (multi-label), label_method
    - SemanticMatcher integrado

Flujo por grupo (dimensión):
    1. K óptimo dinámico
    2. Anchor centroids desde KB → init KMeans
    3. Por cada cluster:
       a. Centroide del cluster
       b. SemanticMatcher → categoría KB más cercana
       c. Fallback: KB léxico → keywords TF-IDF
    4. Multi-label por comentario individual (KB.match_all_categories)
"""

import logging
import re
import numpy as np
import pandas as pd
from dataclasses import dataclass, field
from typing import Optional, Dict, List, Tuple

from sklearn.cluster import KMeans, AgglomerativeClustering
from sklearn.metrics import silhouette_score, davies_bouldin_score
from sklearn.feature_extraction.text import TfidfVectorizer

try:
    from src.analysis.knowledge_base import get_matcher, CLUSTERS
except ImportError:
    from knowledge_base import get_matcher, CLUSTERS

logger = logging.getLogger("clustering")


# ═══════════════════════════════════════════════════════════════════════════════
# RESPUESTAS GENÉRICAS CONOCIDAS (Cambio 1 — filtro de no informativos)
# ═══════════════════════════════════════════════════════════════════════════════
# Comentarios que, sin importar su longitud, no aportan señal temática real.
# Se comparan en minúsculas y sin tildes/puntuación.

GENERIC_RESPONSES = {
    "nada", "na", "n a", "no", "ok", "okay", "todo bien", "todo ok",
    "bien", "bn", "bueno", "buena", "excelente", "gracias", "muchas gracias",
    "perfecto", "todo perfecto", "satisfecho", "satisfecha", "ninguna",
    "ninguno", "sin comentarios", "sin comentario", "no aplica",
    "x", "xx", "xxx", "xxxx", "xxxxx", ".", "..", "...", "-", "n/a",
    "todo correcto", "correcto", "super", "genial", "muy bien",
    "muy bueno", "todo ok gracias", "todo excelente",
}

# Patrón para detectar "respuestas repetidas" tipo xxxxxxxxxx, ............
_REPEATED_CHAR_PATTERN = re.compile(r'^(.)\1{2,}$')


# ═══════════════════════════════════════════════════════════════════════════════
# CONFIGURACIÓN
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class ClusterConfig:
    clustering_mode: str = "hierarchical"
    dimension_column: str = "modulo"
    algorithm: str = "kmeans"
    n_clusters: int = 5
    auto_k: bool = True
    random_state: int = 42
    n_init: int = 10
    use_anchor_init: bool = True
    use_semantic: bool = True
    add_parent_cluster: bool = True
    add_multi_label: bool = True
    top_words_per_cluster: int = 6

    # ── Filtro de comentarios no informativos (Cambio 1) ──────────────────────
    filter_uninformative: bool = True   # Activar/desactivar el filtro
    min_words: int = 4                  # Mínimo de palabras para considerar "informativo"
    rating_column: str = "respuesta_num"  # Columna con el rating (1-5) para clasificar el filtrado

    # ── Validación y reasignación por comentario individual (Cambio 2) ────────
    validate_individual_labels: bool = True   # Activar/desactivar la validación
    reassign_threshold: float = 0.50          # Similitud mínima para reasignar (= THRESHOLD_HIGH)

    # ── Fallback léxico para validación individual (Cambio 2-B) ────────────────
    # Se activa AUTOMÁTICAMENTE solo cuando SemanticMatcher no está disponible
    # (ej. sin acceso a internet para SBERT). No reemplaza ni desactiva nada
    # de lo anterior — es un respaldo adicional.
    lexical_individual_fallback: bool = True
    lexical_reassign_min_score: float = 6.0   # Score mínimo del KB léxico para reasignar
    lexical_reassign_min_margin: float = 3.0  # Diferencia mínima (mejor - actual) para reasignar
                                                # aunque el score absoluto no llegue al mínimo


@dataclass
class ClusterResult:
    """
    df contiene columnas originales más:
        cluster_global  : ID único global
        cluster_local   : ID dentro del grupo
        cluster_label   : Nombre de categoría KB
        cluster_padre   : Nombre del cluster padre (ej: "🔧 Problemas Técnicos")
        dimension_group : Valor de la dimensión
        etiquetas       : Lista multi-label por comentario
        label_method    : 'semantic' / 'lexical' / 'keywords'
    """
    success: bool
    df: Optional[pd.DataFrame] = None
    n_clusters: int = 0
    silhouette: float = 0.0
    davies_bouldin: float = 0.0
    algorithm_used: str = ""
    clustering_mode: str = ""
    dimension_column: str = ""
    dimension_summary: Optional[pd.DataFrame] = None
    warnings: list = field(default_factory=list)
    errors: list = field(default_factory=list)

    def summary(self) -> str:
        lines = [
            "═" * 62,
            "🔵  RESUMEN DE CLUSTERING v2.0 — PROTECCIÓN AFP",
            "═" * 62,
            f"  Estado           : {'✅ Exitoso' if self.success else '❌ Fallido'}",
            f"  Modo             : {self.clustering_mode}",
            f"  Dimensión        : {self.dimension_column}",
            f"  Algoritmo        : {self.algorithm_used}",
            f"  Clusters totales : {self.n_clusters}",
            f"  Silhouette (avg) : {self.silhouette:.4f}",
            f"  Davies-Bouldin   : {self.davies_bouldin:.4f}",
        ]
        if self.dimension_summary is not None and not self.dimension_summary.empty:
            lines.append("\n  📊 Por dimensión:")
            for _, row in self.dimension_summary.iterrows():
                lines.append(
                    f"     {str(row['dimension_value'])[:32]:32s} | "
                    f"K={int(row['n_clusters']):2d} | "
                    f"{int(row['total_comments']):4d} comentarios | "
                    f"sil={row['silhouette']:.3f}"
                )
        if self.warnings:
            lines.append("\n  ⚠️  Advertencias:")
            for w in self.warnings:
                lines.append(f"     · {w}")
        if self.errors:
            lines.append("\n  ❌  Errores:")
            for e in self.errors:
                lines.append(f"     · {e}")
        lines.append("═" * 62)
        return "\n".join(lines)


# ═══════════════════════════════════════════════════════════════════════════════
# CLUSTERER
# ═══════════════════════════════════════════════════════════════════════════════

class CommentClusterer:
    """
    Clustering semántico jerárquico sin Claude.

    Naming 100% local:
        1. SemanticMatcher (centroide vs embeddings KB)
        2. KB léxico (KnowledgeBaseMatcher.match_category)
        3. Keywords TF-IDF
    """

    def __init__(self, config: Optional[ClusterConfig] = None, transformer=None):
        self.config = config or ClusterConfig()
        self.kb_matcher = get_matcher()
        self._semantic_matcher = None
        self._transformer = transformer

        if self.config.use_semantic:
            self._init_semantic_matcher()

    def _init_semantic_matcher(self):
        try:
            from src.analysis.semantic_matcher import SemanticMatcher
        except ImportError:
            try:
                from semantic_matcher import SemanticMatcher
            except ImportError:
                logger.warning("semantic_matcher.py no encontrado. Usando solo naming léxico.")
                return

        if self._transformer is None:
            try:
                from src.processing.transformer import CommentTransformer
            except ImportError:
                from transformer import CommentTransformer
            self._transformer = CommentTransformer()

        self._semantic_matcher = SemanticMatcher(self._transformer)
        ok = self._semantic_matcher.build_category_index()

        if ok:
            logger.info(f"SemanticMatcher listo: {self._semantic_matcher.n_categories} categorías")
        else:
            logger.warning("SemanticMatcher sin índice (SBERT no disponible). Usando léxico.")
            self._semantic_matcher = None

    # ─── Entrada principal ────────────────────────────────────────────────────

    def fit(self, vectors: np.ndarray, df: pd.DataFrame) -> ClusterResult:
        result = ClusterResult(success=False)
        result.clustering_mode = self.config.clustering_mode
        result.dimension_column = self.config.dimension_column
        result.algorithm_used = self.config.algorithm.upper()

        if self._validate_inputs(vectors, df, result):
            return result

        logger.info(
            f"Clustering {self.config.clustering_mode} | "
            f"dim={self.config.dimension_column} | "
            f"algo={self.config.algorithm} | "
            f"semantic={'on' if self._semantic_matcher else 'off'}"
        )

        if self.config.clustering_mode == "hierarchical":
            return self._fit_hierarchical(vectors, df, result)
        return self._fit_global(vectors, df, result)

    # ─── Filtro de comentarios no informativos (Cambio 1) ────────────────────

    def _is_uninformative(self, texto: str) -> bool:
        """
        Determina si un comentario es demasiado corto/genérico para
        clusterizar de forma confiable.

        Criterios:
            1. Coincide (normalizado) con una respuesta genérica conocida
               ("nada", "ok", "gracias", "todo bien", etc.)
            2. Es solo un carácter repetido ("xxxxx", "......", "------")
            3. Tiene menos de `min_words` palabras Y no contiene ninguna
               palabra "de contenido" larga (>= 5 letras) que sugiera
               un tema concreto — esto evita filtrar comentarios cortos
               pero específicos como "biometría falla" o "PSE rechazado"
        """
        if not texto or not isinstance(texto, str):
            return True

        limpio = texto.strip().lower()
        limpio_sin_puntuacion = re.sub(r'[^\w\s]', '', limpio).strip()

        if not limpio_sin_puntuacion:
            return True

        # Normalizar tildes para comparar contra GENERIC_RESPONSES
        # ("Súper" debe matchear igual que "super")
        tildes = str.maketrans("áéíóúü", "aeiouu")
        normalizado = limpio_sin_puntuacion.translate(tildes)

        if normalizado in GENERIC_RESPONSES:
            return True

        if _REPEATED_CHAR_PATTERN.match(limpio.replace(" ", "")):
            return True

        palabras = normalizado.split()
        if len(palabras) >= self.config.min_words:
            return False

        # Pocas palabras: solo lo dejamos pasar si alguna es "de contenido"
        # (suficientemente larga como para portar significado específico)
        tiene_palabra_especifica = any(len(p) >= 5 for p in palabras)
        return not tiene_palabra_especifica

    def _filter_uninformative(
        self,
        df_group: pd.DataFrame,
        vg: np.ndarray,
    ) -> Tuple[np.ndarray, np.ndarray]:
        """
        Separa los comentarios no informativos del resto antes de clusterizar.

        Returns:
            (mask_informative, mask_uninformative) — arrays booleanos
            alineados con df_group/vg, indicando qué filas van a KMeans
            y cuáles se asignan directo por regla.
        """
        if "comentario" not in df_group.columns:
            return np.ones(len(df_group), dtype=bool), np.zeros(len(df_group), dtype=bool)

        textos = df_group["comentario"].fillna("").astype(str)
        mask_unin = textos.apply(self._is_uninformative).values
        mask_info = ~mask_unin
        return mask_info, mask_unin

    def _assign_uninformative(
        self,
        df_result: pd.DataFrame,
        indices: pd.Index,
        df_group: pd.DataFrame,
        mask_unin: np.ndarray,
    ):
        """
        Asigna etiqueta a los comentarios filtrados como no informativos,
        usando el rating (si está disponible) para distinguir entre
        "elogio breve" e "insatisfacción sin detalle".

        Reglas:
            rating >= 4        → "Experiencia general positiva o agradecimiento"
            rating <= 2         → "Insatisfacción sin detalle específico"
            rating == 3 / sin rating → "Comentario breve sin contenido analizable"
        """
        uninf_idxs = indices[mask_unin]
        uninf_local = df_group.index[mask_unin]
        rating_col = self.config.rating_column

        for global_idx, local_idx in zip(uninf_idxs, uninf_local):
            rating = None
            if rating_col in df_group.columns:
                val = df_group.loc[local_idx, rating_col]
                if pd.notna(val):
                    try:
                        rating = float(val)
                    except (ValueError, TypeError):
                        rating = None

            if rating is not None and rating >= 4:
                label = "Experiencia general positiva o agradecimiento"
                padre = CLUSTERS.get("EXPERIENCIA_POSITIVA", "EXPERIENCIA_POSITIVA")
            elif rating is not None and rating <= 2:
                label = "Insatisfacción sin detalle específico"
                padre = CLUSTERS.get("OTROS", "❓ Otros")
            else:
                label = "Comentario breve sin contenido analizable"
                padre = CLUSTERS.get("OTROS", "❓ Otros")

            df_result.at[global_idx, "cluster_label"] = label
            df_result.at[global_idx, "cluster_padre"] = padre
            df_result.at[global_idx, "label_method"] = "rule_uninformative"

    # ─── Validación individual por comentario (Cambio 2) ──────────────────────

    def _validate_individual_labels(
        self,
        df_result: pd.DataFrame,
        cidxs: pd.Index,
        cvecs: np.ndarray,
        cluster_label: str,
    ):
        """
        Revisa cada comentario individual de un cluster ya etiquetado y
        reasigna los que claramente no concuerdan con la etiqueta del cluster.

        Solo actúa si:
            - El comentario individual apunta con ALTA confianza (>= reassign_threshold)
              a una categoría DISTINTA a la del cluster.

        No actúa si:
            - El comentario concuerda con la etiqueta del cluster (aunque sea
              con confianza media) — se deja igual.
            - El comentario no tiene match claro con nada (confianza baja en
              todo) — se deja con la etiqueta del cluster por defecto, ya que
              no hay nada mejor que ofrecer.

        Esto corrige casos como "Es muy amagable" agrupado por cercanía
        vectorial dentro de un cluster de "Error técnico", sin tocar la
        estructura de clusters en sí — solo la etiqueta final de esa fila.
        """
        if self._semantic_matcher is None or not self._semantic_matcher.is_ready:
            # ── Cambio 2-B: fallback léxico automático ──────────────────────
            # SemanticMatcher no disponible (ej. sin SBERT por red). En vez
            # de no hacer nada, intentamos la misma validación pero con el
            # KB léxico que ya está funcionando. No reemplaza la versión
            # semántica — si SBERT vuelve a estar disponible, esta rama
            # nunca se ejecuta y se usa la semántica como siempre.
            if self.config.lexical_individual_fallback:
                self._validate_individual_labels_lexical(
                    df_result, cidxs, cluster_label
                )
            return

        threshold = self.config.reassign_threshold

        for global_idx, vec in zip(cidxs, cvecs):
            match = self._semantic_matcher.match_centroid(vec)

            # Si coincide con la etiqueta del cluster (a cualquier confianza
            # razonable) o no hay nada mejor (confianza baja), no se toca.
            if match.category_name == cluster_label:
                continue
            if match.score < threshold:
                continue

            # Reasignar: el comentario individual apunta fuerte a otra categoría
            padre = CLUSTERS.get(match.cluster_name, match.cluster_name)
            df_result.at[global_idx, "cluster_label"] = match.category_name
            df_result.at[global_idx, "cluster_padre"] = padre
            df_result.at[global_idx, "label_method"] = "semantic_reassigned"

    # ─── Validación individual léxica — fallback sin SBERT (Cambio 2-B) ──────

    def _validate_individual_labels_lexical(
        self,
        df_result: pd.DataFrame,
        cidxs: pd.Index,
        cluster_label: str,
    ):
        """
        Versión léxica de _validate_individual_labels(), usada SOLO como
        respaldo automático cuando SemanticMatcher no está disponible
        (ej. sin acceso a internet para descargar SBERT).

        Mismo principio que la versión semántica, pero usando el scoring
        por palabras clave del KnowledgeBaseMatcher en lugar de similitud
        de embeddings. Se reasigna si se cumple CUALQUIERA de estas dos
        condiciones:

            1. Umbral absoluto: el score de la mejor categoría candidata
               es >= lexical_reassign_min_score (señal fuerte por sí sola).

            2. Margen relativo: la diferencia entre el score de la mejor
               candidata y el score de la categoría actual (heredada del
               cluster) es >= lexical_reassign_min_margin — aunque ninguno
               de los dos scores absolutos sea alto, una brecha clara entre
               ambos es señal suficiente de que el comentario no pertenece
               a la categoría actual. Esto corrige casos donde la categoría
               actual tiene un score NEGATIVO (ej. por negative_keywords)
               mientras otra categoría tiene un score positivo moderado —
               situación que el umbral absoluto por sí solo no detectaba.

        Si no hay señal léxica clara bajo ninguna de las dos reglas, o la
        señal más fuerte es la misma categoría del cluster, no se toca.

        Es menos preciso que la versión semántica (no entiende paráfrasis,
        solo coincidencia de palabras/frases), pero corrige los casos más
        obvios — comentarios cortos con vocabulario claramente distinto al
        resto del cluster, como "Es muy amagable" dentro de un cluster de
        "Error técnico".

        Esta rama NUNCA se ejecuta si SemanticMatcher está disponible —
        ver _validate_individual_labels().
        """
        if not self.kb_matcher or "comentario" not in df_result.columns:
            return

        min_score = self.config.lexical_reassign_min_score
        min_margin = self.config.lexical_reassign_min_margin

        for global_idx in cidxs:
            texto = df_result.at[global_idx, "comentario"]
            if not texto or not isinstance(texto, str):
                continue

            try:
                scores = self.kb_matcher._score_all(texto.lower())
            except Exception:
                continue

            if not scores:
                continue

            best_name = max(scores, key=scores.get)
            best_score = scores[best_name]

            # Si la categoría más fuerte es la misma del cluster, no se toca.
            if best_name == cluster_label:
                continue
            if best_name == "Otros comentarios":
                continue

            current_score = scores.get(cluster_label, 0.0)
            margin = best_score - current_score

            cumple_umbral_absoluto = best_score >= min_score
            cumple_margen_relativo = margin >= min_margin

            if not (cumple_umbral_absoluto or cumple_margen_relativo):
                continue

            # Reasignar usando la categoría léxica más fuerte para ESTE comentario
            cluster_key = self.kb_matcher._get_cluster(best_name)
            padre = CLUSTERS.get(cluster_key, cluster_key)
            df_result.at[global_idx, "cluster_label"] = best_name
            df_result.at[global_idx, "cluster_padre"] = padre
            df_result.at[global_idx, "label_method"] = "lexical_reassigned"

    # ─── Jerárquico ───────────────────────────────────────────────────────────

    def _fit_hierarchical(self, vectors, df, result):
        dim_col = self.config.dimension_column

        if dim_col not in df.columns:
            result.errors.append(f"Columna '{dim_col}' no existe. Disponibles: {list(df.columns)}")
            return result

        dimension_values = df[dim_col].dropna().unique()

        df_result = df.copy()
        df_result["cluster_global"] = -1
        df_result["cluster_local"] = -1
        df_result["cluster_label"] = "Otros comentarios"
        df_result["cluster_padre"] = "❓ Otros"
        df_result["dimension_group"] = df_result[dim_col]
        df_result["label_method"] = "none"
        if self.config.add_multi_label:
            df_result["etiquetas"] = [[] for _ in range(len(df_result))]

        global_id = 0
        sils, dbs = [], []
        stats = []

        for dim_value in dimension_values:
            logger.info(f"\n[{dim_col}] {dim_value}")
            mask = df[dim_col] == dim_value
            df_group = df[mask].copy()
            vg = vectors[mask]
            n = len(df_group)
            logger.info(f"  n={n}")

            if n < 5:
                self._assign_small_group(df_result, mask, df_group, vg)
                continue

            indices = df_result[mask].index

            # ── Cambio 1: filtrar comentarios no informativos antes de KMeans ──
            if self.config.filter_uninformative:
                mask_info, mask_unin = self._filter_uninformative(df_group, vg)

                if mask_unin.any():
                    logger.info(f"  Filtrados {mask_unin.sum()} comentarios no informativos")
                    self._assign_uninformative(df_result, indices, df_group, mask_unin)

                # Si después de filtrar queda muy poco para clusterizar,
                # asignamos el resto por KB léxico/semántico directo
                if mask_info.sum() < 5:
                    if mask_info.sum() > 0:
                        sub_indices = indices[mask_info]
                        sub_df = df_group[mask_info]
                        sub_vg = vg[mask_info]
                        sub_mask = pd.Series(False, index=df_result.index)
                        sub_mask.loc[sub_indices] = True
                        self._assign_small_group(df_result, sub_mask, sub_df, sub_vg)
                    continue

                # A partir de aquí, solo trabajamos con los informativos
                df_group_clust = df_group[mask_info]
                vg_clust = vg[mask_info]
                indices_clust = indices[mask_info]
            else:
                df_group_clust = df_group
                vg_clust = vg
                indices_clust = indices

            n_clust = len(df_group_clust)
            k = self._resolve_n_clusters(vg_clust, n_clust)
            init = self._get_init(k)

            try:
                labels = self._run_algorithm(vg_clust, k, init)
            except Exception as e:
                logger.error(f"  Falló: {e}")
                result.warnings.append(f"'{dim_value}': {e}")
                continue

            sil, db = self._compute_metrics(vg_clust, labels)
            if sil > 0: sils.append(sil)
            if db > 0: dbs.append(db)
            logger.info(f"  K={k} sil={sil:.4f} db={db:.4f} (n_clusterizados={n_clust})")

            for cid in np.unique(labels):
                if cid == -1:
                    continue
                lmask = labels == cid
                cidxs = indices_clust[lmask]
                cvecs = vg_clust[lmask]
                coms = (
                    df_group_clust.loc[df_group_clust.index[lmask], "comentario"].dropna().tolist()
                    if "comentario" in df_group_clust.columns else []
                )
                centroid = cvecs.mean(axis=0)
                label, padre, method = self._name_cluster(centroid, coms)

                logger.info(f"  C{cid}: [{padre}] {label} ({method}, n={lmask.sum()})")

                df_result.loc[cidxs, "cluster_global"] = global_id
                df_result.loc[cidxs, "cluster_local"] = cid
                df_result.loc[cidxs, "cluster_label"] = label
                df_result.loc[cidxs, "cluster_padre"] = padre
                df_result.loc[cidxs, "label_method"] = method

                # ── Cambio 2: validar y reasignar comentarios individuales ──────
                if self.config.validate_individual_labels:
                    self._validate_individual_labels(df_result, cidxs, cvecs, label)
                global_id += 1

            if self.config.add_multi_label:
                self._assign_multi_labels(df_result, mask, df_group, vg)

            stats.append({
                "dimension_value": str(dim_value),
                "n_clusters": k,
                "total_comments": n,
                "n_clusterizados": n_clust,
                "silhouette": sil,
                "davies_bouldin": db
            })

        result.df = df_result
        result.n_clusters = global_id
        result.silhouette = float(np.mean(sils)) if sils else 0.0
        result.davies_bouldin = float(np.mean(dbs)) if dbs else 0.0
        result.dimension_summary = pd.DataFrame(stats)
        result.success = True
        logger.info(f"\n✅ {global_id} clusters totales")
        return result

    # ─── Global ───────────────────────────────────────────────────────────────

    def _fit_global(self, vectors, df, result):
        n = len(vectors)
        k = self._resolve_n_clusters(vectors, n)
        init = self._get_init(k)

        try:
            labels = self._run_algorithm(vectors, k, init)
        except Exception as e:
            result.errors.append(str(e))
            return result

        sil, db = self._compute_metrics(vectors, labels)
        df_result = df.copy()
        df_result["cluster_global"] = labels
        df_result["cluster_local"] = labels
        df_result["cluster_label"] = "Otros comentarios"
        df_result["cluster_padre"] = "❓ Otros"
        df_result["label_method"] = "none"
        if self.config.add_multi_label:
            df_result["etiquetas"] = [[] for _ in range(len(df_result))]

        for cid in np.unique(labels):
            mask_arr = labels == cid
            cidxs_g = df_result.index[mask_arr]
            cvecs = vectors[mask_arr]
            coms = df.loc[df.index[mask_arr], "comentario"].dropna().tolist() if "comentario" in df.columns else []
            centroid = cvecs.mean(axis=0)
            label, padre, method = self._name_cluster(centroid, coms)
            df_result.loc[cidxs_g, "cluster_label"] = label
            df_result.loc[cidxs_g, "cluster_padre"] = padre
            df_result.loc[cidxs_g, "label_method"] = method

            # ── Cambio 2: validar y reasignar comentarios individuales ──────────
            if self.config.validate_individual_labels:
                self._validate_individual_labels(df_result, cidxs_g, cvecs, label)

        if self.config.add_multi_label:
            full = pd.Series([True] * len(df), index=df.index)
            self._assign_multi_labels(df_result, full, df, vectors)

        result.df = df_result
        result.n_clusters = k
        result.silhouette = sil
        result.davies_bouldin = db
        result.success = True
        return result

    # ─── K dinámico ──────────────────────────────────────────────────────────

    def _resolve_n_clusters(self, vectors: np.ndarray, n: int) -> int:
        if not self.config.auto_k or self.config.algorithm != "kmeans":
            return min(self.config.n_clusters, n - 1)

        if n < 10:
            return 2
        elif n < 30:
            k_min, k_max = 2, 3
        elif n < 80:
            k_min, k_max = 2, 5
        elif n < 200:
            k_min, k_max = 3, 7
        else:
            k_min, k_max = 3, 10

        k_max = min(k_max, n - 1)
        if k_min >= k_max:
            return k_min

        best_k, best_score = k_min, -1.0
        for k in range(k_min, k_max + 1):
            try:
                init = self._get_init(k)
                km = KMeans(
                    n_clusters=k, init=init,
                    n_init=1 if isinstance(init, np.ndarray) else self.config.n_init,
                    random_state=self.config.random_state
                )
                lbs = km.fit_predict(vectors)
                score = silhouette_score(vectors, lbs, sample_size=min(500, n), random_state=42)
                if score > best_score:
                    best_score = score
                    best_k = k
            except Exception:
                continue

        logger.info(f"  K óptimo={best_k} (sil={best_score:.4f})")
        return best_k

    # ─── Init KMeans ─────────────────────────────────────────────────────────

    def _get_init(self, n_clusters: int):
        if (
            self.config.use_anchor_init
            and self._semantic_matcher is not None
            and self._semantic_matcher.is_ready
        ):
            anchors = self._semantic_matcher.get_anchor_centroids(n_anchors=n_clusters)
            if anchors is not None:
                return anchors
        return "k-means++"

    # ─── Algoritmo ───────────────────────────────────────────────────────────

    def _run_algorithm(self, vectors, n_clusters, init):
        if self.config.algorithm.lower() == "kmeans":
            km = KMeans(
                n_clusters=n_clusters, init=init,
                n_init=1 if isinstance(init, np.ndarray) else self.config.n_init,
                max_iter=300, random_state=self.config.random_state
            )
            return km.fit_predict(vectors)
        elif self.config.algorithm.lower() == "agglomerative":
            return AgglomerativeClustering(
                n_clusters=n_clusters, metric="cosine", linkage="average"
            ).fit_predict(vectors)
        raise ValueError(f"Algoritmo '{self.config.algorithm}' no soportado.")

    # ─── Naming híbrido ───────────────────────────────────────────────────────

    def _name_cluster(self, centroid, comentarios) -> Tuple[str, str, str]:
        # 1. Semántico con fallback léxico integrado
        if self._semantic_matcher and self._semantic_matcher.is_ready:
            match = self._semantic_matcher.match_with_fallback(
                centroid, comentarios, self.kb_matcher
            )
            if match.category_name != "Otros comentarios":
                padre = CLUSTERS.get(match.cluster_name, match.cluster_name)
                return match.category_name, padre, match.method

        # 2. KB léxico directo
        if self.kb_matcher and comentarios:
            try:
                label = self.kb_matcher.match_category(comentarios)
                if label and label != "Otros comentarios":
                    ck = self.kb_matcher._get_cluster(label)
                    return label, CLUSTERS.get(ck, ck), "lexical"
            except Exception:
                pass

        # 3. Keywords TF-IDF
        if comentarios:
            return self._generate_keywords_name(comentarios), "❓ Otros", "keywords"

        return "Otros comentarios", "❓ Otros", "none"

    def _assign_small_group(self, df_result, mask, df_group, vg):
        indices = df_result[mask].index
        coms = df_group["comentario"].dropna().tolist() if "comentario" in df_group.columns else []
        centroid = vg.mean(axis=0) if len(vg) else np.zeros(384)
        label, padre, method = self._name_cluster(centroid, coms)
        df_result.loc[indices, "cluster_label"] = label
        df_result.loc[indices, "cluster_padre"] = padre
        df_result.loc[indices, "label_method"] = method

    # ─── Multi-label ─────────────────────────────────────────────────────────

    def _assign_multi_labels(self, df_result, mask, df_group, vg):
        indices = df_result[mask].index
        for i, (idx, row) in enumerate(df_group.iterrows()):
            comentario = row.get("comentario", "")
            if not comentario or not isinstance(comentario, str):
                continue
            try:
                multi = self.kb_matcher.match_all_categories(comentario, max_labels=3)
                etiquetas = [r["categoria"] for r in multi if r["categoria"] != "Otros comentarios"]
                result_idx = indices[df_group.index.get_loc(idx)]
                df_result.at[result_idx, "etiquetas"] = etiquetas
            except Exception:
                pass

    # ─── Métricas ────────────────────────────────────────────────────────────

    def _compute_metrics(self, vectors, labels):
        mask = labels != -1
        if mask.sum() < 2:
            return 0.0, 0.0
        v, l = vectors[mask], labels[mask]
        if len(np.unique(l)) < 2:
            return 0.0, 0.0
        try:
            sil = float(silhouette_score(v, l, sample_size=min(1000, len(v)), random_state=42))
        except Exception:
            sil = 0.0
        try:
            db = float(davies_bouldin_score(v, l))
        except Exception:
            db = 0.0
        return sil, db

    # ─── Keywords fallback ────────────────────────────────────────────────────

    def _generate_keywords_name(self, comentarios: List[str]) -> str:
        STOPWORDS_ES = {
            "que", "con", "para", "por", "una", "los", "las", "del",
            "muy", "más", "esta", "este", "pero", "como", "sus", "hay",
            "cuando", "todo", "bien", "puede", "ser", "tiene", "fue",
            "porque", "solo", "hace", "han", "sin", "entre", "sobre",
        }
        try:
            vec = TfidfVectorizer(
                max_features=20, ngram_range=(1, 2),
                stop_words=list(STOPWORDS_ES),
                token_pattern=r"\b[a-záéíóúñü]{4,}\b",
            )
            vec.fit_transform(comentarios)
            terms = vec.get_feature_names_out()
            clean, seen = [], set()
            for t in terms[:10]:
                words = t.split()
                if len(words) == 1 and words[0] not in seen:
                    clean.append(t); seen.add(words[0])
                elif len(words) > 1 and words[0] != words[1]:
                    clean.append(t); seen.update(words)
                if len(clean) >= 3:
                    break
            if not clean:
                return "Otros Comentarios"
            name = " / ".join(t.title() for t in clean)
            return name[:55] + ("..." if len(name) > 55 else "")
        except Exception:
            return "Otros Comentarios"

    def _validate_inputs(self, vectors, df, result):
        if not isinstance(vectors, np.ndarray):
            result.errors.append("'vectors' debe ser np.ndarray")
            return True
        if not isinstance(df, pd.DataFrame):
            result.errors.append("'df' debe ser pd.DataFrame")
            return True
        if len(vectors) != len(df):
            result.errors.append(f"vectors ({len(vectors)}) != df ({len(df)})")
            return True
        if len(vectors) < 3:
            result.errors.append("Mínimo 3 comentarios requeridos")
            return True
        return False


# ═══════════════════════════════════════════════════════════════════════════════
# ACCESO RÁPIDO
# ═══════════════════════════════════════════════════════════════════════════════

def cluster_comments(
    vectors: np.ndarray,
    df: pd.DataFrame,
    dimension: str = "modulo",
    n_clusters: int = 5,
    transformer=None,
    verbose: bool = True,
) -> Optional[pd.DataFrame]:
    """Agrupa comentarios con una sola línea."""
    config = ClusterConfig(clustering_mode="hierarchical", dimension_column=dimension, n_clusters=n_clusters)
    clusterer = CommentClusterer(config=config, transformer=transformer)
    result = clusterer.fit(vectors=vectors, df=df)
    if verbose:
        print(result.summary())
    return result.df if result.success else None