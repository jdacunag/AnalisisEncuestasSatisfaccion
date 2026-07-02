import logging
import time
import numpy as np
import pandas as pd
from dataclasses import dataclass, field
from typing import Optional
 
from src.ingesta.csv_loader import SurveyCSVLoader, LoaderConfig, LoadResult
from src.processing.transformer import CommentTransformer, TransformerConfig, TransformResult
 
logger = logging.getLogger("pipeline")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
 
 
# ─── Configuración del pipeline ───────────────────────────────────────────────
@dataclass
class PipelineConfig:
    """
    Configuración unificada del pipeline completo.
 
    Agrupa LoaderConfig y TransformerConfig para que desde Streamlit
    solo haya que tocar un objeto de configuración.
 
    Parámetros clave:
        vectorization_method : 'sbert' (recomendado) | 'tfidf' | 'tfidf_svd'
        only_with_comments   : Si True, solo procesa filas con comentario
        comment_column       : Nombre de la columna de comentarios en el CSV
        verbose              : Si True, imprime resúmenes en consola
    """
    # ── Loader ────────────────────────────────────────────────────────────────
    comment_column: str = "comentario"
    only_with_comments: bool = True
    max_file_size_mb: float = 100.0
 
    # ── Transformer ───────────────────────────────────────────────────────────
    vectorization_method: str = "sbert"
    sbert_model: str = "paraphrase-multilingual-MiniLM-L12-v2"
    svd_components: int = 128
    normalize_vectors: bool = True
    batch_size: int = 64
 
    # ── Pipeline ──────────────────────────────────────────────────────────────
    verbose: bool = True
 
 
# ─── Resultado del pipeline ───────────────────────────────────────────────────
@dataclass
class PipelineResult:
    """
    Resultado consolidado del pipeline completo.
 
    Atributos principales:
        success    : True si todo el proceso fue exitoso
        df         : DataFrame limpio con comentarios y columnas enriquecidas
        vectors    : np.ndarray con los vectores listos para clustering
                     Shape: (n_comentarios, dimensiones_vector)
        loader_result     : Resultado detallado del paso de carga
        transform_result  : Resultado detallado del paso de vectorización
        elapsed_seconds   : Tiempo total del pipeline en segundos
    """
    success: bool
    df: Optional[pd.DataFrame] = None
    vectors: Optional[np.ndarray] = None
    loader_result: Optional[LoadResult] = None
    transform_result: Optional[TransformResult] = None
    elapsed_seconds: float = 0.0
    errors: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
 
    def summary(self) -> str:
        lines = [
            "═" * 55,
            "🚀  RESUMEN DEL PIPELINE — PROTECCIÓN",
            "═" * 55,
            f"  Estado final      : {'✅ Exitoso' if self.success else '❌ Fallido'}",
            f"  Tiempo total      : {self.elapsed_seconds:.1f}s",
        ]
 
        if self.loader_result:
            lr = self.loader_result
            lines += [
                "",
                "  📥  PASO 1 — Carga del CSV",
                f"     Filas totales    : {lr.total_rows:,}",
                f"     Con comentario   : {lr.rows_with_comment:,}",
                f"     Sin comentario   : {lr.rows_without_comment:,}",
                f"     Duplicados       : {lr.duplicate_rows:,}",
                f"     Encoding         : {lr.detected_encoding}",
            ]
 
        if self.transform_result:
            tr = self.transform_result
            lines += [
                "",
                "  🔢  PASO 2 — Vectorización",
                f"     Método           : {tr.method_used}",
                f"     Comentarios      : {tr.n_comments:,}",
                f"     Dimensión vector : {tr.vector_dim}",
                f"     Shape final      : {self.vectors.shape if self.vectors is not None else 'N/A'}",
            ]
 
        all_warnings = self.warnings[:]
        if self.loader_result:
            all_warnings.extend(self.loader_result.warnings)
        if self.transform_result:
            all_warnings.extend(self.transform_result.warnings)
 
        if all_warnings:
            lines.append("\n  ⚠️  Advertencias:")
            for w in set(all_warnings):
                lines.append(f"     · {w}")
 
        all_errors = self.errors[:]
        if self.loader_result:
            all_errors.extend(self.loader_result.errors)
        if self.transform_result:
            all_errors.extend(self.transform_result.errors)
 
        if all_errors:
            lines.append("\n  ❌  Errores:")
            for e in all_errors:
                lines.append(f"     · {e}")
 
        lines.append("═" * 55)
        return "\n".join(lines)
 
    @property
    def n_comments(self) -> int:
        """Número de comentarios procesados."""
        return len(self.df) if self.df is not None else 0
 
    @property
    def vector_shape(self) -> Optional[tuple]:
        """Shape del array de vectores."""
        return self.vectors.shape if self.vectors is not None else None
 
 
# ─── Pipeline principal ───────────────────────────────────────────────────────
class SurveyPipeline:
    """
    Orquesta el flujo completo: carga CSV → limpieza → vectorización.
 
    Ejemplo de uso desde Streamlit (app/pages/upload.py):
        import streamlit as st
        from src.pipeline import SurveyPipeline
 
        pipeline = SurveyPipeline()
 
        uploaded = st.file_uploader("Sube el CSV de encuestas", type="csv")
        if uploaded:
            with st.spinner("Procesando..."):
                result = pipeline.run_from_streamlit(uploaded)
 
            if result.success:
                st.success(f"✅ {result.n_comments:,} comentarios vectorizados")
                st.dataframe(result.df[["canal", "modulo", "satisfaccion", "comentario"]])
                # Pasar result.vectors y result.df a clustering.py
            else:
                for error in result.errors:
                    st.error(error)
 
    Ejemplo de uso desde terminal o notebook:
        from src.pipeline import SurveyPipeline
        pipeline = SurveyPipeline()
        result = pipeline.run("data/raw/Encuestas_Satisfaccion_Abril.csv")
        print(result.summary())
        vectors = result.vectors
        df = result.df
    """
 
    def __init__(self, config: Optional[PipelineConfig] = None):
        self.config = config or PipelineConfig()
        self._loader = self._build_loader()
        self._transformer = self._build_transformer()
 
    # ── Carga desde ruta en disco ─────────────────────────────────────────────
    def run(self, file_path: str) -> PipelineResult:
        """
        Ejecuta el pipeline completo desde una ruta de archivo en disco.
 
        Args:
            file_path: Ruta al CSV de encuestas.
 
        Returns:
            PipelineResult con df, vectors y métricas de cada paso.
        """
        logger.info(f"Pipeline iniciado para: {file_path}")
        start = time.time()
        result = PipelineResult(success=False)
 
        # ── Paso 1: Cargar CSV ────────────────────────────────────────────────
        logger.info("Paso 1/2 → Cargando CSV...")
        load_result = self._loader.load(file_path)
        result.loader_result = load_result
 
        if not load_result.success:
            result.errors.extend(load_result.errors)
            result.elapsed_seconds = time.time() - start
            logger.error("Pipeline detenido: error en carga del CSV.")
            return result
 
        if self.config.verbose:
            print(load_result.summary())
 
        # ── Paso 2: Vectorizar comentarios ────────────────────────────────────
        logger.info("Paso 2/2 → Vectorizando comentarios...")
        transform_result = self._transformer.transform(
            load_result.df[self.config.comment_column]
        )
        result.transform_result = transform_result
 
        if not transform_result.success:
            result.errors.extend(transform_result.errors)
            result.elapsed_seconds = time.time() - start
            logger.error("Pipeline detenido: error en vectorización.")
            return result
 
        if self.config.verbose:
            print(transform_result.summary())
 
        # ── Resultado final ───────────────────────────────────────────────────
        result.df = load_result.df
        result.vectors = transform_result.vectors
        result.success = True
        result.elapsed_seconds = time.time() - start
 
        logger.info(
            f"Pipeline completado en {result.elapsed_seconds:.1f}s. "
            f"Shape vectores: {result.vectors.shape}"
        )
 
        if self.config.verbose:
            print(result.summary())
 
        return result
 
    # ── Carga desde Streamlit UploadedFile ────────────────────────────────────
    def run_from_streamlit(self, uploaded_file) -> PipelineResult:
        """
        Ejecuta el pipeline completo desde un archivo subido en Streamlit.
 
        Args:
            uploaded_file: Objeto retornado por st.file_uploader().
 
        Returns:
            PipelineResult con df, vectors y métricas de cada paso.
 
        Ejemplo en app/pages/upload.py:
            uploaded = st.file_uploader("Sube el CSV", type="csv")
            if uploaded:
                result = pipeline.run_from_streamlit(uploaded)
                if result.success:
                    st.session_state["pipeline_result"] = result
        """
        logger.info(f"Pipeline Streamlit iniciado para: {getattr(uploaded_file, 'name', '?')}")
        start = time.time()
        result = PipelineResult(success=False)
 
        # ── Paso 1: Cargar desde Streamlit ────────────────────────────────────
        logger.info("Paso 1/2 → Cargando archivo de Streamlit...")
        load_result = self._loader.load_from_streamlit(uploaded_file)
        result.loader_result = load_result
 
        if not load_result.success:
            result.errors.extend(load_result.errors)
            result.elapsed_seconds = time.time() - start
            return result
 
        # ── Paso 2: Vectorizar ────────────────────────────────────────────────
        logger.info("Paso 2/2 → Vectorizando comentarios...")
        transform_result = self._transformer.transform(
            load_result.df[self.config.comment_column]
        )
        result.transform_result = transform_result
 
        if not transform_result.success:
            result.errors.extend(transform_result.errors)
            result.elapsed_seconds = time.time() - start
            return result
 
        # ── Resultado final ───────────────────────────────────────────────────
        result.df = load_result.df
        result.vectors = transform_result.vectors
        result.success = True
        result.elapsed_seconds = time.time() - start
 
        logger.info(
            f"Pipeline Streamlit completado en {result.elapsed_seconds:.1f}s. "
            f"Shape vectores: {result.vectors.shape}"
        )
        return result
 
    # ── Builders internos ─────────────────────────────────────────────────────
    def _build_loader(self) -> SurveyCSVLoader:
        config = LoaderConfig(
            comment_column=self.config.comment_column,
            only_with_comments=self.config.only_with_comments,
            max_file_size_mb=self.config.max_file_size_mb,
        )
        return SurveyCSVLoader(config=config)
 
    def _build_transformer(self) -> CommentTransformer:
        config = TransformerConfig(
            method=self.config.vectorization_method,
            sbert_model=self.config.sbert_model,
            svd_components=self.config.svd_components,
            normalize_vectors=self.config.normalize_vectors,
            batch_size=self.config.batch_size,
        )
        return CommentTransformer(config=config)
 
 
# ─── Función de acceso rápido ─────────────────────────────────────────────────
def run_pipeline(
    file_path: str,
    method: str = "sbert",
    verbose: bool = True,
) -> PipelineResult:
    """
    Ejecuta el pipeline completo con una sola línea desde terminal o notebook.
 
    Args:
        file_path : Ruta al CSV de encuestas.
        method    : Método de vectorización ('sbert', 'tfidf', 'tfidf_svd').
        verbose   : Si True, imprime resúmenes de cada paso.
 
    Returns:
        PipelineResult con df y vectors listos para clustering.py.
 
    Ejemplo en notebook (02_prueba_clustering.ipynb):
        from src.pipeline import run_pipeline
        result = run_pipeline("data/raw/Encuestas_Satisfaccion_Abril.csv")
        vectors = result.vectors   # → pasar a clustering.py
        df      = result.df        # → pasar a report_generator.py
    """
    config = PipelineConfig(vectorization_method=method, verbose=verbose)
    pipeline = SurveyPipeline(config=config)
    return pipeline.run(file_path)
 
 
# ─── Prueba desde terminal ────────────────────────────────────────────────────
if __name__ == "__main__":
    import sys
 
    csv_path = (
        sys.argv[1]
        if len(sys.argv) > 1
        else "data/raw/Encuestas_Satisfaccion_Abril.csv"
    )
 
    # Probar con TF-IDF (no requiere internet) para validación rápida
    method = sys.argv[2] if len(sys.argv) > 2 else "tfidf_svd"
 
    print(f"\n🔗 Probando pipeline: {csv_path} | método: {method}\n")
    result = run_pipeline(csv_path, method=method)
 
    if result.success:
        print(f"\n✅ Pipeline exitoso.")
        print(f"   DataFrame : {result.df.shape}")
        print(f"   Vectores  : {result.vectors.shape}")
        print(f"\nColumnas disponibles para clustering:")
        print(f"   {list(result.df.columns)}")
        print(f"\nMuestra de comentarios procesados:")
        print(
            result.df[["canal", "modulo", "satisfaccion", "comentario"]]
            .head(5)
            .to_string(index=False)
        )
    else:
        print("\n❌ Pipeline falló. Revisa los errores arriba.")