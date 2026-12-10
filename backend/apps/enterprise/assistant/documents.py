"""Extraction du texte d'un document importé. Le fichier lui-même n'est pas conservé."""
import base64
import io
import os
import zipfile

from apps.ai_assistant import llm

from . import provider

MAX_BYTES = 5 * 1024 * 1024
MAX_UNZIPPED_BYTES = 40 * 1024 * 1024
MAX_TEXT_CHARS = 150_000
MAX_PDF_PAGES = 100
TEXT_EXTENSIONS = {'.txt', '.md', '.csv'}
IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.webp'}
ACCEPTED = sorted(TEXT_EXTENSIONS | IMAGE_EXTENSIONS | {'.pdf', '.docx'})

READ_PROMPT = ("Recopie tout le texte visible sur cette photo de document, ligne par ligne, avec les chiffres exacts. "
               "N'ajoute aucun commentaire et n'invente rien : écris [illisible] pour ce qui ne se lit pas. "
               "Si la photo ne contient aucun texte, réponds seulement : AUCUN TEXTE.")


class DocumentError(Exception):
    """Message destiné à l'utilisateur."""


def _decode(data):
    try:
        return data.decode('utf-8-sig')
    except UnicodeDecodeError:
        return data.decode('cp1252', errors='replace')


def _read_pdf(data):
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    if reader.is_encrypted:
        raise DocumentError("Ce PDF est protégé par un mot de passe.")
    text = '\n'.join(page.extract_text() or '' for page in reader.pages[:MAX_PDF_PAGES])
    if not text.strip():
        raise DocumentError("Ce PDF ne contient que des images (document scanné). "
                            "Importez plutôt une photo de la page (JPG ou PNG).")
    return text


def _read_docx(data):
    import docx

    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        if sum(info.file_size for info in archive.infolist()) > MAX_UNZIPPED_BYTES:
            raise DocumentError("Ce document Word est trop volumineux.")
    document = docx.Document(io.BytesIO(data))
    lines = [p.text for p in document.paragraphs]
    for table in document.tables:
        lines += [' | '.join(cell.text.strip() for cell in row.cells) for row in table.rows]
    return '\n'.join(lines)


def _read_image(data):
    from PIL import Image, ImageOps

    image = Image.open(io.BytesIO(data))
    image = ImageOps.exif_transpose(image).convert('RGB')
    image.thumbnail((1600, 1600))
    buffer = io.BytesIO()
    image.save(buffer, format='JPEG', quality=85)
    result = provider.generate(llm.LLMRequest(
        system="Tu transcris des documents (factures, contrats, analyses) sans rien interpréter.",
        prompt=READ_PROMPT, image_base64=base64.b64encode(buffer.getvalue()).decode(),
        max_tokens=1800, temperature=0.0, feature=provider.READ_FEATURE))
    if not result.ok:
        raise DocumentError("La lecture de la photo est impossible pour le moment (service d'IA indisponible). "
                            "Réessayez dans une minute.")
    if result.text.strip().upper().startswith('AUCUN TEXTE'):
        raise DocumentError("Aucun texte lisible sur cette photo.")
    return result.text


def extract_text(uploaded):
    """Texte d'un fichier envoyé ; lève ``DocumentError`` avec un message clair."""
    extension = os.path.splitext(uploaded.name or '')[1].lower()
    if extension not in ACCEPTED:
        raise DocumentError(f"Format non pris en charge. Formats acceptés : {', '.join(ACCEPTED)}.")
    if uploaded.size > MAX_BYTES:
        raise DocumentError("Fichier trop lourd (5 Mo au maximum).")
    data = uploaded.read()
    try:
        if extension in TEXT_EXTENSIONS:
            text = _decode(data)
        elif extension == '.pdf':
            text = _read_pdf(data)
        elif extension == '.docx':
            text = _read_docx(data)
        else:
            text = _read_image(data)
    except DocumentError:
        raise
    except Exception:  # fichier abîmé ou qui ment sur son format
        raise DocumentError("Impossible de lire ce fichier : il est peut-être abîmé.")
    text = text.replace('\x00', '').strip()
    if not text:
        raise DocumentError("Ce document ne contient aucun texte.")
    return text[:MAX_TEXT_CHARS]
