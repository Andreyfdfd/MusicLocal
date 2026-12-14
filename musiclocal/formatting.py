"""Отображение метаданных и единиц измерения."""


def safe_text(value, fallback="—") -> str:
    if value is None:
        return fallback
    text = str(value).strip()
    return text if text else fallback


def format_ms(milliseconds: int | None) -> str:
    total = max(0, int(milliseconds or 0)) // 1000
    hours, rem = divmod(total, 3600)
    minutes, seconds = divmod(rem, 60)
    if hours:
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"
    return f"{minutes:02d}:{seconds:02d}"


def format_bytes(size: int | None) -> str:
    value = max(0, int(size or 0))
    units = ["Б", "КБ", "МБ", "ГБ"]
    unit = units[0]
    for unit in units:
        if value < 1024 or unit == units[-1]:
            break
        value /= 1024
    if unit == "Б":
        return f"{int(value)} {unit}"
    return f"{value:.1f} {unit}"


def format_listening_ms(milliseconds: int | None) -> str:
    """Compact human-readable lifetime listening time."""
    total_minutes = max(0, int(milliseconds or 0)) // 60_000
    if total_minutes == 0:
        return "—" if not milliseconds else "< 1 мин"
    hours, minutes = divmod(total_minutes, 60)
    if hours:
        return f"{hours} ч {minutes:02d} мин" if minutes else f"{hours} ч"
    return f"{minutes} мин"
