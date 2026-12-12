"""Auditoria passiva de uma homepage pública. Python 3.10+, apenas biblioteca padrão."""
from __future__ import annotations

import argparse
import datetime as dt
import http.client
import io
import ipaddress
import json
import re
import socket
import ssl
import sys
import time
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urlunsplit
from urllib.robotparser import RobotFileParser


UA = "DigitalPresenceAuditAgent/1.0"
MAX_BODY = 768 * 1024
MAX_WIRE = MAX_BODY + 65536
TIMEOUT = 8.0
REQUEST_INTERVAL = 1.1
DIMENSIONS = {
    "seo": "Metadados e estrutura",
    "content": "Clareza do conteúdo",
    "accessibility": "Acessibilidade básica",
    "technical": "Coleta e rastreabilidade técnica",
    "visibility": "Sinais de descoberta",
}
VOID = frozenset("area base br col embed hr img input link meta param source track wbr".split())
DROP = frozenset("script style template noscript iframe object svg canvas".split())
CTA = re.compile(
    r"\b(fale|converse|contat[eo]|agend[ae]|solicite|or[çc]amento|compre|assine|"
    r"cadastre|come[cç][eo]|contact|schedule|book|request|buy|sign up|get started)\b", re.I
)
AUDIENCE = re.compile(
    r"\b(para|atendemos|voltad[oa] para|especializad[oa] em|for|built for|designed for|serving)\b",
    re.I,
)
PROOF = re.compile(
    r"\b(cases?|casos?|clientes?|depoimentos?|resultados?|portfolio|portf[oó]lio|"
    r"testimonials?|customers?|case stud(?:y|ies)|results?)\b", re.I
)
TRACKED = frozenset({"title", "h1", "h2", "h3", "h4", "h5", "h6", "a", "button", "p"})


def clean(value: str, limit: int = 200) -> str:
    return " ".join(value.split())[:limit]


class Source(HTMLParser):
    """Coleta estática; não interpreta CSS, JavaScript nem conteúdo embutido."""
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.frames: list[dict] = []
        self.title: list[str] = []
        self.description: list[str] = []
        self.headings: list[tuple[int, str]] = []
        self.links: list[tuple[str, str]] = []
        self.buttons: list[str] = []
        self.paragraphs: list[str] = []
        self.images = 0
        self.alt_missing = 0
        self.lang = ""
        self.meta: dict[str, str] = {}
        self.canonicals: list[str] = []
        self.schema: list[str] = []
        self.schema_invalid = 0
        self.schema_blocks = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if len(self.frames) > 160:
            raise ValueError("Profundidade HTML acima do limite")
        a = {k: v or "" for k, v in attrs}
        parent_hidden = any(x["hidden"] for x in self.frames)
        hidden = (parent_hidden or tag in DROP or "hidden" in a
                  or (tag == "input" and a.get("type", "").lower() == "hidden"))
        schema = tag == "script" and a.get("type", "").strip().lower() == "application/ld+json" and not parent_hidden
        if tag == "html" and not self.lang:
            self.lang = clean(a.get("lang", ""), 30)
        in_head = any(x["tag"] == "head" for x in self.frames)
        if tag == "meta" and not hidden and in_head:
            k = a.get("name", a.get("property", "")).strip().lower()
            v = clean(a.get("content", ""))
            if k == "description":
                self.description.append(v)
            if k:
                self.meta.setdefault(k, v)
        if tag == "link" and not hidden and in_head and "canonical" in a.get("rel", "").lower().split():
            self.canonicals.append(clean(a.get("href", ""), 500))
        if tag == "img" and not hidden:
            self.images += 1
            self.alt_missing += "alt" not in a
        if tag not in VOID:
            self.frames.append({
                "tag": tag, "attrs": a, "hidden": hidden, "schema": schema,
                "capture": (tag in TRACKED and not hidden) or schema, "data": [],
                "length": 0,
            })

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)

    def handle_data(self, data: str) -> None:
        if not self.frames:
            return
        current = self.frames[-1]
        if current["schema"]:
            self._append(current, data, 65536)
        elif not current["hidden"]:
            for x in self.frames:
                if x["capture"] and not x["schema"]:
                    self._append(x, data, 1100)

    @staticmethod
    def _append(frame: dict, fragment: str, limit: int) -> None:
        n = limit - frame["length"]
        if n > 0:
            body = fragment[:n]
            frame["data"].append(body)
            frame["length"] += len(body)

    def handle_endtag(self, tag: str) -> None:
        if tag in VOID:
            return
        i = next((i for i in range(len(self.frames)-1, -1, -1) if self.frames[i]["tag"] == tag), None)
        if i is not None:
            while len(self.frames) > i:
                self._finalize(self.frames.pop())

    def finish(self) -> None:
        self.close()
        while self.frames:
            self._finalize(self.frames.pop())

    def _finalize(self, frame: dict) -> None:
        if not frame["capture"]:
            return
        tag = frame["tag"]
        raw = "".join(frame["data"])
        if frame["schema"]:
            self.schema_blocks += 1
            try:
                data = json.loads(raw)
                if not isinstance(data, (dict, list)):
                    raise ValueError("JSON-LD must be object or array")
                stack = [data]
                for _ in range(512):
                    if not stack:
                        break
                    item = stack.pop()
                    if isinstance(item, list):
                        stack.extend(item)
                    elif isinstance(item, dict):
                        t = item.get("@type", [])
                        if isinstance(t, str):
                            t = [t]
                        if isinstance(t, list):
                            self.schema.extend(clean(k, 60) for k in t if isinstance(k, str))
                        stack.extend(item.values())
            except (ValueError, RecursionError):
                self.schema_invalid += 1
            return
        value = clean(raw)
        if tag == "title":
            self.title.append(value)
        elif tag.startswith("h") and len(tag) == 2:
            self.headings.append((int(tag[1]), value))
        elif tag == "a":
            self.links.append((frame["attrs"].get("href", "").strip(), value))
        elif tag == "button":
            self.buttons.append(value)
        elif tag == "p" and value:
            self.paragraphs.append(value)


def _safe_link(url: str, href: str):
    try:
        x = urlsplit(urljoin(url, href))
        return x if x.scheme in ("http", "https") and x.hostname and not x.username and not x.password else None
    except ValueError:
        return None


def visibility_protocol() -> dict:
    return {
        "direct": dict.fromkeys(("Google", "ChatGPT", "Claude", "Gemini", "Perplexity"), "unverified"),
        "note": "Nenhuma consulta a Google ou IAs foi executada. Sinais no HTML não demonstram indexação, ranking, citação ou recomendação.",
        "protocol": [
            "Defina antes do teste dois prompts não marcários e um controle com marca. Fixe idioma, região e data.",
            "Execute cada consulta em sessão nova. Anote ferramenta, modo de busca, data/hora, idioma/região e se a busca web realmente ocorreu.",
            "Guarde o prompt, a resposta ou captura e URLs apresentadas. Classifique separadamente ausência, menção, link relacionado, citação e recomendação.",
            "Use as mesmas perguntas e condições entre rodadas. Registre falhas ou acesso indisponível como não verificado, nunca como zero.",
        ],
    }


def analyze(html: str, url: str, *, collected_at: str, mode: str = "fixture",
            status: int | None = 200, robots: dict | None = None,
            sitemap: dict | None = None) -> dict:
    """Extrai evidências da representação recebida. Ausência em HTML não é ausência no site."""
    dims = {k: {"label": label, "status": "unverified", "summary": "Não verificado", "checks": {}}
            for k, label in DIMENSIONS.items()}
    findings: list[dict] = []
    vis = visibility_protocol()

    def add(id_: str, dimension: str, classification: str, title: str, evidence: str,
            action: str, verification: str, *, impact: str = "medium", effort: str = "low",
            confidence: str = "high", method: str = "HTML recebido · análise estática",
            source: str = url) -> None:
        findings.append({
            "id": id_, "dimension": dimension, "classification": classification,
            "title": title, "evidence": evidence, "url": source, "method": method,
            "impact": impact, "effort": effort, "confidence": confidence,
            "action": action, "verification": verification,
        })

    report = {"url": url, "collected_at": collected_at, "mode": mode, "status": status,
              "dimensions": dims, "findings": findings, "visibility": vis, "sitemap": sitemap,
              "robots": robots, "schema_version": "1.0"}
    for name, record in (("robots", robots), ("sitemap", sitemap)):
        q = (record or {}).get("state", "unknown")
        classification = "observed" if q in {"available", "absent", "blocked", "invalid"} else "unverified"
        src = (record or {}).get("url") or urljoin(url, "/robots.txt" if name == "robots" else "/sitemap.xml")
        label = "robots.txt" if name == "robots" else "Sitemap"
        dims["technical"]["checks"][name] = q
        if classification == "observed":
            dims["technical"]["status"] = "observed"
        if q != "available":
            add(name, "technical", classification, label + " · " + {
                "absent": "não encontrado na URL testada", "unknown": "não verificado",
                "blocked": "acesso bloqueado", "invalid": "formato não confirmado",
            }.get(q, q), (record or {}).get("detail", "Nenhuma evidência coletada."),
                "Conferir a publicação e as restrições do recurso no domínio.", "Repetir a coleta e registrar a resposta.",
                impact="low", confidence="high" if classification == "observed" else "low",
                method="GET HTTPS limitado, ou evidência fornecida no cenário", source=src)
    if not html.strip() or len(html.encode("utf-8")) > MAX_BODY or status is None or not 200 <= status < 300:
        dims["technical"]["summary"] = "HTML indisponível para análise"
        add("page-unavailable", "technical", "unverified", "Homepage não analisada",
            f"Status HTTP: {status if status is not None else 'não confirmado'}; HTML vazio, indisponível ou acima do limite.",
            "Confirmar acesso e formato HTML; não interpretar a falha como ausência de conteúdo.", "Repetir a coleta da homepage.",
            method="Resposta da homepage", confidence="low")
        return report
    p = Source()
    try:
        p.feed(html)
        p.finish()
    except (AssertionError, ValueError, RecursionError):
        add("parse-error", "technical", "unverified", "HTML não pôde ser interpretado", "O parser não concluiu a leitura.",
            "Conferir uma nova captura.", "Repetir a análise em uma captura válida.", confidence="low")
        return report

    dims["technical"]["status"] = "observed"
    dims["technical"]["summary"] = "HTML recebido, sem renderização"
    dims["technical"]["checks"].update({"http_status": status, "html_utf8_bytes": len(html.encode("utf-8")),
                                         "core_web_vitals": "unverified", "broken_link_status": "unverified"})
    h1 = [val for n, val in p.headings if n == 1]
    titles = [x for x in p.title if x]
    descriptions = [x for x in p.description if x]
    json_types = sorted(set(p.schema))
    og = sorted(k for k,v in p.meta.items() if k.startswith("og:") and v)
    dims["seo"].update(status="observed", summary=f"{len(h1)} H1 · {p.schema_blocks} bloco(s) JSON-LD",
                       checks={"title": titles, "description": descriptions, "headings": [
                           {"level": lvl, "text": val} for lvl,val in p.headings[:40]],
                               "canonical": p.canonicals, "open_graph": og, "json_ld_types": json_types,
                               "json_ld_invalid": p.schema_invalid})
    if len(titles) != 1:
        add("title-count", "seo", "observed", "Título ausente ou múltiplo",
            f"{len(titles)} elemento(s) title preenchido(s).", "Definir um título único que descreva a oferta.",
            "Conferir um único title preenchido no código-fonte.", impact="high")
    if not descriptions:
        add("description", "seo", "observed", "Descrição ausente no HTML", "Nenhuma meta description preenchida no head.",
            "Escrever uma descrição fiel à página.", "Conferir a presença da tag no head.")
    if len(h1) != 1 or (h1 and not h1[0]):
        add("h1-count", "seo", "observed", "Estrutura de H1 merece revisão",
            f"{len(h1)} elemento(s) H1. Trata-se de uma observação de estrutura, não de penalidade de ranking.",
            "Validar a hierarquia de títulos e uma formulação clara da página.", "Revisar a hierarquia no código e na apresentação.")
    if p.schema_invalid:
        add("json-ld-invalid", "seo", "observed", "JSON-LD sem estrutura válida",
            f"{p.schema_invalid} de {p.schema_blocks} bloco(s) não puderam ser lidos como objeto ou lista JSON.",
            "Revisar a sintaxe e testar os dados estruturados.", "O mesmo parser deve ler o JSON sem erro.")
    if not p.canonicals:
        add("canonical-not-seen", "seo", "observed", "Canonical não encontrado na página",
            "Nenhum link rel=canonical no head do HTML inspecionado.", "Avaliar canonical conforme a política de URLs; não supor duplicação.",
            "Conferir a URL pretendida e a existência de variantes antes de editar.", impact="low")
    else:
        unresolved = [x for x in p.canonicals if not x or not _safe_link(url, x)]
        if unresolved:
            add("canonical-format", "seo", "observed", "Canonical não resolvido", "Ao menos um href canonical vazio ou fora de HTTP(S).",
                "Validar a URL canônica proposta.", "Conferir se o HTML retorna referência HTTP(S) resolvível.")

    host = _safe_link(url, url)
    buckets = {"internal": 0, "external": 0, "anchor": 0, "other_or_invalid": 0}
    empty_names = 0
    ctas = []
    for href, name in p.links:
        if not name and href and not href.startswith("#"):
            empty_names += 1
        if href.startswith("#"):
            buckets["anchor"] += 1
        else:
            x = _safe_link(url, href) if href else None
            if x and host:
                buckets["internal" if x.hostname == host.hostname else "external"] += 1
            else:
                buckets["other_or_invalid"] += 1
        if name and CTA.search(name):
            ctas.append(name)
    ctas.extend(v for v in p.buttons if CTA.search(v))
    ctas = list(dict.fromkeys(ctas))[:10]
    body = " ".join(h1 + [v for _,v in p.headings] + p.paragraphs)
    audience = [x for x in p.paragraphs if AUDIENCE.search(x)][:4]
    proof = [x for x in p.paragraphs+[v for _,v in p.headings] if PROOF.search(x)][:4]
    opening = clean(" ".join(h1 + p.paragraphs[:2]), 300)
    dims["content"].update(status="derived", summary="Triagem textual, não validação da mensagem",
                           checks={"opening": opening, "ctas": ctas, "audience_candidates": audience,
                                   "proof_candidates": proof, "links": buckets, "text_chars_sample": len(body)})
    if not ctas:
        add("cta-review", "content", "derived", "CTA não identificado pela triagem",
            "Nenhum rótulo de link/botão combinou com o vocabulário de CTA do protótipo.",
            "Revisar se o próximo passo está explícito e visível.", "Testar a tarefa de contato com uma pessoa e conferir o rótulo.",
            confidence="medium", method="Heurística de vocabulário PT/EN")
    else:
        add("cta-found", "content", "derived", "Possíveis CTAs no conteúdo",
            "; ".join(ctas[:4]), "Conferir se a ação é adequada à oferta e tem destino funcional.",
            "Abrir os CTAs manualmente e observar o percurso.", impact="low", confidence="medium",
            method="Heurística de vocabulário PT/EN")
    for key, evidence, title in (("audience", audience, "Expressões de público ou direcionamento"),
                                 ("proof", proof, "Expressões de prova ou credibilidade")):
        add(f"{key}-review", "content", "derived", title,
            " · ".join(evidence[:2]) or "O vocabulário limitado não identificou um trecho correspondente.",
            "Confirmar a mensagem em leitura editorial; a ocorrência de palavras não prova clareza nem credibilidade.",
            "Pedir a um leitor que identifique o público e a prova concreta, sem contexto prévio.",
            impact="low", confidence="low", method="Triagem textual PT/EN, sem inferência por IA")
    dims["accessibility"].update(status="observed", summary=f"{p.alt_missing} de {p.images} imagens sem atributo alt",
                                 checks={"html_lang":p.lang,"images":p.images,"images_missing_alt":p.alt_missing,
                                         "link_text_missing":empty_names,"conformance":"unverified"})
    if not p.lang:
        add("language", "accessibility", "observed", "Idioma do documento ausente", "Atributo lang ausente ou vazio na raiz HTML.",
            "Declarar o idioma do documento.", "Conferir lang em html e validar com tecnologia assistiva.")
    if p.alt_missing:
        add("missing-alt", "accessibility", "observed", "Imagens sem atributo alt",
            f"{p.alt_missing} de {p.images} imagens analisadas não têm atributo alt. alt vazio pode ser adequado a imagens decorativas.",
            "Distinguir imagens informativas de decorativas e definir o alt correspondente.", "Revisar cada imagem no HTML e em leitor de tela.")
    if empty_names:
        add("link-text", "accessibility", "derived", "Links sem texto visível na captura",
            f"{empty_names} link(s) sem texto direto; podem existir nomes por imagem, aria-label ou renderização.",
            "Verificar o nome acessível dos links em navegador.", "Inspecionar nomes na árvore de acessibilidade.",
            impact="low", confidence="medium", method="Heurística estática: não calcula nome acessível")
    directives = {k:v for k,v in p.meta.items() if k in {"robots", "googlebot", "bingbot"}}
    dims["visibility"].update(status="derived", summary="Proxy técnico; presença em terceiros não medida",
                             checks={"meta_robots":directives,"has_description":bool(descriptions),
                                     "has_json_ld":bool(json_types),"has_canonical":bool(p.canonicals),
                                     "direct":vis["direct"]})
    if any(re.search(r"\b(noindex|none)\b", x, re.I) for x in directives.values()):
        add("meta-noindex", "visibility", "observed", "Diretiva noindex/none encontrada",
            ", ".join(f"{k}: {v}" for k,v in directives.items()), "Confirmar se a diretiva é intencional.",
            "Checar a diretiva e o estado de indexação na ferramenta do site, sem presumir resultado.", impact="high")
    add("visibility-unverified", "visibility", "unverified", "Presença em Google e IAs não testada",
        vis["note"], "Executar o protocolo manual e preservar as respostas.", "Comparar consultas idênticas, com data e condições registradas.",
        impact="low", confidence="low", method="Protocolo de observação externa; não executado")
    return report


def canonical_url(value: str, *, offline: bool = False) -> str:
    """Aceita nomes DNS públicos em HTTPS, sem credenciais, porta extra ou fragmento."""
    if not value or len(value) > 4096 or re.search(r"[\x00-\x20\x7f\\]", value):
        raise ValueError("URL inválida")
    p = urlsplit(value)
    if p.scheme != "https" or not p.hostname or p.username is not None or p.password is not None:
        raise ValueError("Somente HTTPS público, sem credenciais")
    if p.port not in (None, 443) or p.fragment or (p.query and not offline):
        raise ValueError("Porta não permitida, fragmento ou parâmetros de consulta")
    try:
        host = p.hostname.encode("idna").decode("ascii").lower()
    except UnicodeError as e:
        raise ValueError("Domínio inválido") from e
    if (len(host) > 253 or not re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z](?:[a-z0-9-]{0,61}[a-z0-9])?", host)
            or (not offline and host.rsplit(".", 1)[-1] in {"localhost", "local", "internal", "invalid", "test", "example", "onion", "lan", "home"})):
        raise ValueError("Somente nomes DNS públicos")
    # ASCII percent escapes can be supplied by user; raw Unicode paths are not accepted in request line.
    try:
        (p.path + p.query).encode("ascii")
    except UnicodeError as e:
        raise ValueError("Codifique o caminho da URL em UTF-8 percentual") from e
    return urlunsplit(("https", host, p.path or "/", p.query, ""))


def approved_addresses(host: str) -> list[tuple]:
    addresses = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    if not addresses:
        raise OSError("DNS sem endereços")
    for _, _, _, _, address in addresses:
        ip = ipaddress.ip_address(address[0])
        if (not ip.is_global or ip.is_multicast or ip.is_loopback or ip.is_link_local or ip.is_reserved or
                ip.is_unspecified or (isinstance(ip, ipaddress.IPv6Address) and
                    (ip.ipv4_mapped is not None or ip.sixtofour is not None or ip.teredo is not None))):
            raise ValueError("DNS contém endereço não autorizado")
    return addresses


class _MemorySocket:
    def __init__(self, raw: bytes) -> None:
        self.raw = raw

    def makefile(self, *_args, **_kwargs):
        return io.BytesIO(self.raw)


class PublicFetcher:
    """HTTP/1.1 HTTPS: une checagem de IP e conexão, sem proxies, cookies ou login."""
    def __init__(self, timeout=TIMEOUT, interval=REQUEST_INTERVAL) -> None:
        self.context = ssl.create_default_context()
        self.timeout = timeout
        self.interval = interval
        self.last_request = 0.0

    def _request(self, url: str) -> tuple[int, dict, bytes]:
        p = urlsplit(url)
        if time.monotonic() - self.last_request < self.interval:
            time.sleep(max(0, self.interval - (time.monotonic() - self.last_request)))
        self.last_request = time.monotonic()
        deadline = self.last_request + self.timeout
        addresses = approved_addresses(p.hostname)
        def remaining():
            value = deadline - time.monotonic()
            if value <= 0:
                raise TimeoutError("Tempo limite da coleta")
            return value
        request_target = p.path + ("?" + p.query if p.query else "")
        request = (f"GET {request_target} HTTP/1.1\r\nHost: {p.hostname}\r\n"
                   f"User-Agent: {UA}\r\nAccept: text/html, application/xml, text/xml, text/plain, */*;q=0.1\r\n"
                   "Accept-Encoding: identity\r\nConnection: close\r\n\r\n").encode("ascii")
        last_error: OSError | None = None
        for family, socktype, proto, _, sockaddr in addresses:
            try:
                with socket.socket(family, socktype, proto) as raw:
                    raw.settimeout(remaining())
                    raw.connect(sockaddr)
                    raw.settimeout(remaining())
                    with self.context.wrap_socket(raw, server_hostname=p.hostname) as client:
                        client.settimeout(remaining())
                        client.sendall(request)
                        out = bytearray()
                        while True:
                            client.settimeout(remaining())
                            part = client.recv(16384)
                            if not part:
                                break
                            out.extend(part)
                            if len(out) > MAX_WIRE:
                                raise ValueError("Resposta acima do limite de bytes")
                result = http.client.HTTPResponse(_MemorySocket(bytes(out)))
                result.begin()
                if result.headers.get("Content-Encoding", "identity").lower() not in ("", "identity"):
                    raise ValueError("Compressão não aceita pela coleta")
                declared_size = result.length
                data = result.read(MAX_BODY + 1)
                if declared_size is not None and len(data) < declared_size:
                    raise http.client.IncompleteRead(data, declared_size - len(data))
                if len(data) > MAX_BODY:
                    raise ValueError("Corpo acima do limite de bytes")
                return result.status, result.headers, data
            except OSError as e:
                last_error = e
                remaining()
        raise last_error or OSError("Não foi possível conectar")

    def get(self, url: str) -> tuple[int, dict, bytes, str]:
        start = canonical_url(url)
        host = urlsplit(start).hostname
        u = start
        for _ in range(3):
            status, headers, body = self._request(u)
            if status not in (301, 302, 303, 307, 308):
                return status, headers, body, u
            location = headers.get("Location")
            if not location:
                raise ValueError("Redirecionamento sem destino")
            next_ = canonical_url(urljoin(u, location))
            # Preserve a single public domain and the original resource scope.
            if urlsplit(next_).hostname != host:
                raise ValueError("Redirecionamento para outro host; informe a URL final diretamente")
            if urlsplit(next_).path != urlsplit(u).path:
                raise ValueError("Redirecionamento para outro caminho; informe a URL final diretamente")
            if urlsplit(next_).query != urlsplit(u).query:
                raise ValueError("Redirecionamento mudou os parâmetros; informe a URL final diretamente")
            if next_ == u:
                raise ValueError("Redirecionamento para a mesma URL")
            u = next_
        raise ValueError("Limite de redirecionamentos")


def _state(status: int) -> str:
    if status in (404, 410): return "absent"
    if status in (401, 403): return "blocked"
    if 200 <= status < 300: return "available"
    return "unknown"


def _decode(body: bytes, headers) -> str:
    get_charset = getattr(headers, "get_content_charset", None)
    charset = get_charset() if get_charset else None
    try:
        return body.decode(charset or "utf-8-sig", errors="replace")
    except LookupError:
        return body.decode("utf-8-sig", errors="replace")


def _resource(fetcher: PublicFetcher, url: str, kind: str) -> tuple[dict, str]:
    try:
        status, headers, body, final_url = fetcher.get(url)
        state = _state(status)
        value = _decode(body, headers) if state == "available" else ""
        if state == "available" and kind == "robots":
            if re.search(r"<\s*(?:!doctype|html|body|script)\b", value[:512], re.I):
                state = "invalid"
        if state == "available" and kind == "sitemap":
            # Detect format only. Do not expand XML entities or follow children.
            if not re.match(r"\s*(?:<\?xml[^?]{0,300}\?>\s*)?<(?:urlset|sitemapindex)\b", value, re.I):
                state = "invalid"
        return {"url": final_url, "state":state,"status":status, "detail":f"HTTP {status}; formato {state}."}, value
    except (OSError, ValueError, http.client.HTTPException) as e:
        return {"url":url,"state":"unknown","status":None,"detail":clean(str(e))}, ""


def collect(url: str, fetcher: PublicFetcher | None = None) -> dict:
    url = canonical_url(url)
    host = urlsplit(url).hostname
    origin = "https://" + host
    f = fetcher or PublicFetcher()
    now = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    robots, robots_text = _resource(f, origin + "/robots.txt", "robots")
    robot = RobotFileParser()
    if robots["state"] == "available":
        robot.parse(robots_text.splitlines())
        # urllib.robotparser omits some pattern forms. Fail closed rather than silently ignore them.
        for raw in robots_text.splitlines():
            if ":" not in raw or raw.lstrip().startswith("#"):
                continue
            key, value = raw.split(":", 1)
            token = value.split("#", 1)[0].strip()
            if key.strip().lower() in {"disallow", "allow"} and ("*" in token or token.endswith("$")):
                robots["state"] = "unknown"
                robots["detail"] = "Diretiva curinga não interpretada pelo parser local; coleta interrompida."
                break
    def allowed(target):
        return robots["state"] == "absent" or (robots["state"] == "available" and robot.can_fetch(UA, target))
    if not allowed(url):
        if robots["state"] == "available":
            robots["state"] = "blocked"
            robots["detail"] = "Diretiva aplicável em robots.txt impede a coleta da URL solicitada."
        report = analyze("", url, collected_at=now, mode="live", status=None, robots=robots)
        report["collection_error"] = "Coleta interrompida por política de robots.txt bloqueada, restritiva ou não confirmada."
        return report
    candidates = [origin + "/sitemap.xml"]
    if robots["state"] == "available":
        f.interval = max(getattr(f,"interval",REQUEST_INTERVAL), robot.crawl_delay(UA) or 0)
        if f.interval > 10:
            report = analyze("", url, collected_at=now, mode="live", status=None, robots=robots)
            report["collection_error"] = "A espera de robots.txt excede o limite desta coleta curta; não foi ignorada."
            return report
        candidates = (robot.site_maps() or [])[:4] + candidates
    sitemap = None
    for candidate in candidates:
        try:
            u = canonical_url(candidate)
        except ValueError:
            continue
        if (urlsplit(u).hostname == host and allowed(u)
                and urlsplit(u).path.lower().endswith(".xml")):
            sitemap, _ = _resource(f, u, "sitemap")
            break
    try:
        request_started = time.monotonic()
        status, headers, body, final = f.get(url)
        elapsed = round((time.monotonic() - request_started) * 1000)
        t = headers.get("Content-Type", "").split(";",1)[0].strip().lower()
        if t not in ("text/html","application/xhtml+xml") and 200 <= status < 300:
            report = analyze("", final, collected_at=now, mode="live", status=status, robots=robots, sitemap=sitemap)
            report["collection_error"] = f"Tipo de conteúdo não confirmado como HTML ({clean(t,70)})."
            return report
        report = analyze(_decode(body,headers), final, collected_at=now, mode="live", status=status, robots=robots, sitemap=sitemap)
        report["dimensions"]["technical"]["checks"].update({
            "response_body_bytes": len(body), "collection_elapsed_ms_including_wait": elapsed,
            "x_robots_tag": clean(headers.get("X-Robots-Tag", ""), 120),
        })
        return report
    except (OSError, ValueError, http.client.HTTPException) as e:
        report = analyze("", url, collected_at=now, mode="live", status=None, robots=robots, sitemap=sitemap)
        report["collection_error"] = clean(str(e))
        return report


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Auditoria passiva, reproduzível e local. Não mede rankings de terceiros.")
    ap.add_argument("urls", nargs="*", help="1–3 URLs HTTPS públicas explícitas (não indexa links).")
    ap.add_argument("--html", type=Path, help="Analisa uma captura HTML local com uma URL de origem.")
    ap.add_argument("--collected-at", help="Data/hora ISO da captura local, se conhecida.")
    ap.add_argument("--output", "-o", type=Path, help="Escreve relatório JSON no caminho indicado.")
    args = ap.parse_args(argv)
    if not (1 <= len(args.urls) <= 3) or (args.html and len(args.urls) != 1):
        ap.error("forneça 1–3 URLs, ou somente uma com --html")
    try:
        urls = [canonical_url(x, offline=bool(args.html)) for x in args.urls]
        if len({urlsplit(x).hostname for x in urls}) != len(urls):
            ap.error("forneça somente uma URL para cada domínio")
        if args.html:
            if args.html.stat().st_size > MAX_BODY:
                ap.error("captura HTML acima do limite")
            if args.collected_at:
                d = dt.datetime.fromisoformat(args.collected_at)
                if d.tzinfo is None:
                    ap.error("--collected-at requer fuso horário")
            records = [analyze(args.html.read_text(encoding="utf-8-sig"), urls[0],
                               collected_at=args.collected_at or "não informada", mode="local-html")]
        else:
            f = PublicFetcher()
            records = [collect(u, f) for u in urls]
        body = json.dumps({"schema_version":"1.0","reports":records}, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
        if args.output:
            args.output.write_text(body, encoding="utf-8")
        else:
            print(body, end="")
    except (ValueError, OSError) as e:
        ap.error(str(e))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
