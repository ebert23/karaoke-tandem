"""Retos de fechas especiales: temporadas que se activan solas y cumpleaños.

No viven en la base: vienen con la app, así que todos los grupos (viejos y
nuevos) los tienen sin migrar nada, y se actualizan con cada despliegue. Se
mezclan con la baraja del grupo solo mientras la fecha está activa.

Las fechas se calculan con la hora de Lima (UTC-5 todo el año, Perú no usa
horario de verano), porque es donde se usa la app: el 31 de diciembre a las
9 p. m. en Lima ya es 1 de enero en UTC.

Cada reto lleva una categoría de las de siempre, así el modo familiar sigue
ocultando los Picante y Shots también acá.
"""
from datetime import date, datetime, timedelta, timezone

LIMA = timezone(timedelta(hours=-5))

CUMPLEANOS = "cumpleanos"


def hoy_lima() -> date:
    return datetime.now(LIMA).date()


def _domingo_n(anio: int, mes: int, n: int) -> date:
    """El n-ésimo domingo del mes (Día de la Madre: 2.º de mayo; del Padre: 3.º de junio)."""
    d = date(anio, mes, 1)
    primer_domingo = d + timedelta(days=(6 - d.weekday()) % 7)
    return primer_domingo + timedelta(weeks=n - 1)


def _rango_anual(hoy: date, desde: tuple[int, int], hasta: tuple[int, int]) -> tuple[date, date] | None:
    """Rango (mes, día) → (mes, día) de este año; si cruza el año nuevo, se arma
    con el año que corresponda a `hoy`."""
    inicio = date(hoy.year, *desde)
    fin = date(hoy.year, *hasta)
    if inicio <= fin:
        return (inicio, fin) if inicio <= hoy <= fin else None
    # Cruza el 31 de diciembre (p. ej. 27-dic → 6-ene).
    if hoy >= inicio:
        return inicio, date(hoy.year + 1, *hasta)
    if hoy <= fin:
        return date(hoy.year - 1, *desde), fin
    return None


def _semana_antes(hoy: date, dia: date) -> tuple[date, date] | None:
    inicio = dia - timedelta(days=6)
    return (inicio, dia) if inicio <= hoy <= dia else None


# (id, etiqueta que ve la gente, cómo saber si está activa hoy, retos)
# Cada reto: (texto, dificultad, categoría).
TEMPORADAS = [
    (
        "navidad",
        "🎄 Navidad",
        lambda hoy: _rango_anual(hoy, (12, 1), (12, 26)),
        [
            ("Canta la canción como si fuera un villancico, con campanitas incluidas", "Fácil", "Creativo"),
            ("Cada vez que llegue el coro, cambia una palabra por \"Navidad\"", "Medio", "Creativo"),
            ("Todo el grupo hace de coro navideño: un \"ding dong\" en cada pausa", "Fácil", "Grupo"),
            ("Canta con voz de Papá Noel y termina con un \"jo, jo, jo\"", "Fácil", "Normal"),
            ("Antes de cantar, cuenta cuál fue tu mejor regalo de Navidad de niño", "Fácil", "Normal"),
            ("Elige a alguien para que sea tu reno: te acompaña bailando toda la canción", "Medio", "Grupo"),
            ("Dedica la canción a alguien con quien pasas esta Nochebuena", "Fácil", "Normal"),
            ("Canta la mitad de la canción con el ritmo de \"Feliz Navidad\"", "Difícil", "Creativo"),
            ("Al terminar, brinda con chocolate caliente (o lo que haya) por quien mejor cantó hoy", "Fácil", "Grupo"),
        ],
    ),
    (
        "anio_nuevo",
        "🎆 Año Nuevo",
        lambda hoy: _rango_anual(hoy, (12, 27), (1, 6)),
        [
            ("Antes de cantar, di tres deseos para el año que viene", "Fácil", "Normal"),
            ("Canta dando una vuelta por la sala con una maleta o mochila, para que el año traiga viajes", "Medio", "Creativo"),
            ("Ponte algo amarillo antes de cantar; si no tienes, que alguien te preste", "Fácil", "Normal"),
            ("El grupo cuenta del 10 al 0 y empiezas a cantar justo en el cero", "Fácil", "Grupo"),
            ("Cada vez que se repita el coro, come una uva imaginaria", "Fácil", "Creativo"),
            ("Dedica la canción a la persona que más te ayudó este año", "Medio", "Normal"),
            ("Toma un shot por cada propósito de año nuevo que ya sabes que no vas a cumplir (máximo 2)", "Medio", "Shots"),
            ("El grupo elige a alguien que brinda contigo con un trago antes del coro", "Fácil", "Shots"),
        ],
    ),
    (
        "amor_amistad",
        "💘 Amor y amistad",
        lambda hoy: _rango_anual(hoy, (2, 7), (2, 14)),
        [
            ("Dedica la canción a tu mejor amigo o amiga del grupo y di por qué", "Fácil", "Normal"),
            ("Canta mirando a los ojos a una persona distinta en cada estrofa", "Medio", "Picante"),
            ("Convierte la canción en una declaración de amor exagerada, rodilla en el piso incluida", "Medio", "Creativo"),
            ("Elige pareja de dueto; si la canción es triste, la cantan como si fuera feliz", "Medio", "Grupo"),
            ("Antes de cantar, cuenta en una frase la peor cita que has tenido", "Medio", "Picante"),
            ("El grupo hace un corazón con las manos cada vez que suena el coro", "Fácil", "Grupo"),
            ("Cántale la canción a tu mascota, real o imaginaria", "Fácil", "Normal"),
        ],
    ),
    (
        "dia_madre",
        "💐 Día de la Madre",
        lambda hoy: _semana_antes(hoy, _domingo_n(hoy.year, 5, 2)),
        [
            ("Dedica la canción a tu mamá y cuenta algo que siempre te dice", "Fácil", "Normal"),
            ("Canta como lo haría tu mamá cantando en la cocina", "Medio", "Creativo"),
            ("Imita cómo te llamaba tu mamá a almorzar, y recién ahí empieza a cantar", "Fácil", "Creativo"),
            ("Si tu mamá está en la reunión, llámala al frente para cantar juntos el coro", "Medio", "Grupo"),
            ("Graba un saludo cantado de 10 segundos para tu mamá y envíaselo", "Fácil", "Normal"),
            ("Todo el grupo canta el coro como un coro de iglesia", "Fácil", "Grupo"),
        ],
    ),
    (
        "dia_padre",
        "👔 Día del Padre",
        lambda hoy: _semana_antes(hoy, _domingo_n(hoy.year, 6, 3)),
        [
            ("Dedica la canción a tu papá y cuenta un consejo suyo", "Fácil", "Normal"),
            ("Canta con la pose de tu papá viendo un partido de fútbol", "Medio", "Creativo"),
            ("Cuenta el peor chiste de papá que conozcas antes de empezar", "Fácil", "Normal"),
            ("Si hay un papá en la reunión, él elige la próxima canción por ti", "Fácil", "Grupo"),
            ("Canta como si estuvieras en una parrillada cuidando la carne", "Medio", "Creativo"),
            ("Brinda con una chela por todos los papás del grupo", "Fácil", "Shots"),
        ],
    ),
    (
        "fiestas_patrias",
        "🇵🇪 Fiestas Patrias",
        lambda hoy: _rango_anual(hoy, (7, 20), (7, 31)),
        [
            ("Canta la canción en ritmo de marinera, pañuelo incluido", "Difícil", "Creativo"),
            ("Cada vez que suene el coro, todos gritan \"¡Viva el Perú!\"", "Fácil", "Grupo"),
            ("Antes de cantar, nombra tres platos peruanos en cinco segundos", "Fácil", "Normal"),
            ("Canta con la emoción de un narrador de fútbol en un gol de la selección", "Medio", "Creativo"),
            ("Cambia una palabra del coro por tu comida peruana favorita", "Medio", "Creativo"),
            ("Elige a alguien para bailar un festejo o un huaylas en la parte instrumental", "Medio", "Grupo"),
            ("Ponte algo rojo y blanco antes de cantar; si no tienes, improvisa con lo que haya", "Fácil", "Normal"),
            ("Brinda con un pisco por el Perú antes de cantar", "Fácil", "Shots"),
        ],
    ),
    (
        "criolla_halloween",
        "🎃 Criolla y Halloween",
        lambda hoy: _rango_anual(hoy, (10, 24), (11, 1)),
        [
            ("Canta la canción en ritmo de vals criollo", "Difícil", "Creativo"),
            ("Canta como un fantasma: voz de ultratumba y arrastrando los pies", "Fácil", "Creativo"),
            ("El grupo hace de cajón golpeando la mesa durante el coro", "Fácil", "Grupo"),
            ("Antes de cantar, nombra a un cantante criollo", "Medio", "Normal"),
            ("Canta como si estuvieras en una casa embrujada y te asustaras a cada rato", "Medio", "Creativo"),
            ("Elige a alguien para que te acompañe con palmas de jarana", "Fácil", "Grupo"),
            ("Brinda con un chilcano antes del coro", "Fácil", "Shots"),
        ],
    ),
]

# {nombre} se reemplaza por el nombre del cumpleañero del día.
RETOS_CUMPLEANOS = [
    ("Dedícale la canción a {nombre} y cántale mirándole a los ojos", "Fácil", "Normal"),
    ("{nombre} elige con quién cantas esta canción", "Fácil", "Grupo"),
    ("Cambia el coro para que hable de {nombre}", "Medio", "Creativo"),
    ("Antes de cantar, cuenta tu mejor recuerdo con {nombre}", "Fácil", "Normal"),
    ("Al terminar, todo el grupo le canta \"Feliz cumpleaños\" a {nombre} con el ritmo de esta canción", "Medio", "Grupo"),
    ("Canta como si fueras {nombre}: imita su forma de hablar o de bailar", "Medio", "Creativo"),
    ("Cuando termines, {nombre} te pone un reto extra", "Medio", "Grupo"),
    ("{nombre} elige la canción que cantará todo el grupo después de esta", "Fácil", "Grupo"),
    ("Brinda por {nombre} con un trago antes del último coro", "Fácil", "Shots"),
]


def _reto(id_reto: str, texto: str, dificultad: str, categoria: str, etiqueta: str) -> dict:
    return {"id": id_reto, "texto": texto, "dificultad": dificultad, "categoria": categoria, "especial": etiqueta}


def temporada_activa(hoy: date | None = None) -> dict | None:
    """La temporada de hoy, o None. Devuelve id, etiqueta, hasta (ISO) y retos."""
    hoy = hoy or hoy_lima()
    for id_temp, etiqueta, activa, retos in TEMPORADAS:
        rango = activa(hoy)
        if rango:
            return {
                "id": id_temp,
                "etiqueta": etiqueta,
                "hasta": rango[1].isoformat(),
                "retos": [_reto(f"E-{id_temp}-{i:02d}", t, d, c, etiqueta) for i, (t, d, c) in enumerate(retos, 1)],
            }
    return None


def cumpleanero_de_hoy(grupo: dict | None, hoy: date | None = None) -> str:
    """El cumpleañero solo vale el día en que se cargó: al día siguiente se
    apaga solo, sin que nadie tenga que acordarse de quitarlo."""
    if not grupo:
        return ""
    nombre = (grupo.get("cumpleanero") or "").strip()
    fecha = grupo.get("cumpleanero_fecha") or ""
    hoy = hoy or hoy_lima()
    return nombre if nombre and fecha == hoy.isoformat() else ""


def retos_cumpleanos(nombre: str) -> list[dict]:
    etiqueta = f"🎂 Cumpleaños de {nombre}"
    return [
        _reto(f"E-{CUMPLEANOS}-{i:02d}", t.replace("{nombre}", nombre), d, c, etiqueta)
        for i, (t, d, c) in enumerate(RETOS_CUMPLEANOS, 1)
    ]


def especiales_de_hoy(grupo: dict | None, hoy: date | None = None) -> list[dict]:
    """Todos los retos especiales que valen hoy para este grupo."""
    hoy = hoy or hoy_lima()
    retos = []
    nombre = cumpleanero_de_hoy(grupo, hoy)
    if nombre:
        retos += retos_cumpleanos(nombre)
    temporada = temporada_activa(hoy)
    if temporada:
        retos += temporada["retos"]
    return retos


def es_especial(id_reto: str) -> bool:
    return id_reto.startswith("E-")
