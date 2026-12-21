"""Fotoattēlu sagatavošana ideju kartītēm."""
from base64 import b64decode, b64encode
from io import BytesIO
from threading import Lock

from PIL import Image, ImageOps
from pillow_heif import register_heif_opener
from starlette.datastructures import UploadFile

MAX_FILE = 10 * 1024 * 1024
MAX_PIXELS = 25_000_000
PREFIX = "data:image/jpeg;base64,"
FORMATS = ("JPEG", "PNG", "WEBP", "HEIF")
INVALID = "Izvēlies derīgu JPEG, PNG, WebP vai HEIC/HEIF attēlu."

# Bezmaksas serverī vienlaikus atkodējam tikai vienu attēlu.
decode_lock = Lock()
register_heif_opener(decode_threads=1, depth_images=False, aux_images=False)


class PhotoLimitError(ValueError):
    """Lietotājai rādāms attēla izmēra ierobežojums."""


def thumbnail(file):
    # Formātu nosaka pēc faila satura. SVG un citi dokumenti nav atļauti.
    with Image.open(file, formats=FORMATS) as photo:
        if photo.width * photo.height > MAX_PIXELS:
            raise PhotoLimitError("Izvēlies mazāku attēlu, līdz 25 megapikseļiem.")
        photo.thumbnail((1024, 1024), Image.Resampling.LANCZOS)
        ImageOps.exif_transpose(photo, in_place=True)
        # Jaunā attēlā kopējam tikai pikseļus. EXIF, GPS un faila nosaukums nepaliek.
        clean = Image.new("RGB", photo.size, "white")
        rgba = photo.convert("RGBA")
        clean.paste(rgba, mask=rgba.getchannel("A"))
    for quality in (84, 72, 60):
        output = BytesIO()
        clean.save(output, "JPEG", quality=quality)
        if output.tell() <= 200 * 1024:
            return PREFIX + b64encode(output.getvalue()).decode("ascii")
        clean.thumbnail((clean.width * 3 // 4 + 1, clean.height * 3 // 4 + 1))
    raise PhotoLimitError("Neizdevās samazināt attēlu. Izvēlies mazāku failu.")


def from_form(data):
    # None saglabā līdzšinējo foto, tukšs teksts to noņem.
    if data.get("image_url"):
        raise ValueError("Attēlam izvēlies failu savā ierīcē.")
    upload = data.get("image")
    remove = data.get("remove_image") == "1"
    if not upload or (isinstance(upload, UploadFile) and not upload.filename and not upload.size):
        return "" if remove else None
    if not isinstance(upload, UploadFile):
        raise ValueError(INVALID)
    if remove:
        raise ValueError("Izvēlies jaunu attēlu vai noņem esošo.")
    if upload.size is None or upload.size > MAX_FILE:
        raise ValueError("Attēla izmērs nedrīkst pārsniegt 10 MiB.")
    try:
        with decode_lock:
            return thumbnail(upload.file)
    except PhotoLimitError:
        raise
    except (OSError, EOFError, SyntaxError, ValueError, RuntimeError, Image.DecompressionBombError):
        raise ValueError(INVALID) from None


def jpeg(stored):
    if not stored.startswith(PREFIX):
        raise LookupError("Attēls nav atrasts.")
    return b64decode(stored[len(PREFIX):], validate=True)
