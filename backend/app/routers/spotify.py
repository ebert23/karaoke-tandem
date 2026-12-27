"""Spotify: leer una playlist pública para sumar canciones a la lista."""
from fastapi import APIRouter, Depends, HTTPException

from .. import spotify_client
from ..deps import get_grupo_id

router = APIRouter(prefix="/api/spotify", tags=["spotify"])


@router.get("/playlist")
def playlist(link: str, id_grupo: str = Depends(get_grupo_id)):
    # id_grupo: solo para miembros de un grupo, para que no quede como un
    # proxy abierto a Spotify.
    try:
        return spotify_client.leer_playlist(link[:300])
    except spotify_client.SinConfigurar as e:
        raise HTTPException(503, str(e))
    except spotify_client.ErrorSpotify as e:
        raise HTTPException(400, str(e))
