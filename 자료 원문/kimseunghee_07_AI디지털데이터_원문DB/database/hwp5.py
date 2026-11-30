# -*- coding: utf-8 -*-
"""HWP 5(OLE 복합 문서) 본문 글자 추출 — 외부 패키지 없이. 원문 대조(validate_package.py·build_dataset.py)에서 씀."""
import struct
import zlib


def _cfb_streams(data):
    assert data[:8] == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1", "OLE 파일 아님"
    ssz = 1 << struct.unpack_from("<H", data, 30)[0]
    msz = 1 << struct.unpack_from("<H", data, 32)[0]
    nfat, dir_start, _, mini_cutoff, minifat_start, nminifat, difat_start, ndifat = struct.unpack_from("<IIIIIIII", data, 44)
    sec = lambda n: data[512 + n * ssz: 512 + (n + 1) * ssz]
    difat = list(struct.unpack_from("<109I", data, 76))
    nxt = difat_start
    while nxt < 0xFFFFFFFC and ndifat:
        blk = struct.unpack("<%dI" % (ssz // 4), sec(nxt))
        difat += blk[:-1]
        nxt = blk[-1]
        ndifat -= 1
    fat = []
    for s in difat[:nfat]:
        if s < 0xFFFFFFFC:
            fat += struct.unpack("<%dI" % (ssz // 4), sec(s))

    def chain(start, table):
        out = []
        while start < 0xFFFFFFFC and len(out) < 1000000:
            out.append(start)
            start = table[start]
        return out

    dirdata = b"".join(sec(s) for s in chain(dir_start, fat))
    entries = []
    for i in range(0, len(dirdata), 128):
        e = dirdata[i:i + 128]
        nlen = struct.unpack_from("<H", e, 64)[0]
        if nlen < 2:
            entries.append(None)
            continue
        name = e[:nlen - 2].decode("utf-16-le", "replace")
        typ = e[66]
        left, right, child = struct.unpack_from("<III", e, 68)
        start, size = struct.unpack_from("<IQ", e, 116)
        entries.append(dict(name=name, typ=typ, left=left, right=right, child=child, start=start, size=size & 0xFFFFFFFF))
    root = entries[0]
    ministream = b"".join(sec(s) for s in chain(root["start"], fat))[:root["size"]]
    minifat = []
    for s in chain(minifat_start, fat):
        minifat += struct.unpack("<%dI" % (ssz // 4), sec(s))

    def read(e):
        if e["size"] < mini_cutoff:
            return b"".join(ministream[s * msz:(s + 1) * msz] for s in chain(e["start"], minifat))[:e["size"]]
        return b"".join(sec(s) for s in chain(e["start"], fat))[:e["size"]]

    out = {}

    def walk(idx, prefix):
        if idx >= len(entries) or idx == 0xFFFFFFFF or entries[idx] is None:
            return
        e = entries[idx]
        walk(e["left"], prefix)
        path = prefix + e["name"]
        if e["typ"] == 2:
            out[path] = read(e)
        elif e["typ"] == 1:
            walk(e["child"], path + "/")
        walk(e["right"], prefix)

    walk(root["child"], "")
    return out


def hwp_text(path):
    st = _cfb_streams(open(path, "rb").read())
    compressed = bool(struct.unpack_from("<I", st["FileHeader"], 36)[0] & 1)
    parts = []
    for name in sorted(n for n in st if n.startswith("BodyText/Section")):
        raw = st[name]
        if compressed:
            raw = zlib.decompress(raw, -15)
        i = 0
        while i + 4 <= len(raw):
            h = struct.unpack_from("<I", raw, i)[0]
            tag, size = h & 0x3FF, h >> 20
            i += 4
            if size == 0xFFF:
                size = struct.unpack_from("<I", raw, i)[0]
                i += 4
            if tag == 67:  # HWPTAG_PARA_TEXT
                buf = raw[i:i + size]
                chars, j = [], 0
                while j + 2 <= len(buf):
                    c = struct.unpack_from("<H", buf, j)[0]
                    if c in (1, 2, 3, 11, 12, 14, 15, 16, 17, 18, 21, 22, 23, 4, 5, 6, 7, 8, 9, 19, 20):
                        j += 16  # 확장·인라인 제어 문자(8 WCHAR)
                        continue
                    if c >= 32:
                        chars.append(chr(c))
                    elif c in (10, 13):
                        chars.append("\n")
                    j += 2
                parts.append("".join(chars))
            i += size
    return "\n".join(parts)

