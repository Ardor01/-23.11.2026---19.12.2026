"""Business rules for resource booking."""
from __future__ import annotations
from datetime import date, time

WORK_START = time(9, 0)
WORK_END = time(18, 0)


class ValidationError(ValueError):
    pass


def validate_booking(booking_date: str, start_time: str, end_time: str, title: str, participants: str) -> tuple:
    try:
        date.fromisoformat(booking_date)
    except (TypeError, ValueError):
        raise ValidationError("Укажите корректную дату.")
    try:
        start = time.fromisoformat(start_time)
        end = time.fromisoformat(end_time)
    except (TypeError, ValueError):
        raise ValidationError("Укажите корректное время начала и окончания.")
    if start >= end:
        raise ValidationError("Время окончания должно быть позже времени начала.")
    if start < WORK_START or end > WORK_END:
        raise ValidationError("Бронирование возможно только в рабочее время с 09:00 до 18:00.")
    title = (title or "").strip()
    if len(title) < 3 or len(title) > 160:
        raise ValidationError("Название встречи должно содержать от 3 до 160 символов.")
    try:
        count = int(participants)
    except (TypeError, ValueError):
        raise ValidationError("Количество участников должно быть целым числом.")
    if not 1 <= count <= 1000:
        raise ValidationError("Количество участников должно быть от 1 до 1000.")
    return booking_date, start.strftime("%H:%M"), end.strftime("%H:%M"), title, count


def intervals_overlap(start_a: str, end_a: str, start_b: str, end_b: str) -> bool:
    return start_a < end_b and end_a > start_b
