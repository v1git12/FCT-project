import json
import threading
import urllib.error
import urllib.parse
import urllib.request
from http.server import HTTPServer
from pathlib import Path

import pytest

from amie.step1_ingestion.__main__ import main as m1
from amie.step2_chunking.__main__ import main as m2
from amie.step3_tokenization.__main__ import main as m3
from amie.step4_embedding.__main__ import main as m4
from amie.step5_indexing.__main__ import load_index
from amie.step6_hybrid import HybridEngine
from amie.webapp.__main__ import make_handler


@pytest.fixture(scope="module")
def base(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("web")
    sample = Path(__file__).parents[2] / "data" / "sample"
    d, c, t, e = (tmp / f"{n}.jsonl" for n in "dcte")
    m1([str(sample), "--out", str(d), "--quarantine", str(tmp / "q")])
    m2(["--in", str(d), "--out", str(c)])
    m3(["--in", str(c), "--out", str(t)])
    m4(["--in", str(t), "--out", str(e)])
    srv = HTTPServer(("127.0.0.1", 0), make_handler(HybridEngine.from_index(load_index(e))))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}"
    srv.shutdown()


def get(url):
    try:
        with urllib.request.urlopen(url) as r:
            return r.status, r.headers, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers, e.read()


def test_page_served_with_security_headers(base):
    status, headers, body = get(base + "/")
    assert status == 200 and b"AMIE" in body
    assert "default-src 'none'" in headers["Content-Security-Policy"]
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert b"innerHTML" not in body  # results are inserted as text only


def test_screen_api_returns_candidate(base):
    q = urllib.parse.quote("Ivan Petroff Testov")
    status, _, body = get(f"{base}/api/screen?q={q}")
    data = json.loads(body)
    assert status == 200 and data["hits"][0]["entity"] == "Ivan Petrov Testov"
    assert data["hits"][0]["disposition"] == "REVIEW_REQUIRED"


@pytest.mark.parametrize(
    "path", ["/api/screen", "/api/screen?q=" + "x" * 201, "/api/screen?q=a&threshold=abc",
             "/api/screen?q=a&threshold=2"]
)
def test_bad_requests_rejected(base, path):
    assert get(base + path)[0] == 400


def test_unknown_path_404(base):
    assert get(base + "/nope")[0] == 404
