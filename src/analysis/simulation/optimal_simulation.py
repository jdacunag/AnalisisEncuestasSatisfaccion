"""
optimal_simulation.py
----------------------
Cálculo de la "Posible Simulación Óptima": dado un conjunto de módulos
(o segmentos, o canales) con su satisfacción actual y número de encuestas,
sugiere un valor de satisfacción objetivo por módulo que, ponderado por
volumen, alcance la meta de satisfacción total del equipo.

Separado de simulation.py (UI) para que la lógica de cálculo sea
testeable de forma independiente y reutilizable desde otras páginas
si hace falta.

Algoritmo — combinación peso × margen, con 3 reglas adicionales:

    REGLA BASE — peso × margen:
        1. margen_i = max(0, meta_efectiva_i - actual_i)
           Cuánto le falta a CADA módulo para llegar a SU meta efectiva
           (ver Regla A para cuándo la meta efectiva no es la general).

        2. peso_prioridad_i = n_encuestas_i * margen_i
           Los módulos grandes (muchas encuestas) Y con más margen de
           mejora reciben más "responsabilidad" de cerrar la brecha total.
           Esto ya prioriza naturalmente los módulos con más encuestas
           (a igual margen, el de mayor n pesa más en el reparto).

        3. El déficit total agregado se reparte proporcionalmente al
           peso_prioridad entre los módulos con margen > 0.

    REGLA A — meta efectiva para módulos pequeños con satisfacción muy baja:
        Si n_encuestas < 20 Y satisfaccion_actual < 80%:
            meta_efectiva = 80%  (objetivo realista, no el 91% general)
        En cualquier otro caso:
            meta_efectiva = meta general (91%)
        Esta meta efectiva se usa como base del margen en la Regla base,
        por lo que participa en el MISMO reparto proporcional que el
        resto de los módulos (no es un cálculo aparte).

    REGLA B — tope de +1.5% para módulos que ya superaron la meta general:
        Si satisfaccion_actual >= meta general (91%):
            el incremento sugerido se capa en +1.5%, sin importar lo que
            indique el reparto proporcional.
        Si está por debajo de la meta general (incluso si está en 90-91%),
        sigue el cálculo normal sin este tope.
        EXCEPCIÓN: no aplica a los módulos que califican para la Regla C
        (ver abajo), ya que para esos el objetivo deliberado es superar
        el +1.5% hacia su meta elevada de 92%.

    REGLA C — meta elevada (92%) para los módulos top por volumen:
        Se identifican los TOP_N_MODULOS_GRANDES (por defecto 3) módulos
        con MAYOR n_encuestas (ranking, no umbral fijo).
        De esos, solo reciben meta_efectiva = 92% los que YA estén cerca
        de la meta general (dentro de RANGO_CERCANIA_META_C puntos por
        debajo de 91%, o ya por encima de 91%) — es decir, un esfuerzo
        pequeño y realista. Si un módulo top-N está lejos de 91%, se le
        deja con la meta general normal (91%), igual que el resto.
        Esta meta efectiva de 92% participa en el MISMO reparto
        proporcional que los demás módulos (no es un cálculo aparte).

    Los módulos que ya están en o por encima de su meta efectiva (y no
    aplica la Regla B) quedan con sugerido = actual.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional


# ── Parámetros de las reglas adicionales (Reglas A, B y C) ──────────────────
UMBRAL_POCAS_ENCUESTAS = 20      # Regla A: n_encuestas por debajo de este valor
UMBRAL_SATISFACCION_BAJA = 80.0  # Regla A: satisfaccion_actual por debajo de este valor
META_EFECTIVA_MODULOS_PEQUENOS = 80.0  # Regla A: meta realista para esos módulos
TOPE_INCREMENTO_YA_EN_META = 1.5  # Regla B: incremento máximo si ya superó la meta general

TOP_N_MODULOS_GRANDES = 3        # Regla C: cuántos módulos top por volumen se consideran
RANGO_CERCANIA_META_C = 3.0      # Regla C: "cerca de la meta" = dentro de estos puntos por debajo
META_EFECTIVA_MODULOS_GRANDES = 92.0  # Regla C: meta elevada para esos módulos


@dataclass
class ModuleSuggestion:
    """Sugerencia de satisfacción óptima para un módulo individual."""
    grupo: str
    n_encuestas: int
    satisfaccion_actual: float
    satisfaccion_sugerida: float

    @property
    def cambio(self) -> float:
        return self.satisfaccion_sugerida - self.satisfaccion_actual

    @property
    def tiene_cambio(self) -> bool:
        # Tolerancia pequeña para evitar mostrar "+0.00%" por error de redondeo
        return abs(self.cambio) >= 0.01


@dataclass
class OptimalSimulationResult:
    """Resultado completo del cálculo de simulación óptima para una dimensión."""
    dimension_column: str                  # 'modulo', 'segmentocliente', 'canal'
    meta: float
    satisfaccion_actual_total: float
    satisfaccion_sugerida_total: float
    sugerencias: List[ModuleSuggestion] = field(default_factory=list)

    @property
    def meta_alcanzada(self) -> bool:
        return self.satisfaccion_sugerida_total >= self.meta - 0.01

    @property
    def cambio_total(self) -> float:
        return self.satisfaccion_sugerida_total - self.satisfaccion_actual_total

    @property
    def n_modulos_a_ajustar(self) -> int:
        return sum(1 for s in self.sugerencias if s.tiene_cambio)

    def to_adjustments_dict(self) -> Dict[str, float]:
        """
        Convierte las sugerencias al formato que espera
        st.session_state.simulation_adjustments: {"columna_grupo": valor}
        Permite que el botón "Aplicar esta simulación" llene la tabla
        manual de arriba con un solo clic.
        """
        return {
            f"{self.dimension_column}_{s.grupo}": round(s.satisfaccion_sugerida, 2)
            for s in self.sugerencias
        }


def calculate_optimal_simulation(
    df,
    dimension_column: str,
    meta: float = 91.0,
    rating_column: str = "respuesta_num",
) -> OptimalSimulationResult:
    """
    Calcula la simulación óptima para una dimensión (modulo / segmentocliente / canal).

    Args:
        df: DataFrame completo (con y sin comentarios, igual que en simulation.py)
        dimension_column: columna a agrupar ('modulo', 'segmentocliente', 'canal')
        meta: satisfacción objetivo (default 91.0)
        rating_column: columna con el rating 1-5 (default 'respuesta_num')

    Returns:
        OptimalSimulationResult con la sugerencia por grupo y el total agregado.

    Ejemplo:
        result = calculate_optimal_simulation(df, "modulo", meta=91.0)
        for s in result.sugerencias:
            print(s.grupo, s.satisfaccion_actual, "->", s.satisfaccion_sugerida)
    """
    if dimension_column not in df.columns or rating_column not in df.columns:
        return OptimalSimulationResult(
            dimension_column=dimension_column,
            meta=meta,
            satisfaccion_actual_total=0.0,
            satisfaccion_sugerida_total=0.0,
            sugerencias=[],
        )

    grupos = sorted(df[dimension_column].dropna().unique())

    # ── Paso 1: recolectar actual y n_encuestas por grupo ──────────────────
    datos_grupo = []
    total_encuestas = 0
    suma_satisfaccion_actual = 0.0

    for grupo in grupos:
        df_grupo = df[df[dimension_column] == grupo]
        n = len(df_grupo)
        if n == 0:
            continue

        valores = df_grupo[rating_column].dropna()
        if len(valores) == 0:
            actual = 0.0
        else:
            actual = ((valores - 1) * 25).mean()

        datos_grupo.append({"grupo": grupo, "n": n, "actual": actual})
        total_encuestas += n
        suma_satisfaccion_actual += actual * n

    if total_encuestas == 0:
        return OptimalSimulationResult(
            dimension_column=dimension_column,
            meta=meta,
            satisfaccion_actual_total=0.0,
            satisfaccion_sugerida_total=0.0,
            sugerencias=[],
        )

    satisfaccion_actual_total = suma_satisfaccion_actual / total_encuestas

    # ── Regla A: meta efectiva para módulos pequeños ────────────────────────
    # Módulos pequeños (pocas encuestas) con satisfacción muy baja reciben
    # un objetivo más realista (80%) en lugar de la meta general (91%).
    for d in datos_grupo:
        if d["n"] < UMBRAL_POCAS_ENCUESTAS and d["actual"] < UMBRAL_SATISFACCION_BAJA:
            d["meta_efectiva"] = META_EFECTIVA_MODULOS_PEQUENOS
        else:
            d["meta_efectiva"] = meta
        d["exento_tope_b"] = False  # Regla B aplica por defecto

    # ── Regla C: meta elevada (92%) para los módulos top por volumen ───────
    # Top-N módulos por n_encuestas que YA estén cerca de la meta general
    # (dentro de RANGO_CERCANIA_META_C puntos por debajo, o ya sobre 91%)
    # reciben meta_efectiva más alta (92%), ya que el esfuerzo es pequeño
    # y el impacto en el promedio total es grande por su volumen.
    top_grandes = sorted(datos_grupo, key=lambda d: -d["n"])[:TOP_N_MODULOS_GRANDES]
    for d in top_grandes:
        cerca_de_meta = d["actual"] >= (meta - RANGO_CERCANIA_META_C)
        if cerca_de_meta:
            d["meta_efectiva"] = META_EFECTIVA_MODULOS_GRANDES
            d["exento_tope_b"] = True  # Puede superar el tope de +1.5% de la Regla B
        # Si está lejos de la meta, se queda con meta_efectiva = meta (ya asignada
        # en la Regla A arriba) y sigue sujeto al tope B normalmente.

    # ── Paso 2: si el total ya cumple la meta general Y ningún módulo tiene
    #    margen bajo su meta efectiva, no hay nada que ajustar ──────────────
    hay_margen = any(
        max(0.0, d["meta_efectiva"] - d["actual"]) > 0 for d in datos_grupo
    )

    if satisfaccion_actual_total >= meta and not hay_margen:
        sugerencias = [
            ModuleSuggestion(
                grupo=d["grupo"],
                n_encuestas=d["n"],
                satisfaccion_actual=d["actual"],
                satisfaccion_sugerida=d["actual"],
            )
            for d in datos_grupo
        ]
        return OptimalSimulationResult(
            dimension_column=dimension_column,
            meta=meta,
            satisfaccion_actual_total=satisfaccion_actual_total,
            satisfaccion_sugerida_total=satisfaccion_actual_total,
            sugerencias=sugerencias,
        )

    # ── Paso 3: calcular margen y peso de prioridad usando meta efectiva ───
    for d in datos_grupo:
        margen = max(0.0, d["meta_efectiva"] - d["actual"])
        d["margen"] = margen
        d["peso_prioridad"] = d["n"] * margen

    suma_pesos = sum(d["peso_prioridad"] for d in datos_grupo)

    # El déficit total sigue calculándose contra la meta GENERAL (91%),
    # ya que es lo que determina cuánto hay que repartir en total.
    deficit_total = max(0.0, (meta - satisfaccion_actual_total) * total_encuestas)

    sugerencias = []
    suma_satisfaccion_sugerida = 0.0

    if suma_pesos <= 0:
        # No hay margen en ningún grupo bajo su meta efectiva:
        for d in datos_grupo:
            sugerencias.append(ModuleSuggestion(
                grupo=d["grupo"], n_encuestas=d["n"],
                satisfaccion_actual=d["actual"], satisfaccion_sugerida=d["actual"],
            ))
            suma_satisfaccion_sugerida += d["actual"] * d["n"]
    else:
        for d in datos_grupo:
            if d["margen"] <= 0:
                # Ya está en o sobre su meta efectiva: no se toca por defecto
                sugerido = d["actual"]
            else:
                proporcion = d["peso_prioridad"] / suma_pesos
                incremento_ponderado = deficit_total * proporcion
                # Convertir el incremento ponderado (en "puntos x encuesta")
                # a incremento real de porcentaje para ESTE módulo
                incremento_pct = incremento_ponderado / d["n"]
                sugerido = min(100.0, d["actual"] + incremento_pct)

            # ── Regla B: tope de +1.5% si el módulo ya superó la meta GENERAL
            # (exceptuando los módulos que califican para Regla C, cuyo
            # objetivo deliberado es ir más allá hacia su meta elevada)
            if d["actual"] >= meta and not d["exento_tope_b"]:
                tope = d["actual"] + TOPE_INCREMENTO_YA_EN_META
                sugerido = min(sugerido, tope) if sugerido > d["actual"] else d["actual"]
                sugerido = min(sugerido, 100.0)

            sugerencias.append(ModuleSuggestion(
                grupo=d["grupo"], n_encuestas=d["n"],
                satisfaccion_actual=d["actual"], satisfaccion_sugerida=sugerido,
            ))
            suma_satisfaccion_sugerida += sugerido * d["n"]

    satisfaccion_sugerida_total = suma_satisfaccion_sugerida / total_encuestas

    return OptimalSimulationResult(
        dimension_column=dimension_column,
        meta=meta,
        satisfaccion_actual_total=satisfaccion_actual_total,
        satisfaccion_sugerida_total=satisfaccion_sugerida_total,
        sugerencias=sugerencias,
    )