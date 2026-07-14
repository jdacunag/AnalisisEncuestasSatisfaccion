"""
simulation_summary.py
---------------------
Generador de resúmenes para simulaciones de satisfacción.

Funcionalidades:
- Detecta cambios en simulaciones (aumentos/disminuciones)
- Genera texto descriptivo del impacto
- Calcula diferencias y tendencias
- Adapta el mensaje según el tipo de filtro (uno/múltiples)

Autor: Práctica Profesional PROTECCIÓN
"""

from typing import Dict, List, Optional
from dataclasses import dataclass


@dataclass
class SimulationChange:
    """Representa un cambio en la simulación."""
    modulo: str
    satisfaccion_anterior: float
    satisfaccion_nueva: float
    diferencia: float
    
    @property
    def tipo(self) -> str:
        """Retorna el tipo de cambio: 'aumento', 'disminución', 'sin_cambio'."""
        if self.diferencia > 0:
            return "aumento"
        elif self.diferencia < 0:
            return "disminución"
        else:
            return "sin_cambio"


@dataclass
class SimulationSummary:
    """Resumen completo de la simulación."""
    satisfaccion_total_anterior: float
    satisfaccion_total_nueva: float
    diferencia_total: float
    cambios: List[SimulationChange]
    texto_resumen: str


class SimulationSummaryGenerator:
    """
    Genera resúmenes textuales de simulaciones de satisfacción.
    
    Uso:
        generator = SimulationSummaryGenerator()
        summary = generator.generate_summary(
            adjustments={"modulo_Adjuntar Incapacidades": 92.0},
            originals={"modulo_Adjuntar Incapacidades": 89.72},
            satisfaccion_total_anterior=89.29,
            satisfaccion_total_nueva=89.35,
            dimension_label="módulo"
        )
        print(summary.texto_resumen)
    """
    
    def generate_summary(
        self,
        adjustments: Dict[str, float],
        originals: Dict[str, float],
        satisfaccion_total_anterior: float,
        satisfaccion_total_nueva: float,
        dimension_label: str = "módulo"
    ) -> SimulationSummary:
        """
        Genera el resumen de la simulación.
        
        Args:
            adjustments: Diccionario {key: valor_simulado}
            originals: Diccionario {key: valor_original}
            satisfaccion_total_anterior: Satisfacción total antes de la simulación
            satisfaccion_total_nueva: Satisfacción total después de la simulación
            dimension_label: "módulo", "segmento", "canal"
            
        Returns:
            SimulationSummary con el texto generado
        """
        # Calcular cambios individuales
        cambios = self._calculate_changes(adjustments, originals)
        
        # Calcular diferencia total
        diferencia_total = satisfaccion_total_nueva - satisfaccion_total_anterior
        
        # Generar texto según el número de cambios
        if len(cambios) == 0:
            texto = self._generate_no_changes_text()
        elif len(cambios) == 1:
            texto = self._generate_single_change_text(
                cambios[0],
                satisfaccion_total_anterior,
                satisfaccion_total_nueva,
                diferencia_total,
                dimension_label
            )
        else:
            texto = self._generate_multiple_changes_text(
                cambios,
                satisfaccion_total_anterior,
                satisfaccion_total_nueva,
                diferencia_total,
                dimension_label
            )
        
        return SimulationSummary(
            satisfaccion_total_anterior=satisfaccion_total_anterior,
            satisfaccion_total_nueva=satisfaccion_total_nueva,
            diferencia_total=diferencia_total,
            cambios=cambios,
            texto_resumen=texto
        )
    
    
    def _calculate_changes(
        self,
        adjustments: Dict[str, float],
        originals: Dict[str, float]
    ) -> List[SimulationChange]:
        """Calcula los cambios individuales por módulo/segmento/canal."""
        cambios = []
        
        for key, valor_nuevo in adjustments.items():
            valor_anterior = originals.get(key, 0.0)
            
            # ═══════════════════════════════════════════════════════════════════
            # CRÍTICO: Redondear antes de calcular diferencia
            # Solo incluir cambios que sean visibles con 2 decimales
            # ═══════════════════════════════════════════════════════════════════
            valor_anterior_rounded = round(valor_anterior, 2)
            valor_nuevo_rounded = round(valor_nuevo, 2)
            diferencia = valor_nuevo_rounded - valor_anterior_rounded
            
            # Solo incluir si hay cambio real después del redondeo
            if abs(diferencia) >= 0.01:  # Mínimo 0.01% de cambio visible
                # Extraer nombre del módulo/segmento/canal
                # key formato: "modulo_Adjuntar Incapacidades"
                parts = key.split("_", 1)
                nombre = parts[1] if len(parts) > 1 else key
                
                cambios.append(SimulationChange(
                    modulo=nombre,
                    satisfaccion_anterior=valor_anterior_rounded,
                    satisfaccion_nueva=valor_nuevo_rounded,
                    diferencia=diferencia
                ))
        
        # Ordenar por magnitud de cambio (mayor a menor)
        cambios.sort(key=lambda x: abs(x.diferencia), reverse=True)
        
        return cambios
    
    
    def _generate_no_changes_text(self) -> str:
        """Genera texto cuando no hay cambios."""
        return "No se han realizado cambios en la simulación."
    
    
    def _generate_single_change_text(
        self,
        cambio: SimulationChange,
        sat_anterior: float,
        sat_nueva: float,
        diferencia: float,
        dimension_label: str
    ) -> str:
        """Genera texto para un solo cambio."""
        
        # ═══════════════════════════════════════════════════════════════════════
        # CRÍTICO: Redondear valores antes de calcular diferencias
        # Para evitar mostrar cambios que no se ven con 2 decimales
        # ═══════════════════════════════════════════════════════════════════════
        cambio_anterior = round(cambio.satisfaccion_anterior, 2)
        cambio_nueva = round(cambio.satisfaccion_nueva, 2)
        cambio_diferencia = round(cambio_nueva - cambio_anterior, 2)
        
        sat_anterior_rounded = round(sat_anterior, 2)
        sat_nueva_rounded = round(sat_nueva, 2)
        diferencia_rounded = round(sat_nueva_rounded - sat_anterior_rounded, 2)
        
        # Determinar verbo según el tipo de cambio
        if cambio_diferencia > 0:
            verbo = "aumentar"
            preposicion = "de"
        elif cambio_diferencia < 0:
            verbo = "disminuir"
            preposicion = "de"
        else:
            # Si no hay cambio real después del redondeo, indicarlo
            return f"No hay cambios significativos en el {dimension_label} \"{cambio.modulo}\"."
        
        # Determinar impacto en satisfacción total
        if diferencia_rounded > 0:
            impacto_verbo = "aumentará"
        elif diferencia_rounded < 0:
            impacto_verbo = "disminuirá"
        else:
            impacto_verbo = "se mantendrá"
        
        # Construir texto
        texto = f"Al {verbo} {preposicion} {cambio_anterior:.2f}/100 a {cambio_nueva:.2f}/100 "
        texto += f"({cambio_diferencia:+.2f}) en el {dimension_label} \"{cambio.modulo}\", "
        texto += f"la satisfacción total {impacto_verbo} de {sat_anterior_rounded:.2f}/100 a {sat_nueva_rounded:.2f}/100"
        
        if abs(diferencia_rounded) > 0:
            texto += f" ({diferencia_rounded:+.2f})"
        
        texto += "."
        
        return texto
    
    
    def _generate_multiple_changes_text(
        self,
        cambios: List[SimulationChange],
        sat_anterior: float,
        sat_nueva: float,
        diferencia: float,
        dimension_label: str
    ) -> str:
        """Genera texto para múltiples cambios."""
        
        # ═══════════════════════════════════════════════════════════════════════
        # CRÍTICO: Redondear satisfacciones totales antes de calcular diferencia
        # ═══════════════════════════════════════════════════════════════════════
        sat_anterior_rounded = round(sat_anterior, 2)
        sat_nueva_rounded = round(sat_nueva, 2)
        diferencia_rounded = round(sat_nueva_rounded - sat_anterior_rounded, 2)
        
        # Separar aumentos y disminuciones (con valores redondeados)
        aumentos = []
        disminuciones = []
        
        for c in cambios:
            c_anterior = round(c.satisfaccion_anterior, 2)
            c_nueva = round(c.satisfaccion_nueva, 2)
            c_diferencia = round(c_nueva - c_anterior, 2)
            
            # Solo incluir si hay cambio real después del redondeo
            if c_diferencia > 0:
                aumentos.append((c, c_anterior, c_nueva, c_diferencia))
            elif c_diferencia < 0:
                disminuciones.append((c, c_anterior, c_nueva, c_diferencia))
        
        # Si después del redondeo no hay cambios reales, indicarlo
        if not aumentos and not disminuciones:
            return "No hay cambios significativos en la simulación."
        
        # ═══════════════════════════════════════════════════════════════════════
        # Mostrar cambios individuales primero
        # ═══════════════════════════════════════════════════════════════════════
        texto_parts = []
        
        # Mostrar cada aumento individualmente
        for c, c_anterior, c_nueva, c_diferencia in aumentos:
            texto_parts.append(
                f"- Al aumentar de {c_anterior:.2f}/100 a {c_nueva:.2f}/100 "
                f"({c_diferencia:+.2f}) en el {dimension_label} \"{c.modulo}\".\n"
            )
        
        # Mostrar cada disminución individualmente
        for c, c_anterior, c_nueva, c_diferencia in disminuciones:
            texto_parts.append(
                f"- Al disminuir de {c_anterior:.2f}/100 a {c_nueva:.2f}/100 "
                f"({c_diferencia:+.2f}) en el {dimension_label} \"{c.modulo}\".\n"
            )
        
        # Unir los cambios individuales
        texto = "".join(texto_parts)
        
        # Agregar línea en blanco antes del resumen total
        texto += "\n"
        
        # ═══════════════════════════════════════════════════════════════════════
        # Resumen del impacto total
        # ═══════════════════════════════════════════════════════════════════════
        if diferencia_rounded > 0:
            impacto_verbo = "aumentará"
        elif diferencia_rounded < 0:
            impacto_verbo = "disminuirá"
        else:
            impacto_verbo = "se mantendrá"
        
        # Construir resumen total
        texto += f"**La satisfacción total {impacto_verbo} de {sat_anterior_rounded:.2f}/100 a {sat_nueva_rounded:.2f}/100**"
        
        if abs(diferencia_rounded) > 0:
            texto += f" ({diferencia_rounded:+.2f})"
        
        texto += "."
        
        return texto


# ═══════════════════════════════════════════════════════════════════════════════
# FUNCIÓN DE ACCESO RÁPIDO
# ═══════════════════════════════════════════════════════════════════════════════

def generate_simulation_summary(
    adjustments: Dict[str, float],
    originals: Dict[str, float],
    satisfaccion_total_anterior: float,
    satisfaccion_total_nueva: float,
    dimension_label: str = "módulo"
) -> SimulationSummary:
    """
    Función rápida para generar un resumen de simulación.
    
    Args:
        adjustments: Diccionario {key: valor_simulado}
        originals: Diccionario {key: valor_original}
        satisfaccion_total_anterior: Satisfacción total antes
        satisfaccion_total_nueva: Satisfacción total después
        dimension_label: "módulo", "segmento", "canal"
        
    Returns:
        SimulationSummary con el texto generado
    """
    generator = SimulationSummaryGenerator()
    return generator.generate_summary(
        adjustments=adjustments,
        originals=originals,
        satisfaccion_total_anterior=satisfaccion_total_anterior,
        satisfaccion_total_nueva=satisfaccion_total_nueva,
        dimension_label=dimension_label
    )