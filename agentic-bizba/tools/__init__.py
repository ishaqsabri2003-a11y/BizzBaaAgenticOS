"""Tool implementations. Tools return dicts: {"ok": bool, "message": str, ...}."""


def human_size(n: float) -> str:
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"{int(n)} B" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"


def ok(message: str, **extra) -> dict:
    return {"ok": True, "message": message, **extra}


def fail(message: str, **extra) -> dict:
    return {"ok": False, "error": message, "message": message, **extra}
