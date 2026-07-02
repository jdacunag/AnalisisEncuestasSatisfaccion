import logging
import re
import numpy as np
import pandas as pd
from dataclasses import dataclass, field
from typing import Optional
 
logger = logging.getLogger("sentiment")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
 
 
# ─── Constantes de dominio ────────────────────────────────────────────────────
 
# Mapeo de etiquetas del modelo → emociones del proyecto
EMOTION_MAP = {
    "joy":      "Alegría",
    "sadness":  "Frustración",
    "anger":    "Frustración",
    "disgust":  "Frustración",
    "fear":     "Urgencia",
    "surprise": "Urgencia",
    "others":   "Confusión",
}
 
# Emoji por emoción
EMOTION_EMOJI = {
    "Alegría":     "😊",
    "Frustración": "😤",
    "Urgencia":    "⚠️",
    "Confusión":   "😕",
}
 
# Color por emoción (para dashboard)
EMOTION_COLOR = {
    "Alegría":     "#27AE60",
    "Frustración": "#C0392B",
    "Urgencia":    "#E08A00",
    "Confusión":   "#6B7A8D",
}
 
# ── Diccionario léxico para el fallback offline ───────────────────────────────
LEXICON = {
    "Alegría": [
        "excelente", "genial", "perfecto", "gracias", "bueno", "bien",
        "satisfecho", "satisfecha", "feliz", "agradecido", "agradecida",
        "rápido", "fácil", "sencillo", "claro", "eficiente", "efectivo",
        "funciona", "funcionó", "resolvieron", "ayudaron", "amable",
        "atención", "servicio", "recomiendo", "útil", "práctico",
    ],
    "Frustración": [
        "malo", "mal", "pésimo", "terrible", "horrible", "error",
        "falla", "fallo", "no funciona", "no carga", "demora", "demorado",
        "lento", "lenta", "frustrado", "frustrada", "molesto", "molesta",
        "insatisfecho", "queja", "problema", "inconveniente", "difícil",
        "complicado", "rechazado", "rechazada", "bloqueado", "bloqueada",
        "no pude", "no puedo", "imposible", "nunca", "siempre falla",
        "no sirve", "deficiente", "decepcionante",
    ],
    "Urgencia": [
        "urgente", "urgencia", "inmediato", "inmediatamente", "ya",
        "necesito", "necesita", "ayuda", "socorro", "favor", "por favor",
        "dinero", "plata", "fondos", "retiro", "pensión", "cesantías",
        "deuda", "vence", "vencimiento", "plazo", "crítico", "grave",
        "importante", "pronto", "rápido", "emergencia", "solución",
    ],
    "Confusión": [
        "no entiendo", "no entendí", "confundido", "confundida", "confuso",
        "no sé", "no encuentro", "dónde", "cómo", "qué significa",
        "no aparece", "no veo", "perdido", "perdida", "extraño",
        "raro", "no sé cómo", "no comprendo", "instrucciones", "pasos",
        "proceso", "trámite", "formulario", "opción", "menú",
    ],
}
 
 
# ─── Configuración ────────────────────────────────────────────────────────────
@dataclass
class SentimentConfig:
    """
    Parámetros de configuración del analizador de emociones.
 
    model_name    : Modelo de HuggingFace a usar.
                    Por defecto: 'pysentimiento/robertuito-emotion-analysis'
                    Alternativa más ligera: 'finiteautomata/beto-emotion-analysis'
 
    use_gpu       : Si True, usa CUDA si está disponible (más rápido).
                    En CPU con 1.122 comentarios tarda ~2-4 min.
 
    batch_size    : Comentarios procesados por lote. Reducir si hay OOM.
 
    fallback_offline : Si True, usa el analizador léxico cuando el modelo
                       no puede cargarse (sin internet o sin memoria).
 
    comment_column   : Nombre de la columna con los comentarios.
 
    min_text_length  : Comentarios más cortos que esto se clasifican
                       directamente como 'Confusión' sin pasar por el modelo.
    """
    model_name: str = "pysentimiento/robertuito-emotion-analysis"
    use_gpu: bool = False
    batch_size: int = 32
    fallback_offline: bool = True
    comment_column: str = "comentario"
    min_text_length: int = 5
 
 
# ─── Resultado ────────────────────────────────────────────────────────────────
@dataclass
class SentimentResult:
    """Resultado del análisis de emociones."""
 
    success: bool
    df: Optional[pd.DataFrame] = None
    method_used: str = ""
    n_analyzed: int = 0
    emotion_distribution: dict = field(default_factory=dict)
    warnings: list = field(default_factory=list)
    errors: list = field(default_factory=list)
 
    def summary(self) -> str:
        lines = [
            "─" * 55,
            "😊  RESUMEN DE ANÁLISIS DE EMOCIONES",
            "─" * 55,
            f"  Estado          : {'✅ Exitoso' if self.success else '❌ Fallido'}",
            f"  Método usado    : {self.method_used}",
            f"  Comentarios     : {self.n_analyzed:,}",
        ]
        if self.emotion_distribution:
            lines.append("\n  Distribución de emociones:")
            for emo, data in self.emotion_distribution.items():
                emoji = EMOTION_EMOJI.get(emo, "")
                lines.append(
                    f"     {emoji} {emo:<14}: "
                    f"{data['count']:>5,} comentarios ({data['pct']:.1f}%)"
                )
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
 
 
# ─── Analizador principal ─────────────────────────────────────────────────────
class SentimentAnalyzer:
    """
    Analiza la emoción predominante en comentarios de encuestas en español.
 
    Detecta 4 emociones relevantes para canales digitales:
        😊 Alegría     → Comentarios satisfechos, positivos
        😤 Frustración → Quejas, errores, experiencias negativas
        ⚠️  Urgencia    → Necesidades críticas, trámites urgentes
        😕 Confusión   → Dudas, desorientación, falta de claridad
 
    Uso básico:
        analyzer = SentimentAnalyzer()
        df_enriquecido = analyzer.analyze(df)
        # df_enriquecido tiene columnas 'emocion', 'emocion_score', etc.
 
    Uso desde pipeline completo:
        from src.analysis.sentiment import SentimentAnalyzer
        from src.pipeline import run_pipeline
        from src.analysis.clustering import CommentClusterer
 
        pipe    = run_pipeline("data/raw/Encuestas_Satisfaccion_Abril.csv")
        cr      = CommentClusterer().fit(pipe.vectors, pipe.df)
        analyzer = SentimentAnalyzer()
        result  = analyzer.analyze(cr.df)
        if result.success:
            df = result.df  # tiene cluster + emocion
 
    Uso con fallback offline (sin internet):
        config   = SentimentConfig(fallback_offline=True)
        analyzer = SentimentAnalyzer(config=config)
        result   = analyzer.analyze(df)
    """
 
    def __init__(self, config: Optional[SentimentConfig] = None):
        self.config = config or SentimentConfig()
        self._model = None
        self._model_loaded = False
 
    # ── Punto de entrada principal ────────────────────────────────────────────
    def analyze(self, df: pd.DataFrame) -> SentimentResult:
        """
        Analiza las emociones de los comentarios y enriquece el DataFrame.
 
        Args:
            df: DataFrame con columna 'comentario' (salida de clustering.py).
 
        Returns:
            SentimentResult con df enriquecido y distribución de emociones.
        """
        result = SentimentResult(success=False)
 
        # Validar entrada
        if not self._validate(df, result):
            return result
 
        col = self.config.comment_column
        texts = df[col].fillna("").astype(str).str.strip().tolist()
        result.n_analyzed = len(texts)
 
        logger.info(f"Analizando emociones en {result.n_analyzed:,} comentarios...")
 
        # Intentar con modelo NLP primero
        emotions_raw, scores, method = self._run_model(texts, result)
 
        # Mapear a etiquetas del proyecto
        emotions_mapped = [EMOTION_MAP.get(e, "Confusión") for e in emotions_raw]
 
        # Agregar columnas al DataFrame
        df_out = df.copy()
        df_out["emocion"]       = emotions_mapped
        df_out["emocion_score"] = scores
        df_out["emocion_raw"]   = emotions_raw
        df_out["emocion_emoji"] = [EMOTION_EMOJI.get(e, "😕") for e in emotions_mapped]
 
        # Manejar comentarios muy cortos
        short_mask = df_out[col].str.len() < self.config.min_text_length
        if short_mask.sum() > 0:
            df_out.loc[short_mask, "emocion"]       = "Confusión"
            df_out.loc[short_mask, "emocion_score"] = 0.5
            df_out.loc[short_mask, "emocion_raw"]   = "others"
            df_out.loc[short_mask, "emocion_emoji"] = "😕"
            result.warnings.append(
                f"{short_mask.sum():,} comentarios muy cortos (<{self.config.min_text_length} chars) "
                f"clasificados como 'Confusión' directamente."
            )
 
        # Calcular distribución
        result.emotion_distribution = self._compute_distribution(df_out["emocion"])
        result.df = df_out
        result.method_used = method
        result.success = True
 
        logger.info(
            f"Análisis completado con '{method}'. "
            f"Distribución: { {k: v['pct'] for k, v in result.emotion_distribution.items()} }"
        )
        return result
 
    # ── Análisis por cluster ───────────────────────────────────────────────────
    def analyze_by_cluster(self, df: pd.DataFrame) -> Optional[pd.DataFrame]:
        """
        Genera un resumen de emociones agrupado por cluster.
 
        Returns:
            DataFrame con columnas: cluster, cluster_label, emocion, total, pct_en_cluster
 
        Uso desde dashboard.py para la sección de categorización:
            emo_cluster = analyzer.analyze_by_cluster(result.df)
        """
        if "cluster" not in df.columns or "emocion" not in df.columns:
            logger.warning("Se necesitan columnas 'cluster' y 'emocion' para el resumen.")
            return None
 
        group_cols = ["cluster"]
        if "cluster_label" in df.columns:
            group_cols.append("cluster_label")
 
        summary = (
            df.groupby(group_cols + ["emocion"])
            .size()
            .reset_index(name="total")
        )
 
        # Calcular porcentaje dentro de cada cluster
        cluster_totals = df.groupby("cluster").size().reset_index(name="total_cluster")
        summary = summary.merge(cluster_totals, on="cluster")
        summary["pct_en_cluster"] = (
            summary["total"] / summary["total_cluster"] * 100
        ).round(1)
 
        # Agregar emoji
        summary["emoji"] = summary["emocion"].map(EMOTION_EMOJI)
 
        return summary.sort_values(["cluster", "total"], ascending=[True, False])
 
    # ── Modelo NLP ────────────────────────────────────────────────────────────
    def _run_model(
        self, texts: list, result: SentimentResult
    ) -> tuple[list, list, str]:
        """
        Intenta cargar y ejecutar el modelo de HuggingFace.
        Si falla, activa el fallback léxico.
 
        Returns:
            (emotions_raw, scores, method_name)
        """
        model = self._load_model(result)
 
        if model is not None:
            try:
                emotions_raw, scores = self._predict_with_model(model, texts, result)
                return emotions_raw, scores, f"NLP ({self.config.model_name})"
            except Exception as e:
                result.warnings.append(
                    f"Error durante la predicción del modelo: {e}. "
                    "Activando fallback léxico."
                )
                logger.warning(f"Error predicción: {e}. Usando fallback.")
 
        # Fallback léxico
        if self.config.fallback_offline:
            result.warnings.append(
                "Usando analizador léxico (fallback offline). "
                "Para mayor precisión, verifica tu conexión a internet."
            )
            emotions_raw, scores = self._predict_with_lexicon(texts)
            return emotions_raw, scores, "Léxico (fallback offline)"
 
        result.errors.append(
            f"No se pudo cargar el modelo '{self.config.model_name}' "
            "y fallback_offline=False. Activa fallback o verifica internet."
        )
        return ["others"] * len(texts), [0.5] * len(texts), "Sin modelo"
 
    def _load_model(self, result: SentimentResult):
        """Carga el modelo con lazy loading. Solo descarga la primera vez."""
        if self._model_loaded:
            return self._model
 
        try:
            from transformers import pipeline
            import torch
 
            device = 0 if (self.config.use_gpu and torch.cuda.is_available()) else -1
            device_name = "GPU" if device == 0 else "CPU"
 
            logger.info(
                f"Cargando modelo '{self.config.model_name}' en {device_name}... "
                "(primera vez: descarga ~500MB, luego usa caché)"
            )
            self._model = pipeline(
                task="text-classification",
                model=self.config.model_name,
                device=device,
                top_k=1,
            )
            self._model_loaded = True
            logger.info("Modelo de emociones cargado correctamente.")
            return self._model
 
        except ImportError:
            result.warnings.append(
                "transformers no está instalado. "
                "Ejecuta: pip install transformers torch"
            )
        except Exception as e:
            result.warnings.append(
                f"No se pudo cargar el modelo '{self.config.model_name}': {e}. "
                "Verifica tu conexión a internet o instala las dependencias."
            )
 
        self._model_loaded = True
        self._model = None
        return None
 
    def _predict_with_model(
        self, model, texts: list, result: SentimentResult
    ) -> tuple[list, list]:
        """
        Ejecuta el modelo en lotes (batches) para eficiencia de memoria.
        Con 1.122 comentarios en CPU tarda aproximadamente 2-4 minutos.
        """
        emotions_raw = []
        scores       = []
        batch_size   = self.config.batch_size
        n_batches    = (len(texts) + batch_size - 1) // batch_size
 
        logger.info(
            f"Procesando {len(texts):,} comentarios en {n_batches} lotes "
            f"(batch_size={batch_size})..."
        )
 
        for i in range(0, len(texts), batch_size):
            batch = texts[i: i + batch_size]
 
            # Truncar textos muy largos (el modelo tiene límite de tokens)
            batch_truncated = [t[:512] if len(t) > 512 else t for t in batch]
 
            try:
                predictions = model(batch_truncated)
                for pred in predictions:
                    # pipeline retorna lista de listas cuando top_k=1
                    top = pred[0] if isinstance(pred, list) else pred
                    emotions_raw.append(top["label"].lower())
                    scores.append(round(float(top["score"]), 4))
 
            except Exception as e:
                logger.warning(f"Error en lote {i // batch_size + 1}: {e}. Usando 'others'.")
                emotions_raw.extend(["others"] * len(batch))
                scores.extend([0.5] * len(batch))
 
            if (i // batch_size + 1) % 5 == 0:
                logger.info(f"  Progreso: {min(i + batch_size, len(texts)):,}/{len(texts):,}")
 
        return emotions_raw, scores
 
    # ── Fallback léxico ───────────────────────────────────────────────────────
    def _predict_with_lexicon(self, texts: list) -> tuple[list, list]:
        """
        Analizador léxico de respaldo basado en diccionario de palabras clave.
 
        Funciona 100% offline. Menor precisión que el modelo NLP pero
        es suficiente para análisis exploratorios o cuando no hay internet.
 
        Lógica:
            1. Contar coincidencias de palabras clave por categoría
            2. La categoría con más coincidencias gana
            3. Si hay empate o cero coincidencias → Confusión
        """
        emotions_raw = []
        scores       = []
 
        for text in texts:
            text_lower = text.lower()
            text_lower = re.sub(r"[^\w\sáéíóúñü]", " ", text_lower)
 
            # Contar hits por categoría
            hits = {}
            for emotion, keywords in LEXICON.items():
                count = sum(1 for kw in keywords if kw in text_lower)
                if count > 0:
                    hits[emotion] = count
 
            if not hits:
                # Sin coincidencias → Confusión
                emo_mapped = "Confusión"
                score = 0.4
            else:
                # La emoción con más hits gana
                best_emo = max(hits, key=hits.get)
                total_hits = sum(hits.values())
                score = round(min(hits[best_emo] / max(total_hits, 1), 1.0), 3)
 
                # Convertir al formato raw del modelo para consistencia
                raw_map = {
                    "Alegría":     "joy",
                    "Frustración": "anger",
                    "Urgencia":    "fear",
                    "Confusión":   "others",
                }
                emo_raw = raw_map.get(best_emo, "others")
                emotions_raw.append(emo_raw)
                scores.append(score)
                continue
 
            # Caso sin coincidencias
            emotions_raw.append("others")
            scores.append(score)
 
        return emotions_raw, scores
 
    # ── Distribución ──────────────────────────────────────────────────────────
    def _compute_distribution(self, emocion_series: pd.Series) -> dict:
        """Calcula la distribución porcentual de emociones."""
        total = len(emocion_series)
        dist  = {}
        order = ["Alegría", "Frustración", "Urgencia", "Confusión"]
 
        for emo in order:
            count = int((emocion_series == emo).sum())
            dist[emo] = {
                "count":  count,
                "pct":    round(count / total * 100, 1) if total else 0,
                "emoji":  EMOTION_EMOJI.get(emo, ""),
                "color":  EMOTION_COLOR.get(emo, "#999"),
            }
        return dist
 
    # ── Validación ────────────────────────────────────────────────────────────
    def _validate(self, df: pd.DataFrame, result: SentimentResult) -> bool:
        """Valida que el DataFrame tenga los datos necesarios. Retorna True si es válido."""
        if not isinstance(df, pd.DataFrame):
            result.errors.append("El argumento 'df' debe ser un pd.DataFrame.")
            return False
 
        col = self.config.comment_column
        if col not in df.columns:
            result.errors.append(
                f"Columna '{col}' no encontrada. "
                f"Columnas disponibles: {list(df.columns)}"
            )
            return False
 
        valid = df[col].dropna().astype(str).str.strip()
        valid = valid[valid != ""]
        if len(valid) == 0:
            result.errors.append("No hay comentarios válidos para analizar.")
            return False
 
        if len(valid) < len(df):
            result.warnings.append(
                f"{len(df) - len(valid):,} comentarios nulos o vacíos serán ignorados."
            )
 
        return True
 
 
# ─── Función de acceso rápido ─────────────────────────────────────────────────
def analyze_emotions(
    df: pd.DataFrame,
    use_model: bool = True,
    verbose: bool = True,
) -> Optional[pd.DataFrame]:
    """
    Analiza emociones con una sola línea desde dashboard.py o notebooks.
 
    Args:
        df        : DataFrame con columna 'comentario'.
        use_model : Si False, fuerza el fallback léxico (útil sin internet).
        verbose   : Si True, imprime el resumen en consola.
 
    Returns:
        DataFrame enriquecido con columnas de emoción, o None si hubo error.
 
    Ejemplo de uso desde dashboard.py:
        from src.analysis.sentiment import analyze_emotions
 
        df_con_emociones = analyze_emotions(cluster_result.df)
        if df_con_emociones is not None:
            st.session_state["df_sentiment"] = df_con_emociones
 
    Ejemplo forzando fallback offline:
        df_con_emociones = analyze_emotions(df, use_model=False)
    """
    config = SentimentConfig(
        fallback_offline=True,
        use_gpu=False,
    )
    if not use_model:
        # Forzar fallback cargando un modelo inexistente que fallará
        config.model_name = "__offline_mode__"
 
    analyzer = SentimentAnalyzer(config=config)
    result   = analyzer.analyze(df)
 
    if verbose:
        print(result.summary())
 
    return result.df if result.success else None
 
 
# ─── Prueba desde terminal ────────────────────────────────────────────────────
if __name__ == "__main__":
    import sys
    sys.path.append(".")
 
    csv_path = (
        sys.argv[1] if len(sys.argv) > 1
        else "data/raw/Encuestas_Satisfaccion_Abril.csv"
    )
 
    # Datos de ejemplo si no hay CSV
    sample_comments = pd.DataFrame({
        "comentario": [
            "Excelente servicio, todo funcionó perfecto, muy satisfecho",
            "No puedo descargar el certificado, llevo tres días intentando",
            "El sistema falla constantemente, es un desastre total",
            "Necesito retirar mis cesantías urgente, tengo una emergencia",
            "No entiendo cómo funciona el proceso de traslado",
            "Muy fácil de usar, lo recomiendo ampliamente",
            "Me bloquearon la cuenta sin explicación, estoy muy molesto",
            "¿Dónde encuentro la opción para consultar mis aportes?",
            "Debo pagar el arriendo y necesito el dinero ya",
            "Gracias por la atención, resolvieron mi problema rápido",
            "El formulario no guarda los datos correctamente",
            "No sé qué significa el error que me aparece",
        ],
        "cluster": [0, 1, 1, 2, 3, 0, 1, 3, 2, 0, 1, 3],
        "cluster_label": [
            "Satisfacción general", "Problemas técnicos", "Problemas técnicos",
            "Urgencias económicas", "Dudas de proceso", "Satisfacción general",
            "Problemas técnicos", "Dudas de proceso", "Urgencias económicas",
            "Satisfacción general", "Problemas técnicos", "Dudas de proceso",
        ],
        "respuesta_num": [5, 1, 1, 2, 3, 5, 1, 3, 2, 5, 2, 3],
    })
 
    try:
        from src.pipeline import run_pipeline
        from src.analysis.clustering import CommentClusterer
 
        print(f"Cargando datos reales desde {csv_path}...")
        pipe   = run_pipeline(csv_path, method="tfidf_svd", verbose=False)
        cr     = CommentClusterer().fit(pipe.vectors, pipe.df)
        df_test = cr.df.head(50)  # Usar solo 50 para prueba rápida
        print(f"Usando {len(df_test)} comentarios reales.\n")
    except Exception:
        print("Usando comentarios de ejemplo.\n")
        df_test = sample_comments
 
    # Probar con fallback léxico (sin descargar modelo)
    print("=" * 55)
    print("Prueba con analizador LÉXICO (offline, sin modelo NLP)")
    print("=" * 55)
    df_result = analyze_emotions(df_test, use_model=False, verbose=True)
 
    if df_result is not None:
        print("\nMuestra de resultados:")
        cols = ["comentario", "emocion", "emocion_emoji", "emocion_score"]
        available = [c for c in cols if c in df_result.columns]
        print(df_result[available].head(10).to_string(index=False))
 
        # Resumen por cluster si está disponible
        analyzer = SentimentAnalyzer()
        cluster_emo = analyzer.analyze_by_cluster(df_result)
        if cluster_emo is not None:
            print("\nEmociones por cluster:")
            print(cluster_emo.to_string(index=False))