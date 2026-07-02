"""
csv_loader.py
-------------
Módulo de ingesta y validación de archivos CSV de encuestas - PROTECCIÓN
Autor: Práctica Profesional

Estructura del CSV real de encuestas (Abril 2026):
    modulo          : Módulo del portal donde se generó la encuesta
    pregunta        : Pregunta de la encuesta
    respuesta       : Calificación numérica bruta
    tipoidcliente   : Tipo de documento (CC, CE, TI, PT, RCN, PAS)
    numeroidcliente : Número de documento del afiliado
    nombrecliente   : Nombre completo del afiliado
    segmentocliente : Segmento comercial del afiliado
    comentario      : Texto libre del afiliado (columna principal de análisis)
    canal           : Canal de origen (APP / PORTAL)
    fecha           : Fecha y hora de la encuesta
    medio           : (columna vacía en datos actuales)
    certificado     : (columna vacía en datos actuales)
    respuesta_num   : Calificación numérica estandarizada (escala 1-5)
"""

import logging
import chardet
import pandas as pd
from pathlib import Path
from typing import Optional
from dataclasses import dataclass, field

# ─── Logging ──────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("csv_loader")


# ─── Constantes del dominio ───────────────────────────────────────────────────
CANALES_VALIDOS = {"APP", "PORTAL"}

TIPOS_ID_VALIDOS = {"CC", "CE", "TI", "PT", "RCN", "PAS"}

SEGMENTOS_VALIDOS = {
    "RENTAS MASIVAS", "RENTAS MEDIAS", "RENTAS ALTAS",
    "NO SEGMENTADO", "SIN SEGMENTO", "AHORRO Y RETIRO",
    "GRANDES EMPLEADORES", "GESTION PATRIMONIAL",
    "PLATAFORMA DE SERVICIOS",
}

COLUMNAS_ESPERADAS = [
    "modulo", "pregunta", "respuesta", "tipoidcliente",
    "numeroidcliente", "nombrecliente", "segmentocliente",
    "comentario", "canal", "fecha", "respuesta_num",
]

COLUMNAS_REQUERIDAS = ["comentario", "canal", "fecha", "modulo", "respuesta_num"]


# ─── Configuración ────────────────────────────────────────────────────────────
@dataclass
class LoaderConfig:
    """Parámetros de configuración del CSV loader de PROTECCIÓN."""

    comment_column: str = "comentario"
    expected_columns: list = field(default_factory=lambda: COLUMNAS_ESPERADAS)
    required_columns: list = field(default_factory=lambda: COLUMNAS_REQUERIDAS)
    max_file_size_mb: float = 100.0
    min_score: int = 1
    max_score: int = 5

    # Si True, el DataFrame final solo incluye filas con comentario no vacío
    only_with_comments: bool = True

    # Si True, agrega columna 'satisfaccion' con etiqueta textual (1-5)
    add_satisfaction_label: bool = True


# ─── Resultado ────────────────────────────────────────────────────────────────
@dataclass
class LoadResult:
    """Resultado devuelto por el loader con el DataFrame y métricas."""

    success: bool
    df: Optional[pd.DataFrame] = None
    total_rows: int = 0
    rows_with_comment: int = 0
    rows_without_comment: int = 0
    duplicate_rows: int = 0
    invalid_score_rows: int = 0
    detected_encoding: str = ""
    warnings: list = field(default_factory=list)
    errors: list = field(default_factory=list)

    def summary(self) -> str:
        pct = (
            f"{self.rows_with_comment / self.total_rows:.1%}"
            if self.total_rows else "0%"
        )
        lines = [
            "─" * 55,
            "RESUMEN DE CARGA — Encuestas PROTECCIÓN",
            "─" * 55,
            f"  Estado                  : {'Exitoso' if self.success else 'Fallido'}",
            f"  Filas totales           : {self.total_rows:,}",
            f"  Con comentario          : {self.rows_with_comment:,}  ({pct})",
            f"  Sin comentario          : {self.rows_without_comment:,}",
            f"  Duplicados eliminados   : {self.duplicate_rows:,}",
            f"  Calificaciones inválidas: {self.invalid_score_rows:,}",
            f"  Encoding detectado      : {self.detected_encoding}",
        ]
        if self.warnings:
            lines.append("\n  Advertencias:")
            for w in self.warnings:
                lines.append(f"     · {w}")
        if self.errors:
            lines.append("\n  Errores:")
            for e in self.errors:
                lines.append(f"     · {e}")
        lines.append("─" * 55)
        return "\n".join(lines)


# ─── Loader principal ─────────────────────────────────────────────────────────
class SurveyCSVLoader:
    """
    Carga y valida archivos CSV de encuestas del portal de PROTECCIÓN.

    Flujo interno:
        1. Validación del archivo (existencia, tamaño, extensión)
        2. Detección automática de encoding con chardet
        3. Carga probando distintos separadores (, ; | tab)
        4. Validación de columnas requeridas
        5. Estandarización de nombres y limpieza de texto
        6. Eliminación de duplicados y calificaciones inválidas
        7. Parseo de fechas y extracción de componentes temporales
        8. Etiqueta de satisfacción (Muy insatisfecho → Muy satisfecho)

    Uso básico (ruta en disco):
        loader = SurveyCSVLoader()
        result = loader.load("data/raw/Encuestas_Satisfaccion_Abril.csv")
        if result.success:
            df = result.df
        print(result.summary())

    Uso desde Streamlit:
        uploaded = st.file_uploader("Sube el CSV", type="csv")
        if uploaded:
            result = loader.load_from_streamlit(uploaded)
    """

    def __init__(self, config: Optional[LoaderConfig] = None):
        self.config = config or LoaderConfig()

    # ── Carga desde ruta en disco ─────────────────────────────────────────────
    def load(self, file_path: str) -> LoadResult:
        result = LoadResult(success=False)
        path = Path(file_path)
        logger.info(f"Iniciando carga: {path.name}")

        for validator in [self._validate_exists, self._validate_extension, self._validate_size]:
            error = validator(path)
            if error:
                result.errors.append(error)
                logger.error(error)
                return result

        result.detected_encoding = self._detect_encoding(path)
        logger.info(f"Encoding detectado: {result.detected_encoding}")

        df, load_error = self._load_csv(path, result.detected_encoding)
        if load_error:
            result.errors.append(load_error)
            return result

        return self._process(df, result)

    # ── Carga desde Streamlit UploadedFile ────────────────────────────────────
    def load_from_streamlit(self, uploaded_file) -> LoadResult:
        """
        Carga el CSV desde un objeto st.file_uploader de Streamlit.

        Ejemplo:
            uploaded = st.file_uploader("Sube el CSV de encuestas", type="csv")
            if uploaded:
                loader = SurveyCSVLoader()
                result = loader.load_from_streamlit(uploaded)
                if result.success:
                    st.dataframe(result.df)
                    st.text(result.summary())
        """
        result = LoadResult(success=False)

        if uploaded_file is None:
            result.errors.append("No se recibió ningún archivo.")
            return result

        if not uploaded_file.name.lower().endswith(".csv"):
            result.errors.append(
                f"El archivo debe ser .csv, se recibió: '{uploaded_file.name}'"
            )
            return result

        # Detectar encoding desde los bytes del buffer
        raw_bytes = uploaded_file.read()
        detected = chardet.detect(raw_bytes[:100_000])
        encoding = detected.get("encoding") or "utf-8"
        result.detected_encoding = encoding

        # Intentar cargar con distintas combinaciones
        separators = [",", ";", "|", "\t"]
        encodings = [encoding] + [
            e for e in ["utf-8", "latin-1", "cp1252", "utf-8-sig"] if e != encoding
        ]
        df = None
        for enc in encodings:
            for sep in separators:
                try:
                    import io
                    uploaded_file.seek(0)
                    df = pd.read_csv(
                        io.BytesIO(raw_bytes),
                        sep=sep,
                        encoding=enc,
                        low_memory=False,
                        on_bad_lines="warn",
                    )
                    if df.shape[1] >= 3:
                        logger.info(f"Streamlit: cargado con enc='{enc}', sep='{sep}'")
                        break
                except Exception:
                    df = None
            if df is not None:
                break

        if df is None:
            result.errors.append(
                "No se pudo leer el archivo. Verifica que no esté corrupto."
            )
            return result

        return self._process(df, result)

    # ── Pipeline de transformaciones ──────────────────────────────────────────
    def _process(self, df: pd.DataFrame, result: LoadResult) -> LoadResult:
        result.total_rows = len(df)

        col_errors = self._validate_columns(df)
        if col_errors:
            result.errors.extend(col_errors)
            return result

        result.warnings.extend(self._warn_missing_columns(df))

        df = self._standardize_column_names(df)
        df = self._clean_text_columns(df)
        df, dup_count = self._remove_duplicates(df)
        result.duplicate_rows = dup_count

        df, invalid_count = self._validate_scores(df)
        result.invalid_score_rows = invalid_count

        df = self._parse_dates(df, result)

        if self.config.add_satisfaction_label:
            df = self._add_satisfaction_label(df)

        # Métricas de comentarios
        has_comment = (
            df[self.config.comment_column].notna()
            & (df[self.config.comment_column].str.strip() != "")
        )
        result.rows_with_comment = int(has_comment.sum())
        result.rows_without_comment = int((~has_comment).sum())

        if self.config.only_with_comments:
            df = df[has_comment].reset_index(drop=True)
            if result.rows_without_comment > 0:
                result.warnings.append(
                    f"Se excluyeron {result.rows_without_comment:,} registros "
                    "sin comentario (only_with_comments=True)."
                )

        if len(df) == 0:
            result.errors.append(
                "No quedan registros con comentario después de la limpieza. "
                "Verifica que la columna 'comentario' tenga datos."
            )
            return result

        result.df = df
        result.success = True
        logger.info(f"Carga exitosa. {result.rows_with_comment:,} comentarios listos.")
        return result

    # ── Validaciones de archivo ───────────────────────────────────────────────
    def _validate_exists(self, path: Path) -> Optional[str]:
        return None if path.exists() else f"Archivo no encontrado: {path}"

    def _validate_extension(self, path: Path) -> Optional[str]:
        return (
            None if path.suffix.lower() == ".csv"
            else f"Se esperaba .csv, se recibió '{path.suffix}'"
        )

    def _validate_size(self, path: Path) -> Optional[str]:
        size_mb = path.stat().st_size / (1024 * 1024)
        return (
            f"El archivo pesa {size_mb:.1f} MB, supera el límite de "
            f"{self.config.max_file_size_mb} MB."
            if size_mb > self.config.max_file_size_mb
            else None
        )

    # ── Encoding ──────────────────────────────────────────────────────────────
    def _detect_encoding(self, path: Path) -> str:
        try:
            with open(path, "rb") as f:
                raw = f.read(min(100_000, path.stat().st_size))
            return chardet.detect(raw).get("encoding") or "utf-8"
        except Exception:
            return "utf-8"

    # ── Carga CSV ─────────────────────────────────────────────────────────────
    def _load_csv(self, path: Path, encoding: str) -> tuple:
        separators = [",", ";", "|", "\t"]
        encodings = [encoding] + [
            e for e in ["utf-8", "latin-1", "cp1252", "utf-8-sig"] if e != encoding
        ]
        for enc in encodings:
            for sep in separators:
                try:
                    df = pd.read_csv(
                        path, sep=sep, encoding=enc,
                        low_memory=False, on_bad_lines="warn",
                    )
                    if df.shape[1] >= 3:
                        return df, None
                except Exception:
                    continue
        return None, "No se pudo cargar el CSV con ningún encoding/separador conocido."

    # ── Validación de columnas ────────────────────────────────────────────────
    def _validate_columns(self, df: pd.DataFrame) -> list:
        lower_cols = {c.lower().strip() for c in df.columns}
        return [
            f"Columna requerida '{col}' no encontrada. Columnas disponibles: {list(df.columns)}"
            for col in self.config.required_columns
            if col.lower() not in lower_cols
        ]

    def _warn_missing_columns(self, df: pd.DataFrame) -> list:
        lower_cols = {c.lower().strip() for c in df.columns}
        return [
            f"Columna esperada '{col}' no encontrada."
            for col in self.config.expected_columns
            if col.lower() not in lower_cols
        ]

    # ── Limpieza ──────────────────────────────────────────────────────────────
    def _standardize_column_names(self, df: pd.DataFrame) -> pd.DataFrame:
        df.columns = [c.strip().lower() for c in df.columns]
        return df

    def _clean_text_columns(self, df: pd.DataFrame) -> pd.DataFrame:
        text_cols = ["comentario", "modulo", "pregunta", "canal",
                     "segmentocliente", "nombrecliente"]
        for col in text_cols:
            if col in df.columns:
                df[col] = (
                    df[col].astype(str).str.strip()
                    .str.replace(r"\s+", " ", regex=True)
                    .replace({"nan": None, "": None})
                )
        if "canal" in df.columns:
            df["canal"] = df["canal"].str.upper()
        if "segmentocliente" in df.columns:
            df["segmentocliente"] = df["segmentocliente"].str.strip()
        return df

    def _remove_duplicates(self, df: pd.DataFrame) -> tuple:
        before = len(df)
        df = df.drop_duplicates().reset_index(drop=True)
        return df, before - len(df)

    def _validate_scores(self, df: pd.DataFrame) -> tuple:
        if "respuesta_num" not in df.columns:
            return df, 0
        before = len(df)
        df["respuesta_num"] = pd.to_numeric(df["respuesta_num"], errors="coerce")
        df = df[
            df["respuesta_num"].between(self.config.min_score, self.config.max_score)
        ].reset_index(drop=True)
        return df, before - len(df)

    def _parse_dates(self, df: pd.DataFrame, result: LoadResult) -> pd.DataFrame:
        """Convierte 'fecha' a datetime y extrae columnas auxiliares de tiempo."""
        if "fecha" not in df.columns:
            return df
        try:
            df["fecha"] = pd.to_datetime(df["fecha"], errors="coerce")
            null_dates = int(df["fecha"].isna().sum())
            if null_dates > 0:
                result.warnings.append(
                    f"{null_dates:,} registros con fecha inválida o nula."
                )
            # Columnas derivadas útiles para filtros en Streamlit
            df["fecha_date"] = df["fecha"].dt.date
            df["fecha_hora"] = df["fecha"].dt.hour
            df["fecha_semana"] = df["fecha"].dt.isocalendar().week.astype("Int64")
            df["fecha_mes"] = df["fecha"].dt.month
        except Exception as e:
            result.warnings.append(f"No se pudo parsear la columna 'fecha': {e}")
        return df

    def _add_satisfaction_label(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Agrega columna 'satisfaccion' basada en respuesta_num (escala 1-5):
            1 → Muy insatisfecho
            2 → Insatisfecho
            3 → Neutro
            4 → Satisfecho
            5 → Muy satisfecho
        """
        if "respuesta_num" not in df.columns:
            return df
        mapping = {
            1: "Muy insatisfecho",
            2: "Insatisfecho",
            3: "Neutro",
            4: "Satisfecho",
            5: "Muy satisfecho",
        }
        df["satisfaccion"] = df["respuesta_num"].map(mapping)
        return df


# ─── Función de acceso rápido ─────────────────────────────────────────────────
def load_survey_csv(
    file_path: str,
    only_with_comments: bool = True,
    verbose: bool = True,
) -> Optional[pd.DataFrame]:
    """
    Carga rápida de un CSV de encuestas PROTECCIÓN desde ruta en disco.

    Args:
        file_path:           Ruta al archivo CSV.
        only_with_comments:  Si True, retorna solo filas con comentario real.
        verbose:             Si True, imprime el resumen en consola.

    Returns:
        DataFrame listo para análisis, o None si hubo error.

    Ejemplo:
        df = load_survey_csv("data/raw/Encuestas_Satisfaccion_Abril.csv")
        print(df[["canal", "modulo", "satisfaccion", "comentario"]].head())
    """
    config = LoaderConfig(only_with_comments=only_with_comments)
    loader = SurveyCSVLoader(config=config)
    result = loader.load(file_path)
    if verbose:
        print(result.summary())
    return result.df if result.success else None


# ─── Prueba desde terminal ────────────────────────────────────────────────────
if __name__ == "__main__":
    import sys

    path = (
        sys.argv[1]
        if len(sys.argv) > 1
        else "data/raw/Encuestas_Satisfaccion_Abril.csv"
    )

    df = load_survey_csv(path, verbose=True)

    if df is not None:
        print("\nColumnas del DataFrame final:")
        print(list(df.columns))
        print("\nMuestra (canal | módulo | satisfacción | comentario):")
        print(
            df[["canal", "modulo", "satisfaccion", "comentario"]]
            .head(10)
            .to_string(index=False)
        )