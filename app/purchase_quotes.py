from decimal import Decimal, InvalidOperation
from datetime import timedelta
import hashlib
import json
import threading
import time
from pathlib import Path
from flask import current_app
from sqlalchemy import select
from sqlalchemy.exc import OperationalError
from scraperlib import Scraper, format_brl, load_profile
from .models import PurchaseQuoteCache
from .extensions import db
from .timezone import local_now

PROFILE_PATH = Path(__file__).resolve().parent / "scraper_profiles" / "site_profile.json"
_RATE_LIMIT_LOCK = threading.Lock()
_LAST_REQUEST_AT = None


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


def _query_key(title):
    normalized = " ".join(str(title or "").casefold().split())
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _quote_from_payload(payload, estimated_value):
    minimum = _decimal(payload.get("minimum_price"))
    maximum = _decimal(payload.get("maximum_price"))
    average = _decimal(payload.get("average_price"))
    inside_range = (
        estimated_value is not None
        and minimum is not None
        and maximum is not None
        and minimum <= estimated_value <= maximum
    )
    return {
        "available": bool(payload.get("available")),
        "signal": "✅" if inside_range else "⚠️" if payload.get("available") else "—",
        "status": "Dentro" if inside_range else "Fora" if payload.get("available") else payload.get("status", "Sem cotação"),
        "average_price": average,
        "average_price_text": format_brl(float(average)) if average is not None else "Não disponível",
        "minimum_price": minimum,
        "maximum_price": maximum,
        "link": payload.get("link", ""),
        "error": payload.get("error", ""),
        "cached": bool(payload.get("cached")),
    }


def _rate_limit_allows():
    global _LAST_REQUEST_AT
    now = local_now()
    interval = float(current_app.config.get("PURCHASE_SCRAPER_MIN_INTERVAL_SECONDS", 2))
    with _RATE_LIMIT_LOCK:
        if _LAST_REQUEST_AT:
            remaining = interval - (now - _LAST_REQUEST_AT).total_seconds()
            if remaining > 0:
                time.sleep(remaining)
                now = local_now()
        _LAST_REQUEST_AT = now
        return True


def _cache_payload(cache, estimated_value):
    try:
        payload = json.loads(cache.payload)
    except (TypeError, json.JSONDecodeError):
        return None
    payload["cached"] = True
    return _quote_from_payload(payload, estimated_value)


def _load_quote_cache(condominium_id, query_key):
    try:
        return db.session.scalar(
            select(PurchaseQuoteCache).where(
                PurchaseQuoteCache.condominium_id == condominium_id,
                PurchaseQuoteCache.query_key == query_key,
            )
        )
    except OperationalError as exc:
        message = str(exc).lower()
        missing_table = "purchase_quote_cache" in message and (
            "no such table" in message or "does not exist" in message
        )
        if not missing_table:
            raise
        # Instalações locais antigas podem ainda não ter executado a migration.
        # O cache é opcional; criar somente esta tabela permite que Compras continue funcionando.
        db.session.rollback()
        PurchaseQuoteCache.__table__.create(bind=db.engine, checkfirst=True)
        return db.session.scalar(
            select(PurchaseQuoteCache).where(
                PurchaseQuoteCache.condominium_id == condominium_id,
                PurchaseQuoteCache.query_key == query_key,
            )
        )


def quote_purchase_task(task):
    estimated_value = _decimal(task.estimated_value)
    if estimated_value is None:
        return _empty_quote("Sem valor estimado")

    now = local_now()
    query_key = _query_key(task.title)
    cache = _load_quote_cache(task.condominium_id, query_key)
    if cache and cache.expires_at > now:
        return _cache_payload(cache, estimated_value) or _empty_quote("Cache inválido")

    if not _rate_limit_allows():
        if cache:
            stale = _cache_payload(cache, estimated_value)
            if stale:
                stale["status"] = "Cache anterior (limite de consultas)"
                return stale
        return _empty_quote("Aguardando limite de consultas")

    try:
        profile = load_profile(PROFILE_PATH)
        profile["robots_mode"] = current_app.config.get("PURCHASE_SCRAPER_ROBOTS_MODE", "warn")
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
        error_payload = {
            "available": False,
            "status": "Busca indisponível",
            "average_price": None,
            "minimum_price": None,
            "maximum_price": None,
            "link": "",
            "error": str(exc)[:500],
            "cached": False,
        }
        expires_at = now + timedelta(seconds=int(current_app.config.get("PURCHASE_SCRAPER_FAILURE_TTL_SECONDS", 120)))
        if cache:
            cache.payload = json.dumps(error_payload, ensure_ascii=False)
            cache.expires_at = expires_at
            cache.fetched_at = now
            cache.last_error = str(exc)[:1000]
        else:
            db.session.add(PurchaseQuoteCache(
                condominium_id=task.condominium_id,
                query_key=query_key,
                query_title=task.title,
                payload=json.dumps(error_payload, ensure_ascii=False),
                fetched_at=now,
                expires_at=expires_at,
                last_error=str(exc)[:1000],
            ))
        db.session.commit()
        return _empty_quote("Busca indisponível")

    minimum = _decimal(result.minimum_price)
    maximum = _decimal(result.maximum_price)
    average = _decimal(result.average_price)
    reference_product = result.minimum_product or (result.accepted[0] if result.accepted else None)
    payload = {
        "available": True,
        "status": "Cotação atualizada",
        "average_price": str(average) if average is not None else None,
        "minimum_price": str(minimum) if minimum is not None else None,
        "maximum_price": str(maximum) if maximum is not None else None,
        "link": reference_product.link if reference_product else "",
        "error": "",
        "cached": False,
    }
    expires_at = now + timedelta(seconds=int(current_app.config.get("PURCHASE_SCRAPER_CACHE_TTL_SECONDS", 900)))
    if cache:
        cache.payload = json.dumps(payload, ensure_ascii=False)
        cache.expires_at = expires_at
        cache.fetched_at = now
        cache.last_error = None
    else:
        db.session.add(PurchaseQuoteCache(
            condominium_id=task.condominium_id,
            query_key=query_key,
            query_title=task.title,
            payload=json.dumps(payload, ensure_ascii=False),
            fetched_at=now,
            expires_at=expires_at,
        ))
    db.session.commit()
    return _quote_from_payload(payload, estimated_value)


def quote_purchase_tasks(tasks):
    return {task.id: quote_purchase_task(task) for task in tasks}
