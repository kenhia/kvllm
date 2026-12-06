"""interview.longctx — endpoint fallbacks for servers that are not vLLM (no GPU, no network).

Edge0's edge0-infer/strata server (sprint 29) has no vLLM `/tokenize` and reports its window
as `meta.n_ctx` on /v1/models; it does serve Anthropic's `/v1/messages/count_tokens`.
"""

from __future__ import annotations

import io
import json
import urllib.error

import interview.longctx as lc


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _fake(routes: dict):
    """urlopen stand-in: routes maps a URL suffix to a JSON body or an HTTP status int."""
    calls: list[tuple[str, dict | None]] = []

    def urlopen(req, timeout=None):
        url = req if isinstance(req, str) else req.full_url
        body = (
            None if isinstance(req, str) or req.data is None else json.loads(req.data)
        )
        calls.append((url, body))
        for suffix, out in routes.items():
            if url.endswith(suffix):
                if isinstance(out, int):
                    raise urllib.error.HTTPError(url, out, "nope", {}, None)
                return _Resp(json.dumps(out).encode())
        raise AssertionError(f"unrouted {url}")

    return urlopen, calls


def test_tokenize_uses_vllm_endpoint_when_present(monkeypatch):
    urlopen, calls = _fake({"/tokenize": {"count": 42}})
    monkeypatch.setattr(lc.urllib.request, "urlopen", urlopen)
    assert lc.tokenize("http://h:8000/v1", "m", "hello") == 42
    assert calls[0][0] == "http://h:8000/tokenize"


def test_tokenize_falls_back_to_anthropic_count_tokens(monkeypatch):
    urlopen, calls = _fake(
        {"/tokenize": 404, "/v1/messages/count_tokens": {"input_tokens": 17}}
    )
    monkeypatch.setattr(lc.urllib.request, "urlopen", urlopen)
    assert lc.tokenize("http://h:8000/v1", "m", "hello") == 17
    url, body = calls[-1]
    assert url == "http://h:8000/v1/messages/count_tokens"
    assert body["model"] == "m" and body["messages"] == [
        {"role": "user", "content": "hello"}
    ]


def test_served_max_len_reads_vllm_field(monkeypatch):
    urlopen, _ = _fake({"/models": {"data": [{"id": "m", "max_model_len": 65536}]}})
    monkeypatch.setattr(lc.urllib.request, "urlopen", urlopen)
    assert lc.served_max_len("http://h:8000/v1", "m") == 65536


def test_served_max_len_reads_strata_n_ctx(monkeypatch):
    urlopen, _ = _fake({"/models": {"data": [{"id": "m", "meta": {"n_ctx": 131072}}]}})
    monkeypatch.setattr(lc.urllib.request, "urlopen", urlopen)
    assert lc.served_max_len("http://h:8000/v1", "m") == 131072


def test_served_max_len_reads_edge0_infer_context_length(monkeypatch):
    urlopen, _ = _fake({"/models": {"data": [{"id": "m", "context_length": 131072}]}})
    monkeypatch.setattr(lc.urllib.request, "urlopen", urlopen)
    assert lc.served_max_len("http://h:8000/v1", "m") == 131072
