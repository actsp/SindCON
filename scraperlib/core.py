from __future__ import annotations

from dataclasses import dataclass
from statistics import mean
from urllib.parse import urlencode, urljoin, urlparse
import json
import re
import warnings
from urllib.robotparser import RobotFileParser
import unicodedata

import requests
from bs4 import BeautifulSoup

_ROBOTS_CACHE = {}


@dataclass(slots=True)
class Product:
    description: str
    price: float | None
    price_text: str
    store: str
    link: str
    image: str = ""
    installments: str = "Não informado"
    rating: str = "Não informada"
    accepted: bool = True
    reason: str = "Produto compatível"


@dataclass(slots=True)
class SearchResult:
    term: str
    accepted: list[Product]
    rejected: list[Product]
    average_price: float | None
    minimum_price: float | None
    maximum_price: float | None
    minimum_product: Product | None
    maximum_product: Product | None
    strategy: str
    request_info: dict


class Scraper:
    def __init__(
        self,
        profile: dict,
        base_url: str,
        timeout: float = 30,
        strict_numbers: bool = True,
        reject_accessories: bool = True,
    ):
        self.profile = profile
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.strict_numbers = strict_numbers
        self.reject_accessories = reject_accessories

    def search(self, term: str) -> SearchResult:
        url = self._build_url(term)
        html, request_info = self._download(url)
        soup = self._make_soup(html)

        products = self._parse_json(soup)
        strategy = "JSON"

        if not products:
            products = self._parse_html(soup)
            strategy = "HTML"

        if not products:
            raise RuntimeError(
                "Nenhum produto foi extraído. Revise os marcadores em Configuração."
            )

        accepted, rejected, seen = [], [], set()

        for product in products:
            key = (product.description.lower(), product.link)
            if key in seen:
                continue
            seen.add(key)

            ok, reason = self._analyze(product.description, term)
            product.accepted = ok
            product.reason = reason
            (accepted if ok else rejected).append(product)

        accepted.sort(
            key=lambda p: (
                p.price is None,
                p.price if p.price is not None else float("inf"),
            )
        )

        valid = [p for p in accepted if p.price is not None]
        if valid:
            min_product = min(valid, key=lambda p: p.price)
            max_product = max(valid, key=lambda p: p.price)
            avg = mean(p.price for p in valid)
            min_price = min_product.price
            max_price = max_product.price
        else:
            avg = min_price = max_price = None
            min_product = max_product = None

        return SearchResult(
            term=term,
            accepted=accepted,
            rejected=rejected,
            average_price=avg,
            minimum_price=min_price,
            maximum_price=max_price,
            minimum_product=min_product,
            maximum_product=max_product,
            strategy=strategy,
            request_info=request_info,
        )

    def _build_url(self, term: str) -> str:
        path = self.profile.get("search_path", "/search")
        parameter = self.profile.get("query_parameter", "q")
        return f"{self.base_url}{path}?{urlencode({parameter: term})}"

    def _download(self, url: str):
        try:
            robots_allowed = self._robots_allowed(url)
            robots_mode = self.profile.get("robots_mode")
            if robots_mode is None:
                robots_mode = "block" if self.profile.get("respect_robots", False) else "warn"
            if not robots_allowed and robots_mode == "block":
                raise RuntimeError("Consulta bloqueada pelo robots.txt do site de origem.")
            if not robots_allowed and robots_mode == "warn":
                warnings.warn(
                    "O robots.txt sinalizou restricao para esta URL; a consulta prosseguiu em modo de compatibilidade.",
                    RuntimeWarning,
                    stacklevel=2,
                )
            response = requests.get(
                url,
                headers=self.profile.get("headers", {}),
                timeout=self.timeout,
                allow_redirects=True,
            )
            response.raise_for_status()
            response.encoding = response.encoding or response.apparent_encoding
            return response.text, {
                "status_code": response.status_code,
                "final_url": response.url,
                "content_bytes": len(response.content),
            }
        except requests.Timeout as exc:
            raise RuntimeError(
                f"O site não respondeu em {self.timeout:g} segundos."
            ) from exc
        except requests.RequestException as exc:
            raise RuntimeError(f"Falha ao acessar o site: {exc}") from exc

    def _robots_allowed(self, url: str):
        parsed = urlparse(url)
        robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
        cached = _ROBOTS_CACHE.get(robots_url)
        if cached is None:
            try:
                response = requests.get(
                    robots_url,
                    headers=self.profile.get("headers", {}),
                    timeout=min(self.timeout, 5),
                    allow_redirects=True,
                )
                if response.status_code == 404:
                    allowed = True
                elif response.ok:
                    parser = RobotFileParser()
                    parser.set_url(robots_url)
                    parser.parse(response.text.splitlines())
                    allowed = parser.can_fetch(
                        self.profile.get("user_agent", self.profile.get("headers", {}).get("User-Agent", "*")),
                        url,
                    )
                else:
                    allowed = False
            except requests.RequestException:
                allowed = False
            _ROBOTS_CACHE[robots_url] = allowed
            cached = allowed
        return cached

    @staticmethod
    def _make_soup(html: str):
        try:
            return BeautifulSoup(html, "lxml")
        except Exception as exc:
            if "Couldn't find a tree builder" not in str(exc):
                raise
            return BeautifulSoup(html, "html.parser")

    def _parse_json(self, soup):
        fields = self.profile["json_fields"]
        found = []

        def walk(node):
            if isinstance(node, dict):
                if (
                    any(k in node for k in fields["name"])
                    and any(k in node for k in fields["url"])
                    and (
                        any(k in node for k in fields["price"])
                        or any(k in node for k in fields.get("best_offer", []))
                    )
                ):
                    found.append(node)
                for value in node.values():
                    walk(value)
            elif isinstance(node, list):
                for item in node:
                    walk(item)

        for script in soup.find_all("script"):
            content = (script.string or script.get_text(strip=True) or "").strip()
            if not content.startswith(("{", "[")):
                continue
            try:
                walk(json.loads(content))
            except json.JSONDecodeError:
                continue

        products = []
        for item in found:
            name = self._first(item, fields["name"], "")
            link = self._absolute(self._first(item, fields["url"], ""))
            price_raw = self._first(item, fields["price"], None)

            best_offer = self._first(item, fields.get("best_offer", []), {})
            if price_raw is None and isinstance(best_offer, dict):
                price_raw = self._first(best_offer, fields["price"], None)

            store = self._first(item, fields.get("store", []), "")
            if not store and isinstance(best_offer, dict):
                store = self._first(best_offer, fields.get("store", []), "")

            image = self._first(item, fields.get("image", []), "")
            rating = self._first(item, fields.get("rating", []), "Não informada")

            price = self._parse_price(price_raw)
            if name:
                products.append(
                    Product(
                        description=self._clean(name),
                        price=price,
                        price_text=self._format_brl(price),
                        store=self._clean(store) or "Não informada",
                        link=link,
                        image=self._absolute(image),
                        rating=self._clean(rating) or "Não informada",
                    )
                )
        return products

    def _parse_html(self, soup):
        selectors = self.profile["html_selectors"]
        title_nodes = []
        for selector in selectors.get("title", []):
            title_nodes.extend(soup.select(selector))

        products = []
        for title in title_nodes:
            name = self._clean(title.get_text(" ", strip=True))
            container = title
            for _ in range(10):
                container = getattr(container, "parent", None)
                if container is None:
                    break
                text = container.get_text(" ", strip=True)
                if container.find("a", href=True) and "R$" in text:
                    break

            if container is None:
                continue

            text = self._clean(container.get_text(" ", strip=True))
            price_text = ""
            for pattern in selectors.get("price_regex", []):
                match = re.search(pattern, text)
                if match:
                    price_text = match.group(0)
                    break

            link_node = container.find("a", href=True)
            image_node = container.find("img")
            price = self._parse_price(price_text)

            if name:
                products.append(
                    Product(
                        description=name,
                        price=price,
                        price_text=price_text or self._format_brl(price),
                        store="Não informada",
                        link=self._absolute(
                            link_node.get("href") if link_node else ""
                        ),
                        image=self._absolute(
                            (
                                image_node.get("src")
                                or image_node.get("data-src")
                                or ""
                            )
                            if image_node else ""
                        ),
                    )
                )
        return products

    def _analyze(self, description: str, term: str):
        cfg = self.profile["filters"]
        normalized = self._normalize(description)
        words = set(normalized.split())

        if self.reject_accessories:
            accessory_terms = set(cfg.get("accessory_terms", []))
            if words.intersection(accessory_terms):
                return False, "Acessório, peça ou serviço"

            for phrase in cfg.get("accessory_phrases", []):
                if self._normalize(phrase) in normalized:
                    return False, "Acessório, peça ou serviço"

        stop_words = set(cfg.get("stop_words", []))
        search_words = [
            w for w in re.findall(r"[a-z]+", self._normalize(term))
            if w not in stop_words
        ]
        equivalences = cfg.get("equivalences", {})

        for word in search_words:
            alternatives = set(equivalences.get(word, [word]))
            if not alternatives.intersection(words):
                return False, f"Termo obrigatório ausente: {word}"

        if self.strict_numbers:
            expected = re.findall(r"\b\d+(?:[.,]\d+)?\b", self._normalize(term))
            found = re.findall(r"\b\d+(?:[.,]\d+)?\b", normalized)

            for number in expected:
                if number not in found:
                    return False, f"Número pesquisado ausente: {number}"

        return True, "Produto compatível"

    @staticmethod
    def _first(data, fields, default=None):
        if not isinstance(data, dict):
            return default
        for field in fields:
            value = data.get(field)
            if value not in (None, "", [], {}):
                if isinstance(value, dict):
                    return (
                        value.get("value")
                        or value.get("amount")
                        or value.get("name")
                        or default
                    )
                return value
        return default

    @staticmethod
    def _clean(value):
        return " ".join(str(value or "").split())

    @staticmethod
    def _normalize(value):
        text = unicodedata.normalize("NFKD", str(value or ""))
        text = text.encode("ascii", "ignore").decode().lower()
        text = re.sub(r'(\d+(?:[.,]\d+)?)\s*["”″]', r"\1 polegadas", text)
        text = re.sub(
            r"(\d+(?:[.,]\d+)?)\s*(?:pols?|polegadas?)\b",
            r"\1 polegadas",
            text,
        )
        text = re.sub(r"[^a-z0-9.,]+", " ", text)
        return re.sub(r"\s+", " ", text).strip()

    @staticmethod
    def _parse_price(value):
        if value is None:
            return None
        if isinstance(value, (int, float)):
            return float(value)

        text = str(value)
        match = re.search(
            r"(?:R\$\s*)?(\d{1,3}(?:\.\d{3})*(?:,\d{2})|\d+(?:,\d{2})?|\d+(?:\.\d{2})?)",
            text,
        )
        if not match:
            return None

        number = match.group(1)
        if "," in number:
            number = number.replace(".", "").replace(",", ".")
        try:
            return float(number)
        except ValueError:
            return None

    @staticmethod
    def _format_brl(value):
        if value is None:
            return "Não disponível"
        formatted = f"{value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        return f"R$ {formatted}"

    def _absolute(self, value):
        if not value:
            return ""
        value = str(value)
        if value.startswith("//"):
            return "https:" + value
        return urljoin(self.base_url + "/", value)
