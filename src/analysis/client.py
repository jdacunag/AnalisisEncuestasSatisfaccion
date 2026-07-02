import os
import logging
import json
from typing import Optional, Dict, Any, List
from dataclasses import dataclass
 
logger = logging.getLogger("claude_client")
 
 
@dataclass
class ClaudeConfig:
    """Configuración del cliente de Claude."""
    api_key: Optional[str] = None
    model: str = "claude-sonnet-4-20250514"
    max_tokens: int = 300
    temperature: float = 0.7
    timeout: int = 30
    max_retries: int = 3
 
 
class ClaudeClient:
    """
    Cliente centralizado para llamadas a la API de Claude.
    
    Maneja:
    - Autenticación
    - Reintentos automáticos
    - Logging
    - Manejo de errores
    
    Uso:
        client = ClaudeClient()
        if client.enabled:
            name = client.generate_cluster_name(ejemplos, "Retiro de Cesantías")
    """
    
    def __init__(self, config: Optional[ClaudeConfig] = None):
        self.config = config or ClaudeConfig()
        
        # Obtener API key de config o variable de entorno
        self.api_key = self.config.api_key or os.getenv("ANTHROPIC_API_KEY")
        
        if not self.api_key:
            logger.warning(
                "⚠️  ANTHROPIC_API_KEY no configurada. "
                "Funciones de Claude deshabilitadas. "
                "Los nombres de clusters usarán keywords automáticas."
            )
            self.enabled = False
            self.client = None
        else:
            try:
                import anthropic
                self.client = anthropic.Anthropic(api_key=self.api_key)
                self.enabled = True
                logger.info("✅ Cliente de Claude inicializado correctamente")
            except ImportError:
                logger.error(
                    "❌ Librería 'anthropic' no instalada. "
                    "Ejecuta: pip install anthropic --break-system-packages"
                )
                self.enabled = False
                self.client = None
            except Exception as e:
                logger.error(f"❌ Error inicializando Claude: {e}")
                self.enabled = False
                self.client = None
    
    
    def _call_api(self, prompt: str, max_tokens: Optional[int] = None) -> str:
        """
        Llamada base a la API de Claude con manejo de errores.
        
        Args:
            prompt: Texto del prompt
            max_tokens: Máximo de tokens (usa config por defecto si None)
            
        Returns:
            str: Respuesta de Claude
            
        Raises:
            Exception: Si la API falla después de reintentos
        """
        if not self.enabled or self.client is None:
            raise ValueError(
                "Claude API no está habilitada. "
                "Configura ANTHROPIC_API_KEY en las variables de entorno."
            )
        
        max_tokens = max_tokens or self.config.max_tokens
        
        try:
            import anthropic
            
            message = self.client.messages.create(
                model=self.config.model,
                max_tokens=max_tokens,
                temperature=self.config.temperature,
                messages=[
                    {"role": "user", "content": prompt}
                ]
            )
            
            response = message.content[0].text
            logger.debug(f"Claude response: {response[:100]}...")
            return response
            
        except Exception as e:
            logger.error(f"❌ Error de API de Claude: {e}")
            raise
    
    
    # ═══════════════════════════════════════════════════════════════════════════
    # FUNCIONES PARA CLUSTERING.PY
    # ═══════════════════════════════════════════════════════════════════════════
    
    def generate_cluster_name(
        self,
        ejemplos: List[str],
        dimension_name: str = "",
        dimension_value: str = ""
    ) -> str:
        """
        Genera un nombre descriptivo para un cluster.
        
        Args:
            ejemplos: Lista de comentarios representativos del cluster (max 10)
            dimension_name: Nombre de la dimensión (ej: "Transacción", "Canal")
            dimension_value: Valor de la dimensión (ej: "Retiro de Cesantías", "APP")
            
        Returns:
            str: Nombre del cluster (ej: "Errores técnicos de carga")
        """
        # Limitar a 10 ejemplos para no saturar el prompt
        ejemplos = ejemplos[:10]
        ejemplos_texto = "\n".join([f"{i+1}. \"{com}\"" for i, com in enumerate(ejemplos)])
        
        contexto = ""
        if dimension_name and dimension_value:
            contexto = f" de {dimension_name}: {dimension_value}"
        
        prompt = f"""Eres un analista de experiencia del cliente de PROTECCIÓN, una AFP en Colombia.
 
Analiza estos comentarios de usuarios{contexto}:
 
{ejemplos_texto}
 
Genera un nombre de categoría que resuma la problemática principal en 3-5 palabras.
 
Ejemplos de buenos nombres:
- "Errores técnicos"
- "Falta de asesoría"
- "Problemas de acceso"
- "Demoras en el proceso"
- "Dificultad para usar transacción"
- "Mala experiencia de servicio"
 
Responde SOLO con el nombre de la categoría, sin comillas, sin explicaciones."""
 
        try:
            response = self._call_api(prompt, max_tokens=50)
            # Limpiar respuesta
            name = response.strip().strip('"').strip("'").strip()
            # Capitalizar primera letra de cada palabra
            name = name.title() if name else "Categoría sin nombre"
            
            logger.info(f"✅ Cluster nombrado: '{name}'")
            return name
            
        except Exception as e:
            logger.error(f"❌ Error generando nombre de cluster: {e}")
            return "Error al generar nombre"
    
    
    def detect_priority(self, comentario: str) -> Dict[str, Any]:
        """
        Detecta la prioridad de un comentario.
        
        Args:
            comentario: Texto del comentario
            
        Returns:
            dict: {
                "prioridad": "CRÍTICO" | "ALTO" | "MEDIO" | "BAJO",
                "razon": "Explicación",
                "urgente": bool
            }
        """
        prompt = f"""Eres un analista de PROTECCIÓN, una AFP en Colombia.
 
Analiza este comentario de usuario:
 
"{comentario}"
 
Clasifica su prioridad según estos criterios:
 
- CRÍTICO: problemas de seguridad, pérdida de dinero, imposibilidad total de operar, datos personales comprometidos
- ALTO: funcionalidad clave no funciona, afecta transacciones importantes (retiros, aportes)
- MEDIO: inconvenientes menores, problemas de UX, demoras tolerables
- BAJO: sugerencias de mejora, comentarios positivos, consultas generales
 
Responde SOLO en formato JSON (sin markdown):
{{"prioridad": "CRÍTICO", "razon": "breve explicación", "urgente": true}}"""
 
        try:
            response = self._call_api(prompt, max_tokens=150)
            
            # Limpiar respuesta (remover markdown si existe)
            response_clean = response.strip()
            if response_clean.startswith("```json"):
                response_clean = response_clean.split("```json")[1].split("```")[0].strip()
            elif response_clean.startswith("```"):
                response_clean = response_clean.split("```")[1].split("```")[0].strip()
            
            result = json.loads(response_clean)
            logger.debug(f"Prioridad detectada: {result['prioridad']}")
            return result
            
        except json.JSONDecodeError as e:
            logger.error(f"❌ Error parseando JSON de prioridad: {e}")
            return {
                "prioridad": "MEDIO",
                "razon": "Error al analizar",
                "urgente": False
            }
        except Exception as e:
            logger.error(f"❌ Error detectando prioridad: {e}")
            return {
                "prioridad": "MEDIO",
                "razon": "Error al analizar",
                "urgente": False
            }
    
    
    def generate_cluster_summary(
        self,
        ejemplos: List[str],
        cluster_name: str,
        total_comments: int
    ) -> str:
        """
        Genera un resumen ejecutivo de un cluster.
        
        Args:
            ejemplos: Lista de comentarios representativos
            cluster_name: Nombre del cluster
            total_comments: Total de comentarios en el cluster
            
        Returns:
            str: Resumen ejecutivo (2-3 oraciones)
        """
        ejemplos_texto = "\n".join([f"- \"{com}\"" for com in ejemplos[:10]])
        
        prompt = f"""Eres un analista de PROTECCIÓN, una AFP en Colombia.
 
Tienes un cluster llamado "{cluster_name}" con {total_comments} comentarios.
 
Ejemplos de comentarios:
{ejemplos_texto}
 
Genera un resumen ejecutivo de máximo 2-3 oraciones que incluya:
1. El problema principal
2. Impacto o frecuencia
3. Recomendación de acción
 
Tono: profesional pero conciso, para gerencia."""
 
        try:
            response = self._call_api(prompt, max_tokens=200)
            return response.strip()
        except Exception as e:
            logger.error(f"❌ Error generando resumen: {e}")
            return f"Cluster con {total_comments} comentarios relacionados con {cluster_name}."
    
    
    # ═══════════════════════════════════════════════════════════════════════════
    # FUNCIONES PARA SENTIMENT.PY
    # ═══════════════════════════════════════════════════════════════════════════
    
    def analyze_sentiment(self, comentario: str) -> Dict[str, Any]:
        """
        Analiza el sentimiento de un comentario.
        
        Args:
            comentario: Texto del comentario
            
        Returns:
            dict: {
                "emocion": "Alegría" | "Frustración" | "Urgencia" | "Confusión",
                "confianza": 0.0-1.0,
                "razon": "Explicación breve"
            }
        """
        prompt = f"""Eres un analista de PROTECCIÓN, una AFP en Colombia.
 
Analiza el sentimiento de este comentario:
 
"{comentario}"
 
Clasifica en UNA emoción específica del dominio financiero:
 
- Alegría: proceso exitoso, buen servicio, satisfacción, experiencia positiva
- Frustración: problemas técnicos, demoras, errores, molestia, mala experiencia
- Urgencia: necesidad inmediata, situación crítica, requiere atención rápida
- Confusión: no entiende proceso, necesita guía, falta claridad
 
Responde SOLO en formato JSON (sin markdown):
{{"emocion": "Frustración", "confianza": 0.85, "razon": "breve explicación"}}"""
 
        try:
            response = self._call_api(prompt, max_tokens=100)
            
            # Limpiar respuesta
            response_clean = response.strip()
            if response_clean.startswith("```json"):
                response_clean = response_clean.split("```json")[1].split("```")[0].strip()
            elif response_clean.startswith("```"):
                response_clean = response_clean.split("```")[1].split("```")[0].strip()
            
            return json.loads(response_clean)
            
        except Exception as e:
            logger.error(f"❌ Error analizando sentimiento: {e}")
            return {
                "emocion": "Confusión",
                "confianza": 0.5,
                "razon": "Error al analizar"
            }
 
 
# ═══════════════════════════════════════════════════════════════════════════════
# SINGLETON - INSTANCIA GLOBAL
# ═══════════════════════════════════════════════════════════════════════════════
 
_global_client: Optional[ClaudeClient] = None
 
def get_claude_client(reset: bool = False) -> ClaudeClient:
    """
    Obtiene una instancia global del cliente de Claude (singleton).
    
    Args:
        reset: Si True, fuerza la creación de una nueva instancia
    
    Uso:
        from src.analysis.claude_client import get_claude_client
        
        client = get_claude_client()
        if client.enabled:
            name = client.generate_cluster_name(ejemplos)
        else:
            # Usar fallback (keywords)
            name = generate_keywords_name(df)
    """
    global _global_client
    
    if _global_client is None or reset:
        _global_client = ClaudeClient()
    
    return _global_client
 
 
# ═══════════════════════════════════════════════════════════════════════════════
# PRUEBA DESDE TERMINAL
# ═══════════════════════════════════════════════════════════════════════════════
 
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    
    print("\n" + "=" * 60)
    print("🤖 PRUEBA DEL CLIENTE DE CLAUDE")
    print("=" * 60 + "\n")
    
    client = get_claude_client()
    
    if not client.enabled:
        print("❌ Claude no está habilitado.")
        print("   Configura ANTHROPIC_API_KEY en las variables de entorno:")
        print("   export ANTHROPIC_API_KEY='tu-api-key'")
        exit(1)
    
    print("✅ Claude habilitado\n")
    
    # Prueba 1: Naming
    print("=" * 60)
    print("PRUEBA 1: Generación de nombre de cluster")
    print("=" * 60)
    
    ejemplos = [
        "No puedo cargar la página de retiro",
        "El sistema falla cuando intento hacer el retiro",
        "Error al cargar, no me deja entrar",
        "La página no carga correctamente",
        "Falla técnica al intentar retirar"
    ]
    
    nombre = client.generate_cluster_name(
        ejemplos=ejemplos,
        dimension_name="Transacción",
        dimension_value="Retiro de Cesantías"
    )
    print(f"\n✅ Nombre generado: '{nombre}'\n")
    
    # Prueba 2: Prioridad
    print("=" * 60)
    print("PRUEBA 2: Detección de prioridad")
    print("=" * 60)
    
    comentario_critico = "Hice un retiro y el dinero no llegó a mi cuenta, ya pasaron 3 días"
    prioridad = client.detect_priority(comentario_critico)
    print(f"\nComentario: \"{comentario_critico}\"")
    print(f"Prioridad: {prioridad['prioridad']}")
    print(f"Razón: {prioridad['razon']}")
    print(f"Urgente: {prioridad['urgente']}\n")
    
    # Prueba 3: Resumen
    print("=" * 60)
    print("PRUEBA 3: Resumen ejecutivo")
    print("=" * 60)
    
    resumen = client.generate_cluster_summary(
        ejemplos=ejemplos,
        cluster_name="Errores Técnicos De Carga",
        total_comments=45
    )
    print(f"\n{resumen}\n")
    
    print("=" * 60)
    print("✅ Todas las pruebas completadas")
    print("=" * 60)