import json
from tg_harness import telegram


def test_chunks_split_long_text_and_never_return_empty():
    assert telegram.chunks("a" * 8001) == ["a" * 4000, "a" * 4000, "a"]
    assert telegram.chunks("") == ["(empty)"]


def test_send_photo_uploads_multipart_body(monkeypatch, tmp_path):
    image = tmp_path / "pic.png"
    image.write_bytes(b"PNGDATA")
    captured = {}
    class FakeResponse:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self): return json.dumps({"result": {"message_id": 1}}).encode()
    def fake_urlopen(request, timeout=None):
        captured["request"] = request
        return FakeResponse()
    monkeypatch.setattr(telegram.urllib.request, "urlopen", fake_urlopen)
    result = telegram.send_photo(1, str(image), "подпись")
    assert result == {"message_id": 1}
    body = captured["request"].data
    assert b"PNGDATA" in body and b'name="chat_id"' in body and "подпись".encode() in body


def test_typing_sends_status_immediately(sent):
    with telegram.typing(1):
        pass
    assert sent == [("sendChatAction", {"chat_id": 1, "action": "typing"})]
