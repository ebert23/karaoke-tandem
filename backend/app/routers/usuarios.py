"""Endpoints de Usuarios."""
from fastapi import APIRouter, Depends, HTTPException

from ..deps import get_grupo_id
from ..schemas import EntrarConCuentaRequest, UsuarioCreate, UsuarioOut
from ..services import usuarios as svc

router = APIRouter(prefix="/api/usuarios", tags=["usuarios"])


@router.get("", response_model=list[UsuarioOut])
def listar(id_grupo: str = Depends(get_grupo_id)):
    return svc.listar(id_grupo)


@router.get("/{id_usuario}", response_model=UsuarioOut)
def obtener(id_usuario: str, id_grupo: str = Depends(get_grupo_id)):
    u = svc.get_por_id(id_grupo, id_usuario)
    if not u:
        raise HTTPException(404, "Usuario no encontrado")
    return u


@router.post("", response_model=UsuarioOut)
def crear_o_obtener(data: UsuarioCreate, id_grupo: str = Depends(get_grupo_id)):
    """Ingreso por nombre (sin cuenta). Un nombre que ya tiene cuenta exige
    iniciar sesión con esa cuenta."""
    try:
        return svc.get_or_create(id_grupo, data.nombre, data.foto, verificar_cuenta=True)
    except svc.NombreConCuenta as e:
        raise HTTPException(403, str(e))


@router.post("/cuenta", response_model=UsuarioOut)
def entrar_con_cuenta(data: EntrarConCuentaRequest, id_grupo: str = Depends(get_grupo_id)):
    """Usuario del grupo para la cuenta con sesión iniciada (Google o correo)."""
    try:
        return svc.entrar_con_cuenta(id_grupo, data.nombre, data.id_usuario_actual)
    except svc.FaltaMigracion as e:
        raise HTTPException(503, str(e))
    except PermissionError as e:
        raise HTTPException(401, str(e))
