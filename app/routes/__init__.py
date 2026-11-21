from functools import wraps

from flask import abort, current_app, session


def clear_session_preserving_language():
    language = session.get("language", "ar")
    session.clear()
    session["language"] = language


def doctor_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("doctor_id"):
            abort(401)
        return view(*args, **kwargs)
    return wrapped


def save_upload(file_storage, allowed_extensions, private=False):
    from pathlib import Path
    from uuid import uuid4

    from PIL import Image, UnidentifiedImageError
    from werkzeug.utils import secure_filename

    if not file_storage or not file_storage.filename:
        return None
    filename = secure_filename(file_storage.filename)
    extension = Path(filename).suffix.lower().lstrip(".")
    if extension not in allowed_extensions:
        raise ValueError("نوع الملف غير مدعوم. اختاري صورة أو فيديو بالصيغة المسموحة.")
    if extension in {"jpg", "jpeg", "png", "webp"}:
        try:
            file_storage.stream.seek(0)
            image = Image.open(file_storage.stream)
            image.verify()
            file_storage.stream.seek(0)
        except (UnidentifiedImageError, OSError, ValueError):
            raise ValueError("تعذر قراءة الصورة. اختاري ملف صورة صالحاً.")
    else:
        file_storage.stream.seek(0)
        header = file_storage.stream.read(12)
        file_storage.stream.seek(0)
        valid_video = (
            (extension in {"mp4", "mov"} and len(header) >= 8 and header[4:8] == b"ftyp")
            or (extension == "webm" and header.startswith(b"\x1a\x45\xdf\xa3"))
        )
        if not valid_video:
            raise ValueError("تعذر التحقق من ملف الفيديو. اختاري MP4 أو WEBM أو MOV صالحاً.")
    stored_name = f"{uuid4().hex}.{extension}"
    folder_key = "PRIVATE_UPLOAD_FOLDER" if private else "UPLOAD_FOLDER"
    file_storage.save(Path(current_app.config[folder_key]) / stored_name)
    return stored_name
