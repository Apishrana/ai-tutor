import json

import httpx
import pymupdf
import pytest
from fastapi.testclient import TestClient

import main

client = TestClient(main.app)
sample = (main.ROOT / "Sound.pdf").read_bytes()


@pytest.fixture(scope="module")
def topic(tmp_path_factory):
    old = main.DATA, main.KEY
    main.DATA = tmp_path_factory.mktemp("topics")
    main.KEY = ""
    res = client.post("/upload", files={"file": ("Sound.pdf", sample)})
    assert res.status_code == 200 and res.json()["pages"] == 14
    yield res.json()["topicId"]
    main.DATA, main.KEY = old


@pytest.mark.parametrize("case", json.loads((main.ROOT / "golden.json").read_text()))
def test_preview(topic, case):
    result = client.post("/chat", json={"topicId": topic, "question": case["q"]}).json()
    assert result["grounded"] == (not case.get("expect_refusal"))
    assert (result["image"] or {}).get("id") == case["expect_image"]


def test_web(topic):
    assert client.get("/").status_code == 200
    assert "What’s your question" in client.post("/study", data={"sample":"sound"}).text
    assert "What’s your question" in client.post("/study", files={"file": ("a.pdf",sample)}).text
    page = client.post("/ask", data=dict(topicId=topic, question="How does an echo form?"))
    assert "Chapter excerpt" in page.text and "PDF page" in page.text
    gallery = client.get("/images/" + topic).json()
    assert len(gallery) == 6
    for image in gallery:
        assert client.get(image["url"]).headers["content-type"].startswith("image/")


def test_errors(topic):
    for name, raw, code in [("x.txt", sample, 400), ("x.pdf", b"bad", 400),
                            ("bad.pdf", b"%PDF-wrong", 400), ("x.pdf", b"x"*21000000, 413)]:
        assert client.post("/upload", files={"file": (name, raw)}).status_code == code
    doc = pymupdf.open()
    doc.new_page()
    assert client.post("/upload", files={"file": ("scan.pdf", doc.tobytes())}).status_code == 422
    for q in ["   ", "a"*501]:
        assert client.post("/chat", json=dict(topicId=topic, question=q)).status_code == 422
    assert client.get("/images/"+"0"*32).status_code == 404
    assert client.post("/chat", json=dict(topicId="../", question="test")).status_code == 400


def test_groq(topic, monkeypatch):
    monkeypatch.setattr(main, "KEY", "test-only")
    def fake(url, **kw):
        assert url.startswith("https://api.groq.com/")
        context = json.loads(kw["json"]["messages"][1]["content"])
        assert len(context["excerpts"]) in (4, 5) and "echo" in context["excerpts"][0]["text"].lower()
        content = json.dumps(dict(answer="An echo is reflected sound.", sources=[1]))
        return httpx.Response(200, request=httpx.Request("POST", url),
                              json={"choices":[{"message":{"content":content}}]})
    monkeypatch.setattr(main.httpx, "post", fake)
    data = dict(topicId=topic, question="What is an echo?")
    result = client.post("/chat", json=data).json()
    assert result["mode"] == "groq" and result["sources"][0]["page"] == 8
    assert result["image"]["id"] == "img_006"
    monkeypatch.setattr(main.httpx, "post", lambda *a, **k: httpx.Response(429))
    assert client.post("/chat", json=data).status_code == 429
    monkeypatch.setattr(main, "generate", lambda *a: ("", []))
    assert not client.post("/chat", json=data).json()["grounded"]


def test_separate_chapter(topic):
    doc = pymupdf.open()
    doc.new_page().insert_text((30, 50), "Plants use sunlight for photosynthesis.")
    other = client.post("/upload", files={"file": ("plants.pdf", doc.tobytes())}).json()
    assert other["topicId"] != topic
    assert client.get("/images/" + other["topicId"]).json() == []
    result = client.post("/chat", json=dict(topicId=other["topicId"],
                         question="How do plants use sunlight?")).json()
    assert "photosynthesis" in result["answer"] and result["image"] is None


def test_diagram_citation(topic, monkeypatch):
    monkeypatch.setattr(main, "KEY", "test-only")
    def reply(question, excerpts):
        caption = excerpts[-1]
        assert caption["diagram"] == "Musical Instruments: What Vibrates"
        return caption["text"], [caption]
    monkeypatch.setattr(main, "generate", reply)
    page = client.post("/ask", data=dict(topicId=topic, question="Which part of a sitar or drum vibrates?"))
    assert "Diagram · Musical Instruments" in page.text
    assert "MusicalInstrumentsVibrationChart.png" in page.text and "PDF page None" not in page.text
