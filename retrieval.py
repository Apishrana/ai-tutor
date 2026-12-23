import json
import re
from pathlib import Path
from threading import Lock

import numpy as np
import onnxruntime as ort
import pymupdf
from fastapi import HTTPException
from tokenizers import Tokenizer

ROOT = Path(__file__).resolve().parent
pdf_lock = Lock()  # PyMuPDF must not run concurrently in multiple threads.
settings = json.loads((ROOT / "model/tokenizer.json").read_text())
settings["truncation"]["max_length"] = 256
settings["padding"]["strategy"] = "BatchLongest"
tokenizer = Tokenizer.from_str(json.dumps(settings)).compile()
options = ort.SessionOptions()
options.intra_op_num_threads = 3
encoder = ort.InferenceSession(str(ROOT / "model/model_quantized.onnx"), options,
                               providers=["CPUExecutionProvider"])


def embed(texts):
    batches = []
    for start in range(0, len(texts), 16):
        tokens = tokenizer.encode_batch(texts[start:start+16])
        ids = np.array([t.ids for t in tokens], dtype=np.int64)
        mask = np.array([t.attention_mask for t in tokens], dtype=np.int64)
        hidden = encoder.run(None, {"input_ids": ids, "attention_mask": mask,
                                   "token_type_ids": np.zeros_like(ids)})[0]
        pooled = (hidden * mask[..., None]).sum(axis=1)
        batches.append(pooled / np.maximum(np.linalg.norm(pooled, axis=1, keepdims=True), 1e-9))
    return np.vstack(batches).astype("float32")


images = json.loads((ROOT / "images.json").read_text())
for image in images:
    image["url"] = "/static/" + image["filename"]
image_vectors = embed([f"{i['title']} {i['description']} {' '.join(i['keywords'])}" for i in images])


def extract(raw):
    if len(raw) > 20 * 1024**2:
        raise HTTPException(413, "Choose a PDF under 20 MB.")
    if not raw.startswith(b"%PDF-"):
        raise HTTPException(400, "Choose a valid PDF.")
    chunks = []
    with pdf_lock:
        try:
            with pymupdf.open(stream=raw, filetype="pdf") as doc:
                if doc.needs_pass:
                    raise HTTPException(422, "Unlock the PDF before uploading.")
                pages = len(doc)
                if pages > 100:
                    raise HTTPException(413, "Choose a chapter of up to 100 pages.")
                for number, page in enumerate(doc, 1):
                    blocks = [b for b in page.get_text("blocks") if b[6] == 0]
                    mid = page.rect.width / 2
                    left = [b for b in blocks if b[2] <= mid+10]
                    right = [b for b in blocks if b[0] >= mid-10]
                    columns = len(left) >= 3 and len(right) >= 3
                    blocks.sort(key=lambda b: (columns and b[0] >= mid-10, b[1], b[0]))
                    lines = []
                    for block in blocks:
                        for line in block[4].splitlines():
                            line = line.strip()
                            if line and not re.fullmatch(r"(?i:reprint.*|science|sound|ound|c hapter|\d{1,3})", line):
                                if not lines or lines[-1] != line:
                                    lines.append(line)
                    words = " ".join(lines).split()
                    for start in range(0, len(words), 108):
                        chunks.append(dict(page=number, text=" ".join(words[start:start+140])))
                        if len(chunks) > 800:
                            raise HTTPException(413, "Too much text. Upload a shorter chapter.")
                        if start + 140 >= len(words):
                            break
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(400, "Cannot read this PDF. Try another copy.") from exc
    if not chunks:
        raise HTTPException(422, "No selectable text found. Run OCR on scanned pages first.")
    return pages, chunks


def diagram(question, answer, query_vector, evidence):
    # Require a distinctive term as well as vector similarity.
    scores = image_vectors @ (0.65 * query_vector + 0.35 * embed([answer])[0])
    matches = []
    direct = max(image_vectors @ query_vector)
    for item, score in zip(images, scores):
        terms = [k for k in item["keywords"] if k not in {"vibration", "sound waves", "pressure"}]
        pattern = r"\b(?:" + "|".join(map(re.escape, terms)) + r")s?\b"
        in_question = re.search(pattern, question, re.I)
        if direct > 0.45 and not in_question:
            continue
        if (in_question or re.search(pattern, evidence, re.I)) and re.search(pattern, question+" "+answer, re.I):
            bonus = 0.15 if in_question else 0
            if score >= 0.34:
                matches.append((score + bonus, item))
    return max(matches, key=lambda pair: pair[0])[1] if matches else None
