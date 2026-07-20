from decimal import Decimal, InvalidOperation
from pathlib import Path
from flask import current_app
from scraperlib import Scraper, format_brl, load_profile

PROFILE_PATH = Path(__file__).resolve().parent / "scraper_profiles" / "site_profile.json"


def _decimal(value):
    if value in (None, ""):
        return None
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None


def _empty_quote(message="Sem cotação"):
    return {
        "available": False,
        "signal": "—",
        "status": message,
        "average_price": None,
        "average_price_text": "Não disponível",
        "minimum_price": None,
        "maximum_price": None,
        "link": "",
        "error": message,
    }


def quote_purchase_task(task):
    estimated_value = _decimal(task.estimated_value)
    if estimated_value is None:
        return _empty_quote("Sem valor estimado")

    try:
        profile = load_profile(PROFILE_PATH)
        timeout = float(current_app.config.get("PURCHASE_SCRAPER_TIMEOUT", min(float(profile.get("timeout", 30)), 8)))
        scraper = Scraper(
            profile=profile,
            base_url=profile.get("base_url", "https://www.buscape.com.br"),
            timeout=timeout,
            strict_numbers=True,
            reject_accessories=True,
        )
        result = scraper.search(task.title)
    except Exception as exc:
        current_app.logger.warning("Falha ao cotar compra %s: %s", task.id, exc)
        return _empty_quote("Busca indisponível")

    minimum = _decimal(result.minimum_price)
    maximum = _decimal(result.maximum_price)
    average = _decimal(result.average_price)
    inside_range = minimum is not None and maximum is not None and minimum <= estimated_value <= maximum
    reference_product = result.minimum_product or (result.accepted[0] if result.accepted else None)

    return {
        "available": True,
        "signal": "✅" if inside_range else "⚠️",
        "status": "Dentro" if inside_range else "Fora",
        "average_price": average,
        "average_price_text": format_brl(float(average)) if average is not None else "Não disponível",
        "minimum_price": minimum,
        "maximum_price": maximum,
        "link": reference_product.link if reference_product else "",
        "error": "",
    }


def quote_purchase_tasks(tasks):
    return {task.id: quote_purchase_task(task) for task in tasks}
