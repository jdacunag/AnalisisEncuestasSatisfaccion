"""
knowledge_base.py - VERSIÓN 3.0 — BASADA EN DATOS REALES
------------------------------------------------------------
Base de conocimiento reconstruida desde análisis de 1.483 comentarios
reales de encuestas PROTECCIÓN AFP (Mayo-Junio 2026).

Cambios v3.0 vs v2.0:
  - Jerarquía padre-hijo (clusters y subcategorías)
  - Redundancias eliminadas y fusionadas
  - Patrones extraídos de lenguaje real de usuarios colombianos
  - Nuevas categorías detectadas en datos (biometría, retenciones, PSE,
    incapacidades, bancos no soportados, encuesta intrusiva)
  - Soporte multi-etiqueta por comentario (match_all_categories)
  - Scoring mejorado con penalización proporcional a especificidad
  - Umbral dinámico por categoría

Autor: Práctica Profesional PROTECCIÓN
Fecha: Junio 2026
"""

import re
import logging
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass, field

logger = logging.getLogger("knowledge_base")


# ═══════════════════════════════════════════════════════════════════════════════
# ESTRUCTURAS DE DATOS
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class CategoryPattern:
    """
    Define una categoría con sus patrones de matching.

    Campos nuevos en v3.0:
      - cluster: nombre del cluster padre al que pertenece
      - min_score: umbral mínimo para activar esta categoría (default 3)
      - priority: orden de preferencia cuando dos categorías empatan (mayor = más prioritario)
    """
    name: str
    cluster: str                          # Cluster padre
    keywords: List[str] = field(default_factory=list)
    phrases: List[str] = field(default_factory=list)
    context_words: List[str] = field(default_factory=list)
    negative_keywords: List[str] = field(default_factory=list)
    min_score: float = 3.0
    priority: int = 1

    def __post_init__(self):
        # Normalizar a minúsculas para acelerar comparaciones
        self.keywords = [k.lower() for k in self.keywords]
        self.phrases = [p.lower() for p in self.phrases]
        self.context_words = [c.lower() for c in self.context_words]
        self.negative_keywords = [n.lower() for n in self.negative_keywords]


# ═══════════════════════════════════════════════════════════════════════════════
# CLUSTERS PADRE  (jerarquía nivel 1)
# ═══════════════════════════════════════════════════════════════════════════════

CLUSTERS = {
    "PROBLEMAS_TECNICOS":       "🔧 Problemas Técnicos",
    "AUTENTICACION":            "🔐 Autenticación e Identidad",
    "PROCESO_TRAMITE":          "📋 Proceso y Trámite",
    "CUENTA_BANCARIA":          "🏦 Cuenta Bancaria",
    "ATENCION_SERVICIO":        "🎧 Atención y Servicio",
    "INFORMACION_CLARIDAD":     "ℹ️ Información y Claridad",
    "FINANCIERO_RENDIMIENTOS":  "📈 Financiero y Rendimientos",
    "RETENCIONES_COBROS":       "💸 Retenciones y Cobros",
    "EXPERIENCIA_POSITIVA":     "✅ Experiencia Positiva",
    "OTROS":                    "❓ Otros",
}


# ═══════════════════════════════════════════════════════════════════════════════
# BASE DE CONOCIMIENTO — CATEGORÍAS
# ═══════════════════════════════════════════════════════════════════════════════

KNOWLEDGE_BASE: List[CategoryPattern] = [

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # CLUSTER: PROBLEMAS TÉCNICOS
    # (fusión de: "Lentitud en carga", "Página no carga", "Errores técnicos")
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    CategoryPattern(
        name="Plataforma lenta o con intermitencia",
        cluster="PROBLEMAS_TECNICOS",
        keywords=[
            "lento", "lenta", "lentitud", "demora", "tarda", "pesada", "pesado",
            "cargando", "intermitencia", "intermitente", "bloquea", "bloqueado",
            "congestionado", "tarda", "cuelga", "se cuelga"
        ],
        phrases=[
            "muy lento", "demasiado lento", "muy lenta", "tarda mucho",
            "demora mucho", "carga lento", "no carga", "nunca carga",
            "página lenta", "se queda cargando", "se bloquea", "se congela",
            "página no carga", "información no carga", "la plataforma se tardó",
            "muy pesima la experiencia en linea", "constantemente no funciona",
            "se bloquea constantemente", "no carga la información",
            "no cargo la información", "mucha demora en cargar",
            "mas agilidad en la pagina"
        ],
        context_words=[
            "página", "pagina", "portal", "app", "aplicación", "sistema",
            "sitio", "web", "plataforma"
        ],
        negative_keywords=["rápido", "rapido", "ágil", "agil", "bien", "instantáneo"],
        min_score=4.0,
        priority=3
    ),

    CategoryPattern(
        name="Error técnico o falla del sistema",
        cluster="PROBLEMAS_TECNICOS",
        keywords=[
            "error", "falla", "fallo", "falló", "falla", "bug", "caído",
            "no funciona", "no sirve", "no responde", "problema técnico",
            "código de error", "p9099", "rv1008", "error al"
        ],
        phrases=[
            "sale error", "aparece error", "sale un error", "lanza errores",
            "me lanzó varios errores", "error en el sistema", "falla el sistema",
            "sale errores", "sistema no funciona", "siempre falla",
            "página no funciona", "solo errores", "esta página no funciona",
            "sale error al escoger", "error al calcular", "errores de visualización",
            "no funciona el simulador", "no funciona el chat",
            "mucho error en el cargue", "mal programado"
        ],
        context_words=[
            "sistema", "página", "portal", "aplicación", "app",
            "plataforma", "transacción", "proceso"
        ],
        negative_keywords=["solucionado", "resuelto", "arreglado", "funciona bien"],
        min_score=4.0,
        priority=3
    ),

    CategoryPattern(
        name="Problemas con la app móvil",
        cluster="PROBLEMAS_TECNICOS",
        keywords=[
            "app", "aplicación", "celular", "móvil", "movil", "android",
            "ios", "teléfono", "telefono", "reinstalé", "reinstale",
            "boté", "bote", "instalé", "instale"
        ],
        phrases=[
            "la app no funciona", "app no abre", "app no sirve",
            "app del celular", "aplicación móvil", "desde el celular no",
            "ya bote y reinstale la app", "app no me deja",
            "aplicación no sirve", "no me deja desde la app",
            "la app no activa"
        ],
        context_words=["instalar", "actualizar", "abrir", "descargar", "actualización"],
        negative_keywords=["funciona bien", "bien", "excelente"],
        min_score=5.0,
        priority=2
    ),

    CategoryPattern(
        name="Ventanas emergentes o pop-ups que bloquean",
        cluster="PROBLEMAS_TECNICOS",
        keywords=[
            "ventana", "emergente", "popup", "pop-up", "modal",
            "encuesta", "bloquea", "tapa", "cierra", "no deja navegar",
            "intrusiva", "constante"
        ],
        phrases=[
            "ventanas emergentes presentan mensajes de error",
            "terminé con 10 páginas abiertas", "la encuesta bloquea",
            "no puedo navegar con esta ventana", "cada 5 segundos",
            "mientras salga un aviso como este no deja trabajar",
            "me saca el letrero y me tapa", "no deja trabajar",
            "obligan a responder encuesta", "esto traba las transacciones",
            "no puedo estar contestando encuestas"
        ],
        context_words=["navegar", "página", "portal", "trabajar", "usar"],
        negative_keywords=[],
        min_score=6.0,
        priority=2
    ),

    CategoryPattern(
        name="Captcha o código de verificación no funciona",
        cluster="PROBLEMAS_TECNICOS",
        keywords=[
            "captcha", "código", "codigo", "verificación", "verificacion",
            "otp", "clave dinámica", "código dinámico", "sms", "mensaje"
        ],
        phrases=[
            "captcha no me dejó ingresar", "fue imposible el captcha",
            "al pegar la clave dinámica me salgo", "código nunca llegó",
            "código enviado a mi celular nunca llegó",
            "siempre falla después de recibir el otp",
            "cansón tener que enviar códigos de verificación",
            "no esta funcionando el envio de clave"
        ],
        context_words=["ingresar", "acceder", "verificar", "autenticar"],
        negative_keywords=[],
        min_score=6.0,
        priority=3
    ),

    CategoryPattern(
        name="Errores al adjuntar o cargar documentos",
        cluster="PROBLEMAS_TECNICOS",
        keywords=[
            "adjuntar", "cargar", "subir", "documento", "archivo",
            "foto", "imagen", "adjunto", "cargue", "pdf"
        ],
        phrases=[
            "no me permite adjuntar", "no deja adjuntar",
            "no me dejó subir", "error al adjuntar", "error en el cargue",
            "rechaza la solicitud por el adjunto", "no me permite adjuntar los documentos",
            "solo permite cargar un archivo", "muy poco tiempo para subir documentos",
            "mucho error en el cargue", "la validación del documento no funcionó",
            "esta molestando mucho la pagina para subir incapacidad",
            "con la toma de fotografia al documento es muy engorroso"
        ],
        context_words=["solicitud", "trámite", "proceso", "formulario"],
        negative_keywords=["adjuntado", "cargado", "exitoso"],
        min_score=5.0,
        priority=3
    ),

    CategoryPattern(
        name="Certificados o documentos no se generan o descargan",
        cluster="PROBLEMAS_TECNICOS",
        keywords=[
            "certificado", "descargar", "descarga", "generar", "genera",
            "extracto", "extractos", "tributario", "pdf", "descargable"
        ],
        phrases=[
            "no descarga", "no se descarga", "no genera el certificado",
            "no puedo descargar", "no me llegan los extractos",
            "no pude obtener mi certificado tributario",
            "no hay opción para sacar certificado tributario",
            "certificado tributario para el año 2025"
        ],
        context_words=["certificado", "extracto", "documento", "pdf"],
        negative_keywords=["descargado", "recibido", "generado"],
        min_score=5.0,
        priority=2
    ),

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # CLUSTER: AUTENTICACIÓN E IDENTIDAD
    # (nuevo en v3.0 — extraído de datos reales; antes estaba mezclado)
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    CategoryPattern(
        name="Problemas con autenticación biométrica o facial",
        cluster="AUTENTICACION",
        keywords=[
            "biométrica", "biometrica", "biométrico", "facial", "reconocimiento",
            "dactilar", "huella", "foto", "cámara", "escanear", "liveness",
            "identidad", "optimizada", "limite de tiempo"
        ],
        phrases=[
            "autenticación biométrica está muy mal optimizada",
            "proceso de reconocimiento de identidad y facial tedioso",
            "proceso de reconocimiento de identidad",
            "muy demorado el proceso de identificación de identidad",
            "nunca sirve el dactilar", "nunca pude hacer la verificación biométrica",
            "verificación biométrica nunca pude hacerla",
            "servidor no servía para la biometría",
            "escanear la identificación muy errado",
            "dan un límite de tiempo de 7 minutos",
            "para la verificación biométrica",
            "proceso de identidad tedioso",
            "inconvenientes para validacion de identidad"
        ],
        context_words=["validación", "identidad", "celular", "cámara", "portal"],
        negative_keywords=["funcionó", "fácil", "rápido"],
        min_score=5.0,
        priority=4
    ),

    CategoryPattern(
        name="Problemas para iniciar sesión o acceder",
        cluster="AUTENTICACION",
        keywords=[
            "ingresar", "ingreso", "iniciar sesión", "login", "acceder",
            "acceso", "contraseña", "clave", "usuario", "perfil de cliente",
            "no me deja ingresar", "no puedo ingresar"
        ],
        phrases=[
            "no puedo ingresar", "no me deja ingresar", "no me deja entrar",
            "no acepta mi clave", "error al iniciar sesión",
            "no me deja actualizar", "no me deja ingresar a perfil",
            "no me deja ingresar al perfil de riesgo",
            "no puedo iniciar sesión", "siempre falla después de recibir el otp",
            "mil veces para cambio de clave", "cambiando contraseña",
            "problemas para ingresar a mi cuenta",
            "no me deja ingresar a extractos"
        ],
        context_words=["cuenta", "portal", "plataforma", "app"],
        negative_keywords=["exitoso", "ingresé", "accedí"],
        min_score=4.0,
        priority=3
    ),

    CategoryPattern(
        name="Actualización de perfil de riesgo o datos obligatoria",
        cluster="AUTENTICACION",
        keywords=[
            "perfil", "riesgo", "actualizar", "actualización", "datos",
            "obligatorio", "obligatoria", "pide", "forzado"
        ],
        phrases=[
            "me obligaron a definir mi perfil de inversionista",
            "pide actualizar datos que no tiene sentido",
            "me obligan a responder encuesta de perfil",
            "ya me tiene perfilado", "no me deja actualizar el perfil de riesgo",
            "perfil de riesgo para poder hacer un retiro",
            "no me deja hacer nada", "no tengo el perfil",
            "dice que no tengo perfil cuando sí lo creé",
            "mi ejecutivo no ha marcado mi perfil"
        ],
        context_words=["perfil", "datos", "cuenta", "proceso"],
        negative_keywords=[],
        min_score=6.0,
        priority=2
    ),

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # CLUSTER: PROCESO Y TRÁMITE
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    CategoryPattern(
        name="Proceso complicado o con demasiados pasos",
        cluster="PROCESO_TRAMITE",
        keywords=[
            "complicado", "complejo", "difícil", "dificil", "engorroso",
            "tedioso", "pasos", "mucho proceso", "muchos pasos",
            "muchos códigos", "trabas", "enredo"
        ],
        phrases=[
            "muy complicado", "demasiado complicado", "algo complicado el proceso",
            "proceso muy complejo", "muchos pasos", "muchos de códigos",
            "mucho proceso de validación", "muy difícil hacer trámite",
            "mover el dinero debería ser más fácil", "no lo hagan más difícil",
            "son pasados de complejos", "demasiado enredo",
            "difícil de entender", "proceso engorroso",
            "que lio para la validación",
            "muy demorado todo super dificil realizar el tramite",
            "menus están escondidos", "muchos clics"
        ],
        context_words=["proceso", "trámite", "retiro", "solicitud", "transacción"],
        negative_keywords=["fácil", "facil", "sencillo", "simple", "ágil", "intuitivo"],
        min_score=4.0,
        priority=3
    ),

    CategoryPattern(
        name="Solicitud rechazada sin explicación clara",
        cluster="PROCESO_TRAMITE",
        keywords=[
            "rechazo", "rechazado", "rechazada", "rechazar", "rechazaron",
            "negado", "negada", "denegado", "no aprobaron", "motivo",
            "explicación", "explicacion"
        ],
        phrases=[
            "fue rechazado", "rechazaron mi solicitud", "no me aprobaron",
            "no explican el motivo", "ya me han rechazado",
            "llevo varios intentos y siempre me rechazan",
            "rechazan las solicitudes", "no indican por qué",
            "no dan explicación detallada", "ser más específico cuando rechacen",
            "no explican el rechazo", "la primera rechazada por que el",
            "se ha realizado la solicitud varias veces y siempre la rechazan",
            "segunda radicación", "documentación está correcta y la rechazan"
        ],
        context_words=["solicitud", "trámite", "retiro", "adjunto", "documento"],
        negative_keywords=["aprobado", "aceptado"],
        min_score=5.0,
        priority=4
    ),

    CategoryPattern(
        name="Demoras en aprobación o desembolso",
        cluster="PROCESO_TRAMITE",
        keywords=[
            "demora", "demorado", "tarda", "días", "semana", "mes", "meses",
            "espera", "esperando", "pendiente", "aún no", "todavía",
            "habiles", "hábiles"
        ],
        phrases=[
            "muchos días de espera", "llevo más de una semana",
            "me tomó un mes", "lleva tiempo", "aún pendiente",
            "5 días hábiles", "proceso de aprobación demora",
            "esperar hasta 6 meses", "no ha sido aprobado",
            "pido el retiro hoy y solo lo puedo recibir hasta el",
            "tardo 3 días en abrir", "lentitud en el proceso",
            "debe ser inmediato", "eso afecta mis fechas de pagos",
            "antes al realizar la misma solicitud recibía el dinero al siguiente día",
            "1 semana para tener mis aportes disponibles"
        ],
        context_words=["retiro", "cesantías", "desembolso", "solicitud", "consignación"],
        negative_keywords=["rápido", "inmediato", "al instante", "mismo día"],
        min_score=4.0,
        priority=3
    ),

    CategoryPattern(
        name="Límites de retiro o restricciones de monto",
        cluster="PROCESO_TRAMITE",
        keywords=[
            "monto", "límite", "limite", "tope", "valor completo", "totalidad",
            "todo el dinero", "todo mi ahorro", "retirar todo",
            "parcial", "mínimo", "maximo", "permitido",
            "retirar", "retiro", "cesantías", "cesantias", "dejando retirar",
            "dejan retirar", "no me dejan", "no me deja retirar"
        ],
        phrases=[
            "no me están dejando retirar mis cesantías",
            "no me deja retirar", "no me están dejando retirar",
            "no me dejan retirar", "no he podido retirar",
            "no me permite retirar el valor completo",
            "no me dejó retirar el valor completo",
            "no pude retirar todo", "solo el valor consignado",
            "no puedo retirar todo mi ahorro",
            "no dejan sacar todo el dinero de una vez",
            "no restringir los montos", "retirar más cantidad de dinero",
            "se supone que puedo retirar sin tope mínimo",
            "podían retirar más dinero", "no permiten realizar el retiro el mismo día",
            "solo puedo retirar hasta el 21 de mayo",
            "no me dejo retirar el valor completo de la matrícula",
            "en dejar sacar todo el dinero",
            "llevo más de un año queriendo retirar",
            "llevo mas de una semana intentando retirar"
        ],
        context_words=["retiro", "cesantías", "voluntarias", "saldo", "dinero"],
        negative_keywords=["suficiente", "bien", "completo"],
        min_score=5.0,
        priority=3
    ),

    CategoryPattern(
        name="Dinero no llega o no aparece en cuenta",
        cluster="PROCESO_TRAMITE",
        keywords=[
            "no llegó", "no llega", "no aparece", "consignación", "depositado",
            "girado", "desembolso", "transferencia", "registro"
        ],
        phrases=[
            "no registró el valor retirado en mi banco",
            "no ha llegado", "aún no llega", "no aparece en cuenta",
            "no me lo consignaran", "me va a tocar ir por un cheque",
            "no aparece el nombre de quien queda girado el cheque",
            "estoy esperando ver la consignación y no está",
            "no me están descontando dinero ni información",
            "no veo cómo enviar el dinero",
            "yo no elegí cheque, elegí consignación a mi cuenta",
            "prometieron giro directo icetex y todo es con cheque"
        ],
        context_words=["banco", "cuenta", "retiro", "saldo"],
        negative_keywords=["llegó", "recibido", "depositado", "apareció"],
        min_score=5.0,
        priority=3
    ),

    CategoryPattern(
        name="Adjuntar incapacidades — problemas específicos",
        cluster="PROCESO_TRAMITE",
        keywords=[
            "incapacidad", "incapacidades", "radicar", "radicación",
            "radicar incapacidad", "fecha incapacidad", "días incapacidad"
        ],
        phrases=[
            "no me dejó ingresar la fecha final de la incapacidad",
            "no me dejó seleccionar la fecha final correspondiente",
            "no me dejó subir los días completos",
            "no contestan y no puedo radicar la incapacidad",
            "no me dejó ingresar la fecha",
            "no entiendo porque tengo tantos inconvenientes para radicar",
            "más claridad en lo que se necesita para la incapacidad",
            "esta molestando mucho la pagina para subir incapacidad",
            "no mea llegado nada y ya más de 10 días que las envié"
        ],
        context_words=["incapacidad", "fecha", "días", "subir", "radicar"],
        negative_keywords=[],
        min_score=6.0,
        priority=4
    ),

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # CLUSTER: CUENTA BANCARIA
    # (nuevo cluster en v3.0 — antes estaba disperso)
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    CategoryPattern(
        name="No se puede inscribir o registrar cuenta bancaria",
        cluster="CUENTA_BANCARIA",
        keywords=[
            "inscribir", "inscribir cuenta", "registrar cuenta", "cuenta bancaria",
            "cuenta de ahorros", "inscripción", "registro", "inscribí"
        ],
        phrases=[
            "no me dejó inscribir mi cuenta", "no me deja inscribir",
            "no se puede inscribir la cuenta", "no hay opción para inscribir",
            "no hay ninguna opción para inscribir mi cuenta bancaria",
            "no encontré mi actual banco en las opciones",
            "la página no me permitió inscribir mi cuenta para el retiro",
            "no deja inscribir nueva cuenta", "no deja inscribir la cuenta",
            "no me permitía seleccionarla",
            "no encontré cómo registrar otra cuenta bancaria",
            "por más que intente inscribir la cuenta no deja",
            "no funciona el link ni el qr para inscribir la cuenta",
            "que página tan horrible después de 5 horas inscribir mi cuenta de banco",
            "no puedo inscribir mi cuenta bancaria",
            "no había manera de inscribir"
        ],
        context_words=["banco", "cuenta", "retiro", "pago", "nómina"],
        negative_keywords=["inscrita", "inscrito", "registrada", "registrado"],
        min_score=5.0,
        priority=5
    ),

    CategoryPattern(
        name="Banco o entidad financiera no está en el listado",
        cluster="CUENTA_BANCARIA",
        keywords=[
            "banco", "entidad", "bancos", "listado", "nubank", "finandina",
            "global66", "daviplata", "nequi", "rappi pay", "no aparece", "no está"
        ],
        phrases=[
            "no encontré mi actual banco en las opciones del listado",
            "actualmente tengo banco finandina",
            "no me permitió inscribir una cuenta de nubank",
            "cuenta global66 pero no me lo permitió",
            "aparece mensaje de longitud de cuenta incorrecta pero la cuenta es correcta",
            "no soportan todos los bancos"
        ],
        context_words=["banco", "entidad", "listado", "cuenta"],
        negative_keywords=[],
        min_score=7.0,
        priority=4
    ),

    CategoryPattern(
        name="Poder actualizar o cambiar cuenta bancaria",
        cluster="CUENTA_BANCARIA",
        keywords=[
            "actualizar cuenta", "cambiar cuenta", "nueva cuenta",
            "otra cuenta", "cuenta diferente", "cuenta nueva"
        ],
        phrases=[
            "poder actualizar mi cuenta bancaria en línea",
            "poder actualizar i cuenta bancaria",
            "no puedo cambiar mi cuenta",
            "quiero cambiar mi cuenta bancaria",
            "dejar registrar una cuenta para no tener que ir de manera presencial",
            "inscribir otras cuentas de manera fácil"
        ],
        context_words=["cuenta", "banco", "retiro", "actualizar"],
        negative_keywords=[],
        min_score=6.0,
        priority=3
    ),

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # CLUSTER: ATENCIÓN Y SERVICIO
    # (fusión de "falta de asesoría" + "falta de contacto asesor")
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    CategoryPattern(
        name="No hay canales de atención disponibles o no contestan",
        cluster="ATENCION_SERVICIO",
        keywords=[
            "teléfono", "telefono", "línea", "linea", "contestan",
            "whatsapp", "chat", "asesor", "comunicar", "contactar",
            "comunicación", "canales", "atención al cliente"
        ],
        phrases=[
            "no contestan al teléfono", "no contestan", "nadie responde",
            "no hay línea de atención", "los canales de comunicación son insuficientes",
            "debe existir una línea de contacto con funcionario",
            "no todo lo puede resolver la IA",
            "no pude hablar con un agente", "manda a whatsapp y no pude hablar",
            "ese chat no funciona", "el whatsapp es un desastre",
            "no tienen idea de lo que se les habla",
            "asesores con alto grado de desconocimiento",
            "no hay atención en las líneas telefónicas",
            "lineas de atencion que tienen no sirven para nada",
            "estuve tratando de comunicarme y no fue posible",
            "solicite inscripción de número de cuenta y nunca dieron solución",
            "no he podido comunicarme con un asesor",
            "no tengo con quien consultar",
            "no dar opción de contacto con algún asesor"
        ],
        context_words=["asesor", "agente", "soporte", "ayuda", "problema"],
        negative_keywords=["respondieron", "me ayudaron", "excelente atención"],
        min_score=5.0,
        priority=4
    ),

    CategoryPattern(
        name="Falta de asesoría o acompañamiento personalizado",
        cluster="ATENCION_SERVICIO",
        keywords=[
            "asesoría", "asesor", "consultor", "ejecutivo", "acompañamiento",
            "guía", "orientación", "seguimiento", "asesora", "asesoran"
        ],
        phrases=[
            "no tuve asesoría", "jamás he tenido una asesora que me guíe",
            "falta de asesoría", "no me asesoran", "nadie me orienta",
            "sin acompañamiento", "sin seguimiento",
            "asesor no responde", "necesito hablar con un asesor urgente",
            "tuve que escribirle a protección para que me asesoraran",
            "mas efectividad en las asesorias después que los documentos son rechazados",
            "atención es fatal", "cuando alguien contesta no tiene idea",
            "perdí 69 millones y siempre soy yo quien escribe"
        ],
        context_words=["proceso", "inversión", "portafolio", "retiro", "trámite"],
        negative_keywords=["buena", "excelente", "me acompañó", "me ayudó"],
        min_score=5.0,
        priority=3
    ),

    CategoryPattern(
        name="Calidad del servicio presencial deficiente",
        cluster="ATENCION_SERVICIO",
        keywords=[
            "presencial", "oficina", "punto de atención", "mayorca",
            "funcionario", "funcionarios", "atención presencial"
        ],
        phrases=[
            "atención presencial es tenaz", "funcionarios de afuera cuando direccionan es fatal",
            "no hay oficina presencial en villavicencio",
            "tuve que ir a uno de sus puntos para inscribir mi cuenta",
            "tuve que ir de manera presencial",
            "incontrol radicó directamente y nunca dio resultado"
        ],
        context_words=["oficina", "presencial", "punto", "ciudad"],
        negative_keywords=["buena", "excelente"],
        min_score=7.0,
        priority=2
    ),

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # CLUSTER: INFORMACIÓN Y CLARIDAD
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    CategoryPattern(
        name="Proceso o pasos no son claros",
        cluster="INFORMACION_CLARIDAD",
        keywords=[
            "claro", "clara", "claridad", "entiendo", "entiende",
            "comprendo", "confuso", "confusa", "oscuro", "opaco"
        ],
        phrases=[
            "no es muy claro el proceso", "proceso no es claro",
            "no me queda claro", "falta claridad",
            "no es clara la información", "información confusa",
            "pasos no son transparentes", "que los pasos sean más transparentes",
            "no es claro el costo tan exagerado del retiro",
            "no es muy claro qué documentos se solicitan",
            "no entendía a qué se refería",
            "no indica por qué rechaza",
            "no sé por qué no puedo hacer el retiro"
        ],
        context_words=["proceso", "pasos", "trámite", "requisitos", "solicitud"],
        negative_keywords=["claro", "clara", "entendí"],
        min_score=4.0,
        priority=3
    ),

    CategoryPattern(
        name="Información de saldos o portafolio difícil de consultar",
        cluster="INFORMACION_CLARIDAD",
        keywords=[
            "saldo", "portafolio", "consultar", "ver", "visualizar",
            "historial", "movimientos", "resumen", "inversión", "extracto"
        ],
        phrases=[
            "difícil encontrar ciertas cosas", "no me muestra bien reflejado mi saldo",
            "no da el total de mi ahorro", "no puedo ver la rentabilidad de mis portafolios",
            "hace meses que no logro ver la rentabilidad",
            "no permite verificar rendimientos de mi producto",
            "no me muestra el saldo de mi producto de ahorro",
            "demasiado enredo poder ver los movimientos",
            "no veo mis aportes", "no encuentro mi cuenta de ahorro",
            "no carga la información", "nunca salió el saldo",
            "quiero ver las fechas de vencimiento de mis inversiones",
            "no me muestra en página inicial el saldo",
            "historial de retiros", "no me da el total de mi ahorro"
        ],
        context_words=["saldo", "portafolio", "inversión", "cuenta", "ahorro"],
        negative_keywords=["veo", "aparece", "muestra", "encontré"],
        min_score=4.0,
        priority=3
    ),

    CategoryPattern(
        name="Documentos o requisitos solicitados no son claros",
        cluster="INFORMACION_CLARIDAD",
        keywords=[
            "documentos", "requisitos", "qué documentos", "cuáles documentos",
            "qué se necesita", "qué piden", "lista de documentos"
        ],
        phrases=[
            "no sé qué documentos", "no entiendo qué documentos piden",
            "más claridad en lo que se necesita",
            "no muy claro qué documentos se solicitan para el pago del impuesto predial",
            "es de mi salario pero el monto no me aplica",
            "explicar bien", "no entendía a qué se refería"
        ],
        context_words=["solicitud", "trámite", "adjuntar", "enviar"],
        negative_keywords=["claro", "entendí"],
        min_score=5.0,
        priority=2
    ),

    CategoryPattern(
        name="Portal o interfaz no es intuitiva",
        cluster="INFORMACION_CLARIDAD",
        keywords=[
            "intuitiva", "intuitivo", "amigable", "navegar", "manejar",
            "usar", "interfaz", "navegación", "encontrar"
        ],
        phrases=[
            "no es intuitiva", "cero intuitivo", "no es amigable",
            "difícil de entender", "difícil encontrar ciertas cosas",
            "hacer las pantallas más fáciles de navegar",
            "menus están escondidos", "hay que darle clic cosa por cosa",
            "no se puede hacer nada", "el sitio no es intuitivo",
            "muy digital y poco eficiente",
            "la manera en que muestra los portafolios son diferentes"
        ],
        context_words=["página", "portal", "interfaz", "app", "usar"],
        negative_keywords=["intuitiva", "intuitivo", "amigable", "fácil"],
        min_score=4.0,
        priority=2
    ),

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # CLUSTER: FINANCIERO Y RENDIMIENTOS
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    CategoryPattern(
        name="Bajos rendimientos o pérdidas",
        cluster="FINANCIERO_RENDIMIENTOS",
        keywords=[
            "rendimiento", "rendimientos", "rentabilidad", "rentabilidades",
            "pérdidas", "perdidas", "negativo", "negativa", "bajos", "mal"
        ],
        phrases=[
            "bajos rendimientos", "rendimientos muy bajos", "bajos los rendimientos",
            "rentabilidad negativa", "cada vez los ahorros son menos",
            "no gano los intereses deseados", "obtengo pérdidas",
            "mejores rendimientos en otros lugares",
            "cuentas de ahorro dan más", "portafolio no funciona",
            "parece que hay un error al calcular la rentabilidad",
            "mejorar mi portafolio", "45 días con"
        ],
        context_words=["fondo", "portafolio", "ahorro", "inversión"],
        negative_keywords=["buena", "alta", "excelente"],
        min_score=4.0,
        priority=3
    ),

    CategoryPattern(
        name="Falta de herramientas o información detallada de rendimientos",
        cluster="FINANCIERO_RENDIMIENTOS",
        keywords=[
            "herramienta", "simulador", "gráficos", "graficos",
            "detalle", "diario", "mensual", "xml", "descarga", "análisis"
        ],
        phrases=[
            "mostrar la rentabilidad diaria para descargar en formato xml",
            "contar con una herramienta para evaluar los rendimientos",
            "información es muy plana", "no permite tener detalle",
            "que funcionen las herramientas adecuadamente como el simulador de pensión",
            "no funciona el simulador", "quisiera más detalles para cálculos personales",
            "quiero ver las fechas de vencimiento de mis inversiones",
            "no puedo navegar en la sección de rentabilidades",
            "historial de retiros"
        ],
        context_words=["rendimiento", "portafolio", "inversión", "información"],
        negative_keywords=[],
        min_score=5.0,
        priority=2
    ),

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # CLUSTER: RETENCIONES Y COBROS
    # (nuevo cluster en v3.0 — muy frecuente en datos reales)
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    CategoryPattern(
        name="Inconformidad con retenciones o impuestos",
        cluster="RETENCIONES_COBROS",
        keywords=[
            "retención", "retencion", "retenciones", "impuesto", "impuestos",
            "tributario", "tributaria", "7%", "contingencia", "descuentan",
            "cobran", "cobro"
        ],
        phrases=[
            "no me deberían cobrar", "la retención", "retención muy alta",
            "no estoy de acuerdo con la retención",
            "no me agrada que realicen retenciones",
            "esta retención tan alta no debería",
            "no es claro el costo tan exagerado del retiro",
            "retienen más del 10% es un robo",
            "cobran por hacer los retiros",
            "cobran por una transacción que uno mismo tiene que realizar",
            "muchas trabas para el retiro, cobran por una transacción",
            "me quitaron 64.000 de impuesto tributario",
            "descuentan demasiado por este aporte",
            "los descuentos que realizan son exagerados",
            "descontaron mucho", "descuentan mucho dinero",
            "me quitaron 130 mil por contingencia",
            "porque tienen que retener más del 10%",
            "no tiene claro por qué un fondo tiene retención del 7%",
            "no entendí lo de la retención",
            "importante que me envíen el detalle de lo que me están descontando",
            "no sabía que descontaban dinero"
        ],
        context_words=["retiro", "rendimiento", "aporte", "dinero", "saldo"],
        negative_keywords=["de acuerdo", "entendí", "claro"],
        min_score=4.0,
        priority=4
    ),

    CategoryPattern(
        name="Cobros por PSE o fallas en pagos PSE",
        cluster="RETENCIONES_COBROS",
        keywords=[
            "pse", "transferencia", "pago", "aporte", "4x1000",
            "fallan", "rechazan"
        ],
        phrases=[
            "los pagos por PSE fallan demasiado",
            "fue rechazada la transacción por PSE",
            "no pude hacer la transferencia desde mi cuenta de ahorros",
            "hace varios meses no puedo hacer aportes",
            "me están robando la plata, un mes llevan aprobaron un aporte",
            "cobro del 4x1000", "eso me implicará cobro del 4x1000"
        ],
        context_words=["PSE", "banco", "aporte", "pago", "transferencia"],
        negative_keywords=[],
        min_score=6.0,
        priority=3
    ),

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # CLUSTER: EXPERIENCIA POSITIVA
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    CategoryPattern(
        name="Proceso rápido, fácil y ágil",
        cluster="EXPERIENCIA_POSITIVA",
        keywords=[
            "rápido", "rapido", "fácil", "facil", "sencillo", "ágil", "agil",
            "práctico", "practico", "intuitivo", "amigable", "cómodo", "comodo",
            "dinámico", "dinamico"
        ],
        phrases=[
            "muy rápido", "fácil de usar", "proceso fácil", "tramite super rapido",
            "facil y rapido", "muy ágil", "rápido y sencillo", "muy práctico",
            "fue muy rápido", "proceso fácil y ágil", "super fácil",
            "extremadamente fácil", "fue dinámico y fácil",
            "plataforma fácil de manejar", "fue rápido y la plataforma es fácil",
            "sin hacer filas ni tener que acudir a un punto",
            "facilidad de autogestión", "muy intuitiva y rápida"
        ],
        context_words=["proceso", "trámite", "transacción", "retiro", "portal"],
        negative_keywords=["pero", "sin embargo", "aunque", "complicado", "lento"],
        min_score=4.0,
        priority=2
    ),

    CategoryPattern(
        name="Experiencia general positiva o agradecimiento",
        cluster="EXPERIENCIA_POSITIVA",
        keywords=[
            "excelente", "escelente", "excelente", "bien", "bueno", "buena",
            "satisfecho", "satisfecha", "perfecto", "gracias", "agradezco",
            "felicitaciones", "felicito", "complacida", "genial", "maravilla"
        ],
        phrases=[
            "muy bien", "todo bien", "todo perfecto", "todo excelente",
            "sin novedad", "muchas gracias", "mil gracias",
            "excelente servicio", "buen servicio",
            "todo estuvo excelente", "todo estuvo bien",
            "muy buen servicio", "los felicito", "los amo",
            "agradecer por facilitar este tipo de trámites"
        ],
        context_words=["servicio", "atención", "proceso", "experiencia"],
        negative_keywords=["pero", "sin embargo", "aunque", "mal", "problema"],
        min_score=3.0,
        priority=1
    ),

    CategoryPattern(
        name="Sugerencia de mejora específica",
        cluster="EXPERIENCIA_POSITIVA",
        keywords=[
            "sugerencia", "mejorar", "podría", "debería", "sería bueno",
            "faltaría", "sugiero", "recomendaría", "ojalá"
        ],
        phrases=[
            "de pronto que guarden algunos datos de solicitudes pasadas",
            "enviar comprobante al correo",
            "poder guardar datos para no repetirlos",
            "aumentar más la rentabilidad",
            "dejar registrar una cuenta para no tener que ir presencialmente",
            "guarden algunos datos de solicitudes pasadas",
            "sería bueno que fueran iguales"
        ],
        context_words=["plataforma", "proceso", "portal", "servicio"],
        negative_keywords=[],
        min_score=5.0,
        priority=1
    ),

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # COMENTARIOS BREVES SIN CONTENIDO ANALIZABLE (nuevo — Cambio 1)
    # No entran al clustering matemático; se asignan directo por reglas
    # cuando el texto es muy corto o genérico (ver clustering.py)
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    CategoryPattern(
        name="Insatisfacción sin detalle específico",
        cluster="OTROS",
        keywords=[],
        phrases=[],
        context_words=[],
        negative_keywords=[],
        min_score=0.0,
        priority=0
    ),

    CategoryPattern(
        name="Comentario breve sin contenido analizable",
        cluster="OTROS",
        keywords=[],
        phrases=[],
        context_words=[],
        negative_keywords=[],
        min_score=0.0,
        priority=0
    ),

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # OTROS
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    CategoryPattern(
        name="Otros comentarios",
        cluster="OTROS",
        keywords=[],
        phrases=[],
        context_words=[],
        negative_keywords=[],
        min_score=0.0,
        priority=0
    ),
]


# ═══════════════════════════════════════════════════════════════════════════════
# SPLITTER DE COMENTARIOS (multi-etiqueta)
# ═══════════════════════════════════════════════════════════════════════════════

# Conectores adversativos y coordinantes que separan proposiciones
_SPLIT_PATTERN = re.compile(
    r'(?<=[.!?])\s+|'                   # Fin de oración
    r'\s*[,;]\s*(?=(?:pero|sin embargo|aunque|mas |'
    r'no obstante|a pesar|sin embargo|'
    r'y también|además|también|'
    r'por otro lado|por otra parte))',   # Comas antes de conectores
    flags=re.IGNORECASE
)

_CONNECTORS = re.compile(
    r'\b(pero|sin embargo|aunque|no obstante|a pesar de|'
    r'además|también|y también|por otro lado|'
    r'por otra parte|sin embargo|lamentablemente)\b',
    flags=re.IGNORECASE
)

def split_comment(text: str, min_length: int = 15) -> List[str]:
    """
    Divide un comentario en proposiciones para asignación multi-etiqueta.
    
    Estrategia:
      1. Dividir por signos de puntuación seguidos de mayúscula
      2. Dividir por conectores adversativos/coordinantes
      3. Filtrar fragmentos muy cortos (< min_length chars)
    
    Retorna lista de proposiciones. Si el comentario es corto,
    retorna [texto_original].
    """
    if not text or len(text) < min_length * 2:
        return [text]

    # Paso 1: dividir por puntuación
    parts = re.split(r'(?<=[.!?])\s+(?=[A-ZÁÉÍÓÚÑ])', text)

    # Paso 2: en cada parte, dividir por conectores fuertes
    result = []
    for part in parts:
        sub = re.split(_CONNECTORS, part)
        # Filtrar los propios conectores que quedaron como fragmentos
        for s in sub:
            s = s.strip()
            if s and len(s) >= min_length and not _CONNECTORS.match(s):
                result.append(s)

    return result if result else [text]


# ═══════════════════════════════════════════════════════════════════════════════
# MATCHER — SISTEMA DE SCORING v3.0
# ═══════════════════════════════════════════════════════════════════════════════

class KnowledgeBaseMatcher:
    """
    Sistema de matching con:
      - Scoring por frases, keywords, contexto y negativos
      - Umbral mínimo por categoría (min_score)
      - Desempate por priority
      - Soporte multi-etiqueta por proposición
      - Estadísticas de uso
    """

    def __init__(self, knowledge_base: List[CategoryPattern] = None):
        self.knowledge_base = knowledge_base or KNOWLEDGE_BASE
        self.stats: Dict = {
            "total_matches": 0,
            "multi_label_matches": 0,
            "category_counts": {},
        }

    # ─── Método principal: UNA etiqueta por grupo de comentarios ──────────────

    def match_category(self, comentarios: List[str]) -> str:
        """
        Encuentra la mejor categoría para un grupo de comentarios.
        Respeta min_score y priority de cada categoría.
        """
        texto = " ".join(comentarios).lower()
        best = self._best_match(texto)
        self._register_stat(best)
        return best

    # ─── Método multi-etiqueta: divide el texto en proposiciones ─────────────

    def match_all_categories(
        self,
        comentario: str,
        max_labels: int = 3
    ) -> List[Dict]:
        """
        Asigna múltiples etiquetas a un comentario dividiéndolo en proposiciones.

        Retorna lista de dicts:
          [{"proposicion": str, "categoria": str, "cluster": str, "score": float}, ...]

        Si el comentario es corto o uniforme, retorna una sola etiqueta.
        """
        proposiciones = split_comment(comentario)
        resultados = []
        etiquetas_usadas = set()

        for prop in proposiciones:
            texto = prop.lower()
            scores = self._score_all(texto)

            # Ordenar por score desc, luego priority desc
            candidatos = sorted(
                [(cat, s) for cat, s in scores.items() if s >= self.knowledge_base[
                    next(i for i, c in enumerate(self.knowledge_base) if c.name == cat)
                ].min_score],
                key=lambda x: (x[1], self._get_priority(x[0])),
                reverse=True
            )

            if not candidatos:
                cat_name = "Otros comentarios"
            else:
                cat_name = candidatos[0][0]
                score = candidatos[0][1]

            # Evitar etiquetas duplicadas
            if cat_name not in etiquetas_usadas and cat_name != "Otros comentarios":
                etiquetas_usadas.add(cat_name)
                cluster = self._get_cluster(cat_name)
                resultados.append({
                    "proposicion": prop,
                    "categoria": cat_name,
                    "cluster": cluster,
                    "score": scores.get(cat_name, 0)
                })

        # Si no se encontró nada o el comentario es vacío
        if not resultados:
            resultados.append({
                "proposicion": comentario,
                "categoria": "Otros comentarios",
                "cluster": "OTROS",
                "score": 0.0
            })

        self.stats["multi_label_matches"] += 1
        if len(resultados) > 1:
            self.stats["total_matches"] += len(resultados)

        return resultados[:max_labels]

    # ─── Métodos internos ─────────────────────────────────────────────────────

    def _best_match(self, texto: str) -> str:
        scores = self._score_all(texto)

        # Filtrar por min_score de cada categoría
        valid = {
            cat.name: scores[cat.name]
            for cat in self.knowledge_base
            if scores.get(cat.name, 0) >= cat.min_score
        }

        if not valid:
            return "Otros comentarios"

        # Ordenar: mayor score primero; empate → mayor priority
        best_name = max(
            valid,
            key=lambda name: (valid[name], self._get_priority(name))
        )
        return best_name

    def _score_all(self, texto: str) -> Dict[str, float]:
        return {cat.name: self._calculate_score(texto, cat) for cat in self.knowledge_base}

    def _calculate_score(self, texto: str, category: CategoryPattern) -> float:
        score = 0.0

        # Frases exactas: +10
        for phrase in category.phrases:
            if phrase in texto:
                score += 10.0

        # Keywords: +3 por ocurrencia
        for keyword in category.keywords:
            pattern = r'\b' + re.escape(keyword) + r'\b'
            matches = len(re.findall(pattern, texto))
            if matches:
                score += 3.0 * matches

        # Context words: +1
        for cw in category.context_words:
            pattern = r'\b' + re.escape(cw) + r'\b'
            if re.search(pattern, texto):
                score += 1.0

        # Negative keywords: -5 por ocurrencia
        for nk in category.negative_keywords:
            pattern = r'\b' + re.escape(nk) + r'\b'
            matches = len(re.findall(pattern, texto))
            if matches:
                score -= 5.0 * matches

        return score

    def _get_priority(self, cat_name: str) -> int:
        for cat in self.knowledge_base:
            if cat.name == cat_name:
                return cat.priority
        return 0

    def _get_cluster(self, cat_name: str) -> str:
        for cat in self.knowledge_base:
            if cat.name == cat_name:
                return cat.cluster
        return "OTROS"

    def _register_stat(self, category: str):
        self.stats["total_matches"] += 1
        self.stats["category_counts"][category] = (
            self.stats["category_counts"].get(category, 0) + 1
        )

    def get_statistics(self) -> Dict:
        return {
            "total_matches": self.stats["total_matches"],
            "multi_label_matches": self.stats["multi_label_matches"],
            "categories_used": len(self.stats["category_counts"]),
            "category_distribution": dict(
                sorted(
                    self.stats["category_counts"].items(),
                    key=lambda x: x[1],
                    reverse=True
                )
            ),
        }

    def get_cluster_summary(self) -> Dict[str, List[str]]:
        """Retorna las categorías agrupadas por cluster."""
        summary: Dict[str, List[str]] = {}
        for cat in self.knowledge_base:
            cluster_label = CLUSTERS.get(cat.cluster, cat.cluster)
            summary.setdefault(cluster_label, []).append(cat.name)
        return summary


# ═══════════════════════════════════════════════════════════════════════════════
# SINGLETON
# ═══════════════════════════════════════════════════════════════════════════════

_global_matcher: Optional[KnowledgeBaseMatcher] = None


def get_matcher(reset: bool = False) -> KnowledgeBaseMatcher:
    """Obtiene matcher singleton."""
    global _global_matcher
    if _global_matcher is None or reset:
        _global_matcher = KnowledgeBaseMatcher()
        logger.info(f"✅ Matcher v3.0 inicializado con {len(KNOWLEDGE_BASE)} categorías")
    return _global_matcher


# ═══════════════════════════════════════════════════════════════════════════════
# TEST RÁPIDO
# ═══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    print("\n" + "=" * 72)
    print("🗂️  KNOWLEDGE BASE v3.0 — PROTECCIÓN AFP")
    print("=" * 72)

    matcher = KnowledgeBaseMatcher()

    # Resumen por clusters
    print(f"\n📊 Total categorías: {len(KNOWLEDGE_BASE)}")
    print(f"📦 Clusters: {len(CLUSTERS)}\n")

    for cluster_label, cats in matcher.get_cluster_summary().items():
        print(f"  {cluster_label}  ({len(cats)} subcategorías)")
        for c in cats:
            print(f"    • {c}")

    # Pruebas con comentarios reales
    print("\n" + "=" * 72)
    print("🧪 PRUEBAS CON COMENTARIOS REALES")
    print("=" * 72)

    tests = [
        "en absolutamente todo pueden mejorar. la autenticación biométrica está muy mal optimizada. es un proceso en el cual dan un límite de tiempo de 7 minutos",
        "No me están dejando retirar mis cesantías",
        "no contestan al telefono y no puedo radicar la incapacidad",
        "La retención que me cobran es injusta, no me deberían cobrar nada",
        "Facil y rapido, muchas gracias",
        "No encontré mi actual banco en las opciones del listado, actualmente tengo Banco Finandina",
        "llevo mas de una semana intentando retirar las cesantias y las lineas de atencion no sirven para nada",
        "muy complejo hacer la solicitud y no responden para ayudar con el tramite",
    ]

    for t in tests:
        print(f"\n📝 '{t[:80]}...'")
        # Single label
        cat = matcher.match_category([t])
        cluster = matcher._get_cluster(cat)
        print(f"   → [{CLUSTERS.get(cluster, cluster)}] {cat}")
        # Multi-label
        multi = matcher.match_all_categories(t)
        if len(multi) > 1:
            print(f"   → Multi-etiqueta:")
            for r in multi:
                print(f"      • {r['categoria']} (score={r['score']:.0f})")

    print("\n" + "=" * 72)