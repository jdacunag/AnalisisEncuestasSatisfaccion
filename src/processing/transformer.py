import logging
import numpy as np
import pandas as pd
from dataclasses import dataclass, field
from typing import Optional

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.decomposition import TruncatedSVD
from sklearn.preprocessing import normalize

logger = logging.getLogger("transformer")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)


# ─── Configuración ────────────────────────────────────────────────────────────
@dataclass
class TransformerConfig:
    """
    Parámetros de configuración del módulo de vectorización.

    method: Método de vectorización a usar:
        'tfidf'        → TF-IDF clásico (rápido, offline)
        'tfidf_svd'    → TF-IDF + reducción SVD (mejor para visualizar)
        'sbert'        → Sentence-BERT multilingüe ← Recomendado para clustering

    sbert_model: Modelo de HuggingFace a usar cuando method='sbert'.
        'paraphrase-multilingual-MiniLM-L12-v2'  ← recomendado (rápido + preciso)
        'hiiamsid/sentence_similarity_spanish_es' ← alternativa solo español

    svd_components: Número de dimensiones para la reducción SVD.
        128 es un buen balance para clustering con K-Means.

    tfidf_max_features: Vocabulario máximo para TF-IDF.

    normalize_vectors: Si True, normaliza los vectores a norma unitaria
        (recomendado para clustering con K-Means y similitud coseno).

    batch_size: Tamaño de lote para encoding con SBERT (afecta uso de RAM).
    """

    method: str = "sbert"
    sbert_model: str = "paraphrase-multilingual-MiniLM-L12-v2"
    svd_components: int = 128
    tfidf_max_features: int = 5000
    normalize_vectors: bool = True
    batch_size: int = 64


# ─── Resultado ────────────────────────────────────────────────────────────────
@dataclass
class TransformResult:
    """Resultado devuelto por el transformer con los vectores y metadatos."""

    success: bool
    vectors: Optional[np.ndarray] = None
    method_used: str = ""
    n_comments: int = 0
    vector_dim: int = 0
    warnings: list = field(default_factory=list)
    errors: list = field(default_factory=list)

    def summary(self) -> str:
        lines = [
            "─" * 55,
            "🔢  RESUMEN DE VECTORIZACIÓN",
            "─" * 55,
            f"  Estado          : {'✅ Exitoso' if self.success else '❌ Fallido'}",
            f"  Método usado    : {self.method_used}",
            f"  Comentarios     : {self.n_comments:,}",
            f"  Dimensión vector: {self.vector_dim}",
        ]
        if self.warnings:
            lines.append("\n  ⚠️  Advertencias:")
            for w in self.warnings:
                lines.append(f"     · {w}")
        if self.errors:
            lines.append("\n  ❌  Errores:")
            for e in self.errors:
                lines.append(f"     · {e}")
        lines.append("─" * 55)
        return "\n".join(lines)


# ─── Transformer principal ────────────────────────────────────────────────────
class CommentTransformer:
    """
    Vectoriza comentarios de encuestas para su uso en clustering.

    Uso básico (recomendado):
        transformer = CommentTransformer()
        result = transformer.transform(df["comentario"])
        if result.success:
            vectors = result.vectors  # np.ndarray shape (n, 384)

    Embeber textos arbitrarios (para semantic_matcher / categorías KB):
        transformer = CommentTransformer()
        transformer._ensure_sbert_loaded()
        vectors = transformer.embed_texts(["texto uno", "texto dos"])
        # vectors.shape → (2, 384)

    Uso con TF-IDF (sin internet / más rápido):
        config = TransformerConfig(method="tfidf_svd")
        transformer = CommentTransformer(config=config)
        result = transformer.transform(df["comentario"])

    Uso desde otro módulo (clustering.py):
        from src.preprocessing.transformer import CommentTransformer, TransformerConfig
        transformer = CommentTransformer()
        result = transformer.transform(df["comentario"])
        vectors = result.vectors
    """

    def __init__(self, config: Optional[TransformerConfig] = None):
        self.config = config or TransformerConfig()
        self._sbert_model = None  # Lazy loading: se carga solo cuando se necesita

    # ── Punto de entrada principal ────────────────────────────────────────────
    def transform(self, comments: pd.Series) -> TransformResult:
        """
        Vectoriza una Serie de comentarios de texto.

        Args:
            comments: pd.Series con los comentarios a vectorizar.
                      Debe ser la columna 'comentario' del DataFrame
                      retornado por csv_loader.py (ya limpia y sin nulos).

        Returns:
            TransformResult con los vectores y métricas del proceso.

        Ejemplo:
            result = transformer.transform(df["comentario"])
            vectors = result.vectors  # shape: (n_comentarios, dimensiones)
        """
        result = TransformResult(success=False)

        # Validar entrada
        if self._validate_input(comments, result):
            return result

        method = self.config.method.lower()

        # ── Preparar textos según el método ──────────────────────────────────
        # SBERT: preservar casing original — el modelo multilingüe fue entrenado
        # con texto en su forma natural y es sensible a mayúsculas/minúsculas.
        # TF-IDF: convertir a minúsculas para normalizar el vocabulario.
        if method == "sbert":
            texts = self._prepare_texts(comments, result, lowercase=False)
        else:
            texts = self._prepare_texts(comments, result, lowercase=True)

        result.n_comments = len(texts)

        logger.info(
            f"Vectorizando {result.n_comments:,} comentarios "
            f"con método '{self.config.method}'..."
        )

        # ── Ejecutar vectorización ────────────────────────────────────────────
        try:
            if method == "tfidf":
                vectors = self._transform_tfidf(texts)
                result.method_used = "TF-IDF"

            elif method == "tfidf_svd":
                vectors = self._transform_tfidf_svd(texts)
                result.method_used = f"TF-IDF + SVD ({self.config.svd_components}d)"

            elif method == "sbert":
                vectors = self._transform_sbert(texts, result)
                result.method_used = f"Sentence-BERT ({self.config.sbert_model})"

            else:
                result.errors.append(
                    f"Método '{self.config.method}' no reconocido. "
                    "Usa: 'tfidf', 'tfidf_svd' o 'sbert'."
                )
                return result

        except Exception as e:
            result.errors.append(f"Error durante la vectorización: {e}")
            logger.error(f"Error en vectorización: {e}")
            return result

        # ── Normalizar ────────────────────────────────────────────────────────
        if self.config.normalize_vectors:
            vectors = normalize(vectors, norm="l2")

        result.vectors = vectors
        result.vector_dim = vectors.shape[1]
        result.success = True

        logger.info(
            f"Vectorización exitosa. Shape: {vectors.shape} | "
            f"Método: {result.method_used}"
        )
        return result

    # ── Embedding de textos arbitrarios (para semantic_matcher) ──────────────
    def embed_texts(self, texts: list[str], normalize_output: bool = True) -> Optional[np.ndarray]:
        """
        Embebe una lista de strings arbitrarios usando SBERT.

        A diferencia de transform(), este método:
          - Acepta list[str] en lugar de pd.Series
          - No aplica limpieza agresiva (preserva el texto tal cual)
          - Está diseñado para embeber los nombres de categorías KB,
            centroides de referencia, o cualquier texto corto

        Usado principalmente por semantic_matcher.py para construir
        los embeddings de referencia de las categorías KB.

        Args:
            texts: Lista de strings a embeber. Pueden ser nombres de
                   categorías ("Plataforma lenta o con intermitencia"),
                   frases de referencia, o comentarios individuales.
            normalize_output: Si True, normaliza los vectores (L2).
                              Recomendado para similitud coseno.

        Returns:
            np.ndarray de shape (len(texts), 384), o None si SBERT
            no está disponible.

        Ejemplo:
            transformer = CommentTransformer()
            category_names = ["Plataforma lenta", "Error técnico", "Retención cobros"]
            embeddings = transformer.embed_texts(category_names)
            # embeddings.shape → (3, 384)
        """
        if not texts:
            logger.warning("embed_texts: lista vacía, retornando None")
            return None

        # Cargar modelo si no está cargado
        dummy_result = TransformResult(success=False)
        model = self._load_sbert_model(dummy_result)

        if model is None:
            # Mostrar el error REAL capturado por _load_sbert_model
            # (ej: "No instalado", "sin conexión", "modelo no encontrado")
            # en lugar de un mensaje genérico que oculta la causa.
            detalle = "; ".join(dummy_result.errors) if dummy_result.errors else "causa desconocida"
            logger.error(f"embed_texts: no se pudo cargar SBERT. Detalle: {detalle}")
            return None

        try:
            # Preservar texto original — sin lowercase, sin strip agresivo
            clean_texts = [str(t).strip() for t in texts if t and str(t).strip()]

            if not clean_texts:
                return None

            vectors = model.encode(
                clean_texts,
                batch_size=self.config.batch_size,
                show_progress_bar=False,   # Sin barra para uso interno
                convert_to_numpy=True,
            )

            if normalize_output:
                vectors = normalize(vectors, norm="l2")

            logger.debug(f"embed_texts: {len(clean_texts)} textos → shape {vectors.shape}")
            return vectors

        except Exception as e:
            logger.error(f"embed_texts: error durante encoding: {e}")
            return None

    def _ensure_sbert_loaded(self) -> bool:
        """
        Carga el modelo SBERT si no está cargado.
        Retorna True si el modelo está disponible.

        Útil para pre-calentar el modelo antes de llamar embed_texts
        en un contexto donde el tiempo de primera carga importa.

        Ejemplo:
            transformer = CommentTransformer()
            if transformer._ensure_sbert_loaded():
                embeddings = transformer.embed_texts(category_names)
        """
        if self._sbert_model is not None:
            return True
        dummy = TransformResult(success=False)
        model = self._load_sbert_model(dummy)
        return model is not None

    # ── Método 1: TF-IDF ──────────────────────────────────────────────────────
    def _transform_tfidf(self, texts: list[str]) -> np.ndarray:
        """
        TF-IDF clásico.

        Cuándo usarlo:
            - Cuando no hay internet para descargar modelos
            - Prototipado rápido o baseline
            - Comentarios muy cortos donde SBERT no aporta mucho

        Limitación:
            No captura semántica: 'no funciona' y 'falla el sistema'
            serían vectores distintos aunque signifiquen lo mismo.
        """
        vectorizer = TfidfVectorizer(
            max_features=self.config.tfidf_max_features,
            ngram_range=(1, 2),
            min_df=2,
            max_df=0.95,
            sublinear_tf=True,
            strip_accents="unicode",
        )
        matrix = vectorizer.fit_transform(texts)
        return matrix.toarray()

    # ── Método 2: TF-IDF + SVD ────────────────────────────────────────────────
    def _transform_tfidf_svd(self, texts: list[str]) -> np.ndarray:
        """
        TF-IDF con reducción de dimensionalidad via SVD (Latent Semantic Analysis).

        Cuándo usarlo:
            - Offline, pero necesitas mejor calidad que TF-IDF puro
            - Comentarios medianos con vocabulario variado
            - Cuando quieres visualizar en 2D/3D (svd_components=2 o 3)

        Ventaja sobre TF-IDF puro:
            Captura semántica latente y reduce ruido del vocabulario.
        """
        vectorizer = TfidfVectorizer(
            max_features=self.config.tfidf_max_features,
            ngram_range=(1, 2),
            min_df=2,
            max_df=0.95,
            sublinear_tf=True,
            strip_accents="unicode",
        )
        tfidf_matrix = vectorizer.fit_transform(texts)

        n_components = min(
            self.config.svd_components,
            tfidf_matrix.shape[0] - 1,
            tfidf_matrix.shape[1],
        )
        if n_components < self.config.svd_components:
            logger.warning(
                f"SVD: reducido svd_components de {self.config.svd_components} "
                f"a {n_components} por pocos documentos."
            )

        svd = TruncatedSVD(n_components=n_components, random_state=42)
        reduced = svd.fit_transform(tfidf_matrix)

        explained = svd.explained_variance_ratio_.sum()
        logger.info(f"SVD: varianza explicada = {explained:.1%} con {n_components} componentes")

        return reduced

    # ── Método 3: Sentence-BERT ───────────────────────────────────────────────
    def _transform_sbert(self, texts: list[str], result: TransformResult) -> np.ndarray:
        """
        Sentence-BERT con modelo multilingüe optimizado para español.

        Cuándo usarlo:
            - ✅ Producción: mejor calidad semántica
            - Comentarios donde el significado importa más que las palabras exactas
            - Clustering donde quieres agrupar ideas similares aunque usen
              palabras distintas ('no carga', 'la app falla', 'error al abrir')

        Modelo por defecto:
            'paraphrase-multilingual-MiniLM-L12-v2'
            → 384 dimensiones, multilingüe, ~120MB, excelente para español
            → Primera ejecución descarga el modelo (~1-2 min)
            → Ejecuciones siguientes usan caché local automáticamente

        IMPORTANTE — casing:
            Este método recibe textos SIN convertir a minúsculas.
            El modelo multilingüe fue entrenado con texto en su forma
            natural y produce mejores embeddings preservando el casing.
        """
        model = self._load_sbert_model(result)
        if model is None:
            raise RuntimeError(
                f"No se pudo cargar el modelo SBERT '{self.config.sbert_model}'. "
                "Verifica tu conexión a internet o usa method='tfidf_svd'."
            )

        logger.info(
            f"Generando embeddings con '{self.config.sbert_model}' "
            f"(batch_size={self.config.batch_size})..."
        )

        embeddings = model.encode(
            texts,
            batch_size=self.config.batch_size,
            show_progress_bar=True,
            convert_to_numpy=True,
        )
        return embeddings

    def _load_sbert_model(self, result: TransformResult):
        """Carga el modelo SBERT con lazy loading (solo la primera vez)."""
        if self._sbert_model is not None:
            return self._sbert_model
        try:
            from sentence_transformers import SentenceTransformer
            logger.info(
                f"Cargando modelo SBERT '{self.config.sbert_model}'... "
                "(primera vez: descarga ~120MB, luego usa caché)"
            )
            self._sbert_model = SentenceTransformer(self.config.sbert_model)
            logger.info("Modelo SBERT cargado correctamente.")
            return self._sbert_model
        except ImportError:
            result.errors.append(
                "sentence-transformers no está instalado. "
                "Ejecuta: pip install sentence-transformers"
            )
            return None
        except Exception as e:
            result.errors.append(f"Error cargando modelo SBERT: {e}")
            return None

    # ── Validación y preparación ──────────────────────────────────────────────
    def _validate_input(self, comments: pd.Series, result: TransformResult) -> bool:
        """Valida que la entrada sea una Serie válida con texto. Retorna True si hay error."""
        if not isinstance(comments, pd.Series):
            result.errors.append(
                "El argumento 'comments' debe ser un pd.Series. "
                "Pasa df['comentario'] directamente."
            )
            return True

        non_null = comments.dropna()
        non_null = non_null[non_null.str.strip() != ""]

        if len(non_null) == 0:
            result.errors.append(
                "La Serie de comentarios está vacía o todos son nulos. "
                "Asegúrate de usar el DataFrame retornado por csv_loader.py."
            )
            return True

        if len(non_null) < len(comments):
            result.warnings.append(
                f"Se encontraron {len(comments) - len(non_null):,} comentarios "
                "nulos o vacíos que serán ignorados."
            )

        return False

    def _prepare_texts(
        self,
        comments: pd.Series,
        result: TransformResult,
        lowercase: bool = True,
    ) -> list[str]:
        """
        Limpia y convierte la Serie a lista de strings para vectorización.

        Args:
            lowercase: Si True (para TF-IDF), convierte a minúsculas para
                       normalizar el vocabulario.
                       Si False (para SBERT), preserva el casing original
                       ya que el modelo multilingüe es sensible a él.
        """
        texts = comments.dropna().astype(str).str.strip()

        if lowercase:
            texts = texts.str.lower()

        texts = texts[texts != ""].tolist()

        if len(texts) < 10:
            result.warnings.append(
                f"Solo hay {len(texts)} comentarios. "
                "El clustering puede no ser representativo con tan pocos datos."
            )

        return texts


# ─── Función de acceso rápido ─────────────────────────────────────────────────
def transform_comments(
    comments: pd.Series,
    method: str = "sbert",
    verbose: bool = True,
) -> Optional[np.ndarray]:
    """
    Vectoriza comentarios con una sola línea de código.

    Args:
        comments : pd.Series con los comentarios (columna 'comentario' del CSV).
        method   : 'tfidf', 'tfidf_svd' o 'sbert' (recomendado).
        verbose  : Si True, imprime el resumen en consola.

    Returns:
        np.ndarray con los vectores, o None si hubo error.

    Ejemplo de uso completo:
        from src.ingestion.csv_loader import load_survey_csv
        from src.preprocessing.transformer import transform_comments

        df = load_survey_csv("data/raw/Encuestas_Satisfaccion_Abril.csv")
        vectors = transform_comments(df["comentario"])
        # vectors.shape → (1122, 384)  # 1122 comentarios, 384 dimensiones SBERT
    """
    config = TransformerConfig(method=method)
    transformer = CommentTransformer(config=config)
    result = transformer.transform(comments)

    if verbose:
        print(result.summary())

    return result.vectors if result.success else None


# ─── Prueba desde terminal ────────────────────────────────────────────────────
if __name__ == "__main__":
    import sys
    sys.path.append(".")

    csv_path = (
        sys.argv[1]
        if len(sys.argv) > 1
        else "data/raw/Encuestas_Satisfaccion_Abril.csv"
    )

    try:
        from src.ingesta.csv_loader import load_survey_csv
        df = load_survey_csv(csv_path, verbose=False)
        comments = df["comentario"] if df is not None else None
    except Exception:
        print("CSV no encontrado. Usando comentarios de ejemplo.\n")
        comments = pd.Series([
            "No puedo ver mis aportes, la página no carga",
            "Excelente servicio, todo funcionó perfecto",
            "El proceso de retiro es muy demorado y confuso",
            "La app se cierra sola cuando intento consultar saldo",
            "Muy fácil de usar, estoy muy satisfecho",
            "No encuentro la opción para descargar el certificado",
            "El sistema falla constantemente, necesitan mejorarlo",
            "Rápido y sencillo, sin inconvenientes",
            "No me dejó completar la transacción, salió error",
            "Buena experiencia, el trámite fue ágil",
        ])

    if comments is not None:
        print(f"\nProbando los 3 métodos con {len(comments)} comentarios...\n")

        for method in ["tfidf", "tfidf_svd", "sbert"]:
            print(f"\n{'='*55}")
            print(f"Método: {method.upper()}")
            vectors = transform_comments(comments, method=method, verbose=True)
            if vectors is not None:
                print(f"Shape resultante: {vectors.shape}")

        # Probar embed_texts con categorías KB
        print(f"\n{'='*55}")
        print("Probando embed_texts() con nombres de categorías KB...")
        transformer = CommentTransformer()
        category_names = [
            "Plataforma lenta o con intermitencia",
            "Error técnico o falla del sistema",
            "Problemas con autenticación biométrica o facial",
            "Inconformidad con retenciones o impuestos",
            "Proceso rápido, fácil y ágil",
        ]
        embs = transformer.embed_texts(category_names)
        if embs is not None:
            print(f"Shape: {embs.shape}  ← ({len(category_names)} categorías × 384 dims)")
            # Verificar que categorías distintas producen vectores distintos
            from sklearn.metrics.pairwise import cosine_similarity
            sim = cosine_similarity(embs)
            print(f"\nSimilitud coseno entre categorías (debería ser baja entre categorías distintas):")
            for i, cat in enumerate(category_names):
                sims = [f"{sim[i,j]:.2f}" for j in range(len(category_names)) if i != j]
                print(f"  '{cat[:40]}': {sims}")