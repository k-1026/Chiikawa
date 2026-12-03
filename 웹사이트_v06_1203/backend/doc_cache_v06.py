"""만든 문서(PDF·Word·한글)를 내용 지문으로 기억해 같은 문서를 다시 변환하지 않는다.

무료 서버에서는 PDF 한 번 만드는 데 1분 넘게 걸린다. 지문은 문서 내용 전체와 변환 코드로 만들기 때문에
기획안·굿즈·양식이 조금이라도 바뀌면 새로 만든다. 서버가 다시 켜지면 비워진다(브라우저 저장본은 남는다)."""
import hashlib
import json
import threading
from collections import OrderedDict
from pathlib import Path


def _code_version():
    h = hashlib.sha256()
    for name in ('plan_export_v06.py', 'plan_form_v06.py'):
        h.update((Path(__file__).resolve().parent / name).read_bytes())
    return h.hexdigest()


CODE_VERSION = _code_version()


def doc_key(model, fmt):
    text = json.dumps(model, ensure_ascii=False, sort_keys=True, separators=(',', ':'), default=str)
    return hashlib.sha256('\n'.join((CODE_VERSION, fmt, text)).encode('utf-8')).hexdigest()


class DocCache:
    def __init__(self, max_bytes=24 * 1024 * 1024):
        self.max_bytes = max_bytes
        self._items = OrderedDict()
        self._guard = threading.Lock()
        self._making = {}   # 형식별 잠금: 같은 문서를 두 번 만들거나 PDF 변환이 겹치지 않게 한다

    def get(self, key):
        with self._guard:
            data = self._items.get(key)
            if data is not None:
                self._items.move_to_end(key)
            return data

    def _put(self, key, data):
        with self._guard:
            self._items[key] = data
            self._items.move_to_end(key)
            while sum(map(len, self._items.values())) > self.max_bytes:
                self._items.popitem(last=False)

    def get_or_make(self, key, fmt, make):
        data = self.get(key)
        if data is not None:
            return data
        with self._guard:
            lock = self._making.setdefault(fmt, threading.Lock())
        with lock:
            data = self.get(key)   # 기다리는 동안 다른 요청이 만들었을 수 있다
            if data is None:
                data = make()
                self._put(key, data)
            return data


CACHE = DocCache()
