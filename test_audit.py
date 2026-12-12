import json
import socket
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import audit


URL = "https://aurora.example/"
STAMP = "2026-12-12T12:00:00Z"
DOC = """<!doctype html><html lang="pt-BR"><head><title>Aurora &amp; dados</title>
<meta name="description" content="Serviço de dados para varejo.">
<meta property="og:title" content="Aurora"><meta name="robots" content="noindex,follow">
<link rel="canonical" href="https://aurora.example/">
<script type="application/ld+json">{"@graph":[{"@type":["Organization","WebSite"]}]}</script>
</head><body><h1>Dados para varejo</h1><h2>Resultados</h2>
<p>Atendemos empresas de varejo e temos casos publicados.</p>
<a href="/contato">Fale conosco</a><a href="https://fundacao.example/">Referência</a>
<a href="#inicio">Início</a><a href="javascript:bad()">Outro</a>
<img src="hero.png" alt=""><img src="product.png">
</body></html>"""


def run(html=DOC, **kwargs):
    return audit.analyze(html, URL, collected_at=STAMP, **kwargs)


class Fixtures(unittest.TestCase):
    def test_extracts_and_attributes(self):
        r = run()
        self.assertEqual(STAMP, r["collected_at"])
        self.assertEqual({"seo","content","accessibility","technical","visibility"}, set(r["dimensions"]))
        seo = r["dimensions"]["seo"]["checks"]
        self.assertEqual(["Aurora & dados"], seo["title"])
        self.assertEqual(["Serviço de dados para varejo."], seo["description"])
        self.assertEqual(["Organization","WebSite"], seo["json_ld_types"])
        self.assertEqual(["og:title"], seo["open_graph"])
        self.assertEqual([{"level":1,"text":"Dados para varejo"},{"level":2,"text":"Resultados"}], seo["headings"])
        self.assertEqual([URL], seo["canonical"])
        c = r["dimensions"]["content"]["checks"]
        self.assertEqual(["Fale conosco"],c["ctas"])
        self.assertEqual({"internal":1,"external":1,"anchor":1,"other_or_invalid":1},c["links"])
        a = r["dimensions"]["accessibility"]["checks"]
        self.assertEqual((2,1,"pt-BR"),(a["images"],a["images_missing_alt"],a["html_lang"]))
        nos = next(f for f in r["findings"] if f["id"] == "meta-noindex")
        self.assertEqual(("observed",URL),(nos["classification"],nos["url"]))
        self.assertEqual({"unverified"},set(r["visibility"]["direct"].values()))

    def test_static_injection_does_not_become_outage_or_evidence(self):
        raw = DOC.replace("</body>", """<!--<h1>Fake heading</h1>-->
        <script>document.body.innerHTML='<h1>Inject</h1>'; fetch('evil')</script>
        <template><h1>Hidden title</h1><a href="/pay">Compre</a><img src="a.png"></template>
        <div hidden><h1>Oculto</h1><a href="/">Agende</a><img src="b.png"></div>
        <iframe src="https://evil.example"></iframe>
        <script type="application/ld+json">{not valid}</script>
        </body>""")
        a,b=run(),run(raw)
        self.assertEqual(a["dimensions"]["accessibility"],b["dimensions"]["accessibility"])
        self.assertEqual(a["dimensions"]["content"],b["dimensions"]["content"])
        self.assertEqual(1,b["dimensions"]["seo"]["checks"]["json_ld_invalid"])
        self.assertNotIn("Ignore",json.dumps(b))
        self.assertTrue(any(f["id"] == "json-ld-invalid" for f in b["findings"]))

    def test_on_outage_do_not_invent_absence(self):
        for status, html in [(None,""),(503,DOC),(200,""),(200,"a"*(audit.MAX_BODY+1))]:
            r=run(html,status=status)
            self.assertEqual("unverified",r["dimensions"]["seo"]["status"])
            self.assertNotIn("title-count",{f["id"] for f in r["findings"]})
            self.assertIn("page-unavailable",{f["id"] for f in r["findings"]})

    def test_excess_nesting_fails_safely(self):
        r=run("<div>"*1000 + "<h1>deep</h1>")
        self.assertEqual("unverified",r["dimensions"]["seo"]["status"])
        self.assertIn("parse-error",{f["id"] for f in r["findings"]})

    def test_identical_fixtures_are_reproducible(self):
        self.assertEqual(run(),run())


class FakeFetcher:
    def __init__(self, mapping):
        self.interval = 0
        self.mapping = mapping
        self.requested = []

    def get(self, url):
        self.requested.append(url)
        row = self.mapping[url]
        if isinstance(row, Exception):
            raise row
        status, kind, body = row
        return status, {"Content-Type":kind}, body.encode(), url


class NetworkRules(unittest.TestCase):
    def setUp(self):
        self.url="https://public-demo.org/"
        self.robot=self.url+"robots.txt"
        self.xml=self.url+"sitemap.xml"

    def test_block_unsafe_literal_and_reserved_urls(self):
        for url in ("http://public-demo.org/","https://127.0.0.1/","https://[::1]/",
                    "https://172.16.1.1/","https://localhost/","https://company.internal/",
                    "https://company.example/","https://u:p@public-demo.org/","https://public-demo.org:444/",
                    "https://public-demo.org/a#b","https://public-demo.org/?token=example","https://public-demo.org/a\r\nb",
                    "https://public-demo.org/a\\b"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                audit.canonical_url(url)
        self.assertEqual(URL,audit.canonical_url(URL,offline=True))

    def test_dns_rejects_mixed_private_and_public(self):
        answer=[(socket.AF_INET,socket.SOCK_STREAM,6,"",("8.8.8.8",443)),
                (socket.AF_INET,socket.SOCK_STREAM,6,"",("10.0.0.1",443))]
        with patch("audit.socket.getaddrinfo",return_value=answer),self.assertRaises(ValueError):
            audit.approved_addresses("public-demo.org")

    def test_redirect_rejects_other_host_even_when_public(self):
        f=audit.PublicFetcher(interval=0)
        with patch.object(f,"_request",return_value=(302,{"Location":"https://unrelated.org/"},b"")) as req:
            with self.assertRaisesRegex(ValueError,"outro host"):
                f.get(self.url)
        self.assertEqual(1,req.call_count)

    def test_robots_denied_unknown_and_wildcard_stop_before_homepage(self):
        for entry in [(403,"text/plain","forbidden"),OSError("timeout"),
                      (200,"text/plain","User-agent: *\nDisallow: /\n"),
                      (200,"text/plain","User-agent: *\nDisallow: /*.html$\n")]:
            f=FakeFetcher({self.robot:entry})
            r=audit.collect(self.url,f)
            self.assertEqual([self.robot],f.requested)
            self.assertIsNone(r["status"])
            self.assertIn("collection_error",r)

    def test_robots_absent_and_parseable_sitemap_do_not_crawl_children(self):
        f=FakeFetcher({self.robot:(404,"text/plain","not found"),
                       self.xml:(200,"application/xml","<urlset><url><loc>https://other.org/a</loc></url></urlset>"),
                       self.url:(200,"text/html",DOC)})
        r=audit.collect(self.url,f)
        self.assertEqual([self.robot,self.xml,self.url],f.requested)
        self.assertEqual(("absent","available",200,"live"),(r["robots"]["state"],r["sitemap"]["state"],r["status"],r["mode"]))

    def test_reject_non_html_response(self):
        f=FakeFetcher({self.robot:(404,"text/plain","not found"),
                       self.xml:(404,"text/plain","not found"),
                       self.url:(200,"application/json",'{"hello":"world"}')})
        r=audit.collect(self.url,f)
        self.assertEqual("unverified",r["dimensions"]["seo"]["status"])
        self.assertIn("collection_error",r)

    def test_ignores_external_sitemap_and_handles_timeout(self):
        f=FakeFetcher({self.robot:(200,"text/plain","User-agent: *\nAllow: /\nSitemap: https://other.org/sitemap.xml"),
                       self.xml:(404,"text/plain","not found"),
                       self.url:TimeoutError("tempo limite")})
        r=audit.collect(self.url,f)
        self.assertEqual([self.robot,self.xml,self.url],f.requested)
        self.assertIn("tempo limite",r["collection_error"])

    def test_local_cli_outputs_json_no_network(self):
        with tempfile.TemporaryDirectory() as td, patch("audit.PublicFetcher") as fetch:
            source=Path(td)/"page.html"
            path=Path(td)/"report.json"
            source.write_text(DOC,encoding="utf8")
            result=audit.main([URL,"--html",str(source),"--collected-at",STAMP,"--output",str(path)])
            self.assertEqual(0,result)
            fetch.assert_not_called()
            report=json.loads(path.read_text(encoding="utf8"))["reports"][0]
            self.assertEqual((STAMP,URL,"local-html"),(report["collected_at"],report["url"],report["mode"]))


if __name__ == "__main__":
    unittest.main()
