from __future__ import annotations

from decimal import Decimal, InvalidOperation
from pathlib import Path

from flask import current_app

from .scraper import Scraper, format_brl, load_profile


PROFILE_PATH = Path(__file__).resolve().parent / "buscape_profile.json"


def _decimal(value):
    if value in (None, ""):
        return None
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None


def empty_quote(message="Sem cotacao"):
    return {
        "available": False,
        "signal": "-",
        "status": message,
        "average_price": None,
        "average_price_text": "Nao disponivel",
        "minimum_price": None,
        "maximum_price": None,
        "link": "",
        "error": message,
    }


def quote_purchase_item(item):
    estimated_value = _decimal(item.estimated_value)
    if estimated_value is None:
        return empty_quote("Sem valor estimado")
    try:
        profile = load_profile(PROFILE_PATH)
        timeout = float(current_app.config.get("PURCHASE_SCRAPER_TIMEOUT", min(float(profile.get("timeout", 30)), 8)))
        scraper = Scraper(profile=profile, base_url=profile.get("base_url", "https://www.buscape.com.br"), timeout=timeout, strict_numbers=True, reject_accessories=True)
        result = scraper.search(item.title)
    except Exception as exc:
        current_app.logger.warning("Falha ao cotar compra %s: %s", getattr(item, "id", "-"), exc)
        return empty_quote("Busca indisponivel")
    minimum = _decimal(result.minimum_price)
    maximum = _decimal(result.maximum_price)
    average = _decimal(result.average_price)
    inside_range = minimum is not None and maximum is not None and minimum <= estimated_value <= maximum
    reference_product = result.minimum_product or (result.accepted[0] if result.accepted else None)
    return {
        "available": True,
        "signal": "OK" if inside_range else "ALERTA",
        "status": "Dentro" if inside_range else "Fora",
        "average_price": average,
        "average_price_text": format_brl(float(average)) if average is not None else "Nao disponivel",
        "minimum_price": str(minimum) if minimum is not None else "",
        "maximum_price": str(maximum) if maximum is not None else "",
        "link": reference_product.link if reference_product else "",
        "error": "",
    }


def quote_purchase_items(items):
    return {item.id: quote_purchase_item(item) for item in items}
