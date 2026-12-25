"""Endpoints de Sesiones de karaoke (modo día del evento)."""
from fastapi import APIRouter, Depends, HTTPException

from ..deps import get_grupo_id
from ..schemas import (
    CancionSesionOut,
    ColaAccionRequest,
    DueloCreate,
    ColaRequest,
    MarcarCantadaRequest,
    MoverColaRequest,
    ReaccionAceptadaOut,
    ReaccionesOut,
    ReaccionRequest,
    SesionCreate,
    SesionOut,
    SesionUnirseRequest,
    SiguienteRequest,
    VotarTurnoRequest,
    VotosTurnoOut,
)
from ..services import grupos as grupos_svc
from ..services import reacciones as reacciones_svc
from ..services import sesiones as svc

router = APIRouter(prefix="/api/sesiones", tags=["sesiones"])


@router.get("", response_model=list[SesionOut])
def historial(id_grupo: str = Depends(get_grupo_id)):
    return svc.historial(id_grupo)


@router.get("/activa", response_model=SesionOut | None)
def activa(id_grupo: str = Depends(get_grupo_id)):
    return svc.get_activa(id_grupo)


@router.post("", response_model=SesionOut)
def crear(data: SesionCreate, id_grupo: str = Depends(get_grupo_id)):
    try:
        return svc.crear(id_grupo, data.participantes)
    except ValueError as e:
        raise HTTPException(400, str(e))


@router.get("/{id_sesion}", response_model=SesionOut)
def obtener(id_sesion: str, id_grupo: str = Depends(get_grupo_id)):
    s = svc.get_por_id(id_grupo, id_sesion)
    if not s:
        raise HTTPException(404, "Sesión no encontrada")
    return s


@router.get("/{id_sesion}/detalle", response_model=list[CancionSesionOut])
def detalle(id_sesion: str, id_grupo: str = Depends(get_grupo_id)):
    return svc.detalle(id_grupo, id_sesion)


@router.post("/{id_sesion}/unirse", response_model=SesionOut)
def unirse(id_sesion: str, data: SesionUnirseRequest, id_grupo: str = Depends(get_grupo_id)):
    try:
        return svc.unirse(id_grupo, id_sesion, data.nombre)
    except ValueError as e:
        raise HTTPException(400, str(e))


@router.post("/{id_sesion}/cola", response_model=CancionSesionOut)
def agregar_a_cola(id_sesion: str, data: ColaRequest, id_grupo: str = Depends(get_grupo_id)):
    try:
        return svc.agregar_a_cola(id_grupo, id_sesion, data.id_cancion, data.cantantes)
    except ValueError as e:
        raise HTTPException(400, str(e))


@router.delete("/{id_sesion}/cola/{id_cancion}", status_code=204)
def quitar_de_cola(id_sesion: str, id_cancion: str, data: ColaAccionRequest, id_grupo: str = Depends(get_grupo_id)):
    try:
        svc.quitar_de_cola(id_grupo, id_sesion, id_cancion, data.id_usuario_actor)
    except PermissionError as e:
        raise HTTPException(403, str(e))
    except ValueError as e:
        raise HTTPException(400, str(e))


@router.post("/{id_sesion}/cola/{id_cancion}/mover", response_model=list[CancionSesionOut])
def mover_en_cola(id_sesion: str, id_cancion: str, data: MoverColaRequest, id_grupo: str = Depends(get_grupo_id)):
    try:
        return svc.mover_en_cola(id_grupo, id_sesion, id_cancion, data.id_usuario_actor, data.direccion)
    except PermissionError as e:
        raise HTTPException(403, str(e))
    except ValueError as e:
        raise HTTPException(400, str(e))


@router.post("/{id_sesion}/siguiente", response_model=CancionSesionOut)
def siguiente(id_sesion: str, data: SiguienteRequest, id_grupo: str = Depends(get_grupo_id)):
    try:
        return svc.siguiente_cancion(id_grupo, id_sesion, data.id_usuario_actor, data.modo)
    except PermissionError as e:
        raise HTTPException(403, str(e))
    except ValueError as e:
        raise HTTPException(400, str(e))


@router.post("/{id_sesion}/duelos", response_model=CancionSesionOut)
def crear_duelo(id_sesion: str, data: DueloCreate, id_grupo: str = Depends(get_grupo_id)):
    """Empieza un duelo y devuelve el turno del lado A, que ya queda en curso."""
    try:
        return svc.crear_duelo(id_grupo, id_sesion, data.id_usuario_actor, data.lado_a, data.lado_b, data.id_cancion)
    except PermissionError as e:
        raise HTTPException(403, str(e))
    except grupos_svc.FaltaMigracion as e:
        raise HTTPException(503, str(e))
    except ValueError as e:
        raise HTTPException(400, str(e))


@router.post("/{id_sesion}/canciones/{id_cancion}/votar_turno", response_model=VotosTurnoOut)
def votar_turno(id_sesion: str, id_cancion: str, data: VotarTurnoRequest, id_grupo: str = Depends(get_grupo_id)):
    try:
        return svc.votar_turno(id_grupo, id_sesion, id_cancion, data.id_usuario, data.puntuacion)
    except ValueError as e:
        raise HTTPException(400, str(e))


@router.get("/{id_sesion}/canciones/{id_cancion}/votos_turno", response_model=VotosTurnoOut)
def votos_turno(id_sesion: str, id_cancion: str, id_grupo: str = Depends(get_grupo_id)):
    try:
        return svc.votos_turno(id_grupo, id_sesion, id_cancion)
    except ValueError as e:
        raise HTTPException(404, str(e))


@router.post("/{id_sesion}/turnos/{id_fila}/reacciones", response_model=ReaccionAceptadaOut)
def reaccionar(id_sesion: str, id_fila: int, data: ReaccionRequest, id_grupo: str = Depends(get_grupo_id)):
    try:
        return reacciones_svc.reaccionar(id_grupo, id_sesion, id_fila, data.id_usuario, data.tipo)
    except reacciones_svc.FaltaMigracion as e:
        raise HTTPException(503, str(e))
    except ValueError as e:
        raise HTTPException(400, str(e))


@router.get("/{id_sesion}/turnos/{id_fila}/reacciones", response_model=ReaccionesOut)
def reacciones(id_sesion: str, id_fila: int, desde: int = 0, id_grupo: str = Depends(get_grupo_id)):
    try:
        return reacciones_svc.listar(id_grupo, id_sesion, id_fila, max(0, desde))
    except reacciones_svc.FaltaMigracion as e:
        raise HTTPException(503, str(e))


@router.post("/{id_sesion}/canciones/{id_cancion}/cantada", response_model=CancionSesionOut)
def marcar_cantada(id_sesion: str, id_cancion: str, data: MarcarCantadaRequest, id_grupo: str = Depends(get_grupo_id)):
    try:
        return svc.marcar_cantada(id_grupo, id_sesion, id_cancion, data.puntuacion)
    except ValueError as e:
        raise HTTPException(400, str(e))


@router.post("/{id_sesion}/canciones/{id_cancion}/saltar", response_model=CancionSesionOut)
def saltar(id_sesion: str, id_cancion: str, id_grupo: str = Depends(get_grupo_id)):
    try:
        return svc.saltar(id_grupo, id_sesion, id_cancion)
    except ValueError as e:
        raise HTTPException(400, str(e))


@router.post("/{id_sesion}/finalizar", response_model=SesionOut)
def finalizar(id_sesion: str, id_grupo: str = Depends(get_grupo_id)):
    try:
        return svc.finalizar(id_grupo, id_sesion)
    except ValueError as e:
        raise HTTPException(400, str(e))
