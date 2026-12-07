"""Update the verified 28-page PDF without reprinting the older HTML export.

The immutable Git PDF is the layout template. Only named text regions and the
requested POINT box bounds change; screenshots, links and page order stay intact.
See docs/PDF_REFRESH.md for the source, dependencies and verification steps.
"""
from __future__ import annotations

import argparse
import hashlib
import re
import subprocess
from pathlib import Path

import pymupdf as fitz

BASE_COMMIT = "5fc6b032ba27c45895b4769a681b4907dc04a00b"
BASE_SHA256 = "563094b81cb58821bc7537c9af371a708c5ca73faf926cf586d526463c237d50"
SLOGAN = "화면에서 서버까지, 서비스의 흐름을 설계합니다."
INK, CORAL, MUTED = 0x2A2723, 0xEC7E7C, 0x5B564E
GREEN, CREAM = 0x3E9C6B, 0xF4F0E4


def rgb(value: int) -> tuple[float, float, float]:
    return tuple(((value >> shift) & 255) / 255 for shift in (16, 8, 0))


def lines(page):
    return [line for block in page.get_text("dict")["blocks"]
            for line in block.get("lines", [])]


def line_text(line):
    return "".join(span["text"] for span in line["spans"])


def erase(page, rect):
    # Transparent redactions remove text while preserving the original backdrop.
    page.add_redact_annot(fitz.Rect(rect), fill=False, cross_out=False)


def erase_matching(page, fragment):
    matches = [line for line in lines(page) if fragment in line_text(line)]
    if len(matches) != 1:
        raise ValueError(f"Expected one text line on page {page.number + 1}: {fragment!r}")
    erase(page, matches[0]["bbox"])
    return matches[0]


def apply_erasure(page):
    page.apply_redactions(images=0, graphics=0, text=0)


def source_chars(page, fragment):
    for block in page.get_text("rawdict")["blocks"]:
        for line in block.get("lines", []):
            chars = [dict(char, font=span["font"], size=span["size"], color=span["color"])
                     for span in line["spans"] for char in span["chars"]]
            if fragment in "".join(char["c"] for char in chars):
                return chars
    raise ValueError(f"Original text not found on page {page.number + 1}: {fragment}")


def original_font_data(doc, font_xref):
    """Read the original Type3 encoding; reuse its glyphs without substituting fonts."""
    unicode_ref = int(doc.xref_get_key(font_xref, "ToUnicode")[1].split()[0])
    cmap = doc.xref_stream(unicode_ref).decode("ascii")
    codes = {}
    for block in re.findall(r"beginbfchar(.*?)endbfchar", cmap, re.S):
        for source, target in re.findall(r"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", block):
            codes[bytes.fromhex(target).decode("utf-16-be")] = source
    for block in re.findall(r"beginbfrange(.*?)endbfrange", cmap, re.S):
        for first, last, target in re.findall(r"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", block):
            for code in range(int(first, 16), int(last, 16) + 1):
                codes[chr(int(target, 16) + code - int(first, 16))] = f"{code:0{len(first)}X}"
    widths = [float(n) for n in re.findall(r"[-+]?\d*\.?\d+", doc.xref_get_key(font_xref, "Widths")[1])]
    matrix = [float(n) for n in re.findall(r"[-+]?\d*\.?\d+", doc.xref_get_key(font_xref, "FontMatrix")[1])]
    first = int(doc.xref_get_key(font_xref, "FirstChar")[1])
    return codes, widths, matrix[0], first


def write_original_chars(page, chars, dx=0, dy=0):
    """Place selectable original glyphs using the page's existing font resources."""
    doc = page.parent
    resources = {font[0]: font[4] for font in page.get_fonts(full=True)}
    encodings = {}
    commands = ["q", "BT"]
    for char in chars:
        if char["c"].isspace():
            continue  # Absolute glyph positions already preserve every space.
        xref = int(re.fullmatch(r"Type3 \((\d+) 0 R\)", char["font"]).group(1))
        if xref not in resources:
            # Redaction drops font resources used only by the removed word.
            # Reattach the original object rather than replacing its glyphs.
            name = f"Original{xref}"
            kind, value = doc.xref_get_key(page.xref, "Resources")
            resource_xref = int(value.split()[0]) if kind == "xref" else page.xref
            font_path = "Font" if kind == "xref" else "Resources/Font"
            font_kind, font_value = doc.xref_get_key(resource_xref, font_path)
            if font_kind == "xref":
                doc.xref_set_key(int(font_value.split()[0]), name, f"{xref} 0 R")
            else:
                doc.xref_set_key(resource_xref, font_path + "/" + name, f"{xref} 0 R")
            resources[xref] = name
        if xref not in encodings:
            encodings[xref] = original_font_data(doc, xref)
        codes = encodings[xref][0]
        r, g, b = rgb(char["color"])
        x, y = char["origin"]
        commands.append(f"{r:.8f} {g:.8f} {b:.8f} rg /{resources[xref]} {char['size']:.8f} Tf "
                        f"1 0 0 1 {x + dx:.8f} {page.rect.height - y - dy:.8f} Tm <{codes[char['c']]}> Tj")
    commands.extend(["ET", "Q"])
    page.wrap_contents()
    stream = doc.get_new_xref()
    doc.update_object(stream, "<<>>")
    doc.update_stream(stream, "\n".join(commands).encode("ascii"))
    contents = page.get_contents() + [stream]
    doc.xref_set_key(page.xref, "Contents", "[" + " ".join(f"{ref} 0 R" for ref in contents) + "]")


def write_original_text(page, text, x, y, samples):
    styles = {char["c"]: char for char in samples}
    result = []
    encodings = {}
    for letter in text:
        char = dict(styles[letter], c=letter, origin=(x, y))
        result.append(char)
        xref = int(re.fullmatch(r"Type3 \((\d+) 0 R\)", char["font"]).group(1))
        if xref not in encodings:
            encodings[xref] = original_font_data(page.parent, xref)
        codes, widths, scale, first = encodings[xref]
        x += widths[int(codes[letter], 16) - first] * scale * char["size"]
    write_original_chars(page, result)


def erase_phrase(page, phrase):
    chars = [char for block in page.get_text("rawdict")["blocks"]
             for line in block.get("lines", []) for span in line["spans"] for char in span["chars"]]
    text = "".join(char["c"] for char in chars).replace("\u00a0", " ")
    start = text.find(phrase)
    if start < 0:
        raise ValueError(f"Phrase not found on page {page.number + 1}: {phrase}")
    for char in chars[start:start + len(phrase)]:
        erase(page, char["bbox"])


def erase_label_separator(page, label):
    """Remove only the dash glyph, preserving nearby text and its formatting."""
    matches = []
    for block in page.get_text("rawdict")["blocks"]:
        for line in block.get("lines", []):
            chars = [char for span in line["spans"] for char in span["chars"]]
            if label in "".join(char["c"] for char in chars):
                matches.extend(char for char in chars if char["c"] in "—―")
    if len(matches) != 1:
        raise ValueError(f"Expected one separator after {label} on page {page.number + 1}")
    erase(page, matches[0]["bbox"])


def move_redmine_bullet(page):
    """The previous line's final bullet belongs with Redmine on line two."""
    for block in page.get_text("rawdict")["blocks"]:
        for line in block.get("lines", []):
            chars = [char for span in line["spans"] for char in span["chars"]]
            text = "".join(char["c"] for char in chars)
            if "GitHub(feature" in text:
                last = next(char for char in reversed(chars) if not char["c"].isspace())
                if last["c"] != "·":
                    raise ValueError("Expected the trailing Redmine bullet on the GitHub line")
                erase(page, last["bbox"])
                return
    raise ValueError("The team collaboration GitHub line was not found")


def reflow_point_box(page, w, rect, label_y, body_lines, label_size, body_size, label_color, body_color):
    # Remove the old lettering, including the separator. The larger rectangle
    # covers only this POINT box, including the old patch inside page 14's box.
    old = fitz.Rect(rect[0], 671.25, rect[2], 751.5)
    erase(page, old)
    apply_erasure(page)
    box = fitz.Rect(rect)
    page.draw_rect(box, color=None, fill=rgb(0x1E1C18), radius=9 / min(box.width, box.height))
    x = box.x0 + 18
    w.text(page, x, label_y, "POINT", label_size, label_color, "semi", box.width - 36)
    for i, text in enumerate(body_lines):
        w.text(page, x, label_y + 24.75 * (i + 1), text, body_size, body_color, max_width=box.width - 36)


class Writer:
    def __init__(self, font_dir, mono_font):
        self.files = {
            "body": font_dir / "Pretendard-Regular.ttf",
            "semi": font_dir / "Pretendard-SemiBold.ttf",
            "display": font_dir / "Pretendard-ExtraBold.ttf",
            "mono": mono_font,
        }
        self.fonts = {name: fitz.Font(fontfile=str(file)) for name, file in self.files.items()}

    def text(self, page, x, baseline, text, size, color, face="body", max_width=None):
        width = self.fonts[face].text_length(text, fontsize=size)
        if max_width is not None and width > max_width:
            raise ValueError(f"Page {page.number + 1}: text exceeds available width: {text}")
        page.insert_text((x, baseline), text, fontsize=size, color=rgb(color),
                         fontname="Refresh" + face, fontfile=str(self.files[face]))

    def badge(self, page, baseline, text, color, old_width):
        # Keep the existing pill's rounded corners and cover its previous fill.
        rect = fitz.Rect(86.25, baseline - 17.25, 86.25 + old_width, baseline + 7.5)
        if text == "DELETE":
            rect.x1 = 140.25
        page.draw_rect(rect, color=None, fill=rgb(color), radius=0.18)
        size = 11.5 if text == "DELETE" else 14.25
        width = self.fonts["mono"].text_length(text, fontsize=size)
        self.text(page, rect.x0 + (rect.width - width) / 2, baseline, text, size, 0xFFFFFF, "mono")


def update(doc, w):
    # 03 About Me: use the cover slogan and concrete AA experience.
    page = doc[2]
    for fragment in ["문제의 원인을 끝까지 파고들고,", "분석·설계부터 직접 하는 개발자",
                     "단순히 코드를 작성하는 데 그치지 않고,", "까지 전 과정을 직접 경험하며"]:
        erase_matching(page, fragment)
    apply_erasure(page)
    w.text(page, 432, 217.5, "화면에서 서버까지,", 40.5, INK, "display", 936)
    w.text(page, 432, 268.5, "서비스의 흐름을 설계합니다.", 40.5, CORAL, "display", 936)
    w.text(page, 432, 316.5, "요구사항 분석·설계부터 구현·테스트까지 서비스의 전 과정을 경험했습니다.", 19.5, MUTED, max_width=936)
    w.text(page, 432, 349.5, "4인 팀의 AA로 19장의 협업 가이드를 작성해 공통 응답·예외 처리·Git 규칙을 정했습니다.", 19.5, MUTED, max_width=936)
    w.text(page, 432, 393, "PR 136개 · 자동화 검증 941개 · 운영 서비스 1개 · 협업 가이드 19장", 21, INK, "semi", 936)

    # 07/08: correct text only; the diagrams are untouched.
    for number, old, new in [
        (7, "Readmine(WBS·회의록)", "· Redmine(WBS·회의록)"),
        (8, "3NF 정규화 · 1:N 괸계 · ID 인덱스", "3NF 정규화 · 1:N 관계 · ID 인덱스"),
    ]:
        page = doc[number - 1]
        if number == 7:
            original_style = source_chars(page, "Readmine") + source_chars(page, "GitHub(feature")
        old_line = erase_matching(page, old)
        span = old_line["spans"][0]
        if number == 7:
            move_redmine_bullet(page)
        else:
            erase_label_separator(page, "설계 포인트")
        apply_erasure(page)
        if number == 7:
            write_original_text(page, new, *span["origin"], original_style)
        else:
            w.text(page, *span["origin"], new, span["size"], span["color"], max_width=1368-span["origin"][0])

    # 10: methods and paths verified against the MyCrewSoft controller source.
    page = doc[9]
    for rect in [(86, 480, 560, 522), (86, 560, 137, 582),
                 (86, 634, 129, 654), (86, 704, 560, 726)]:
        erase(page, rect)
    apply_erasure(page)
    w.badge(page, 504.75, "GET", GREEN, 49.5)
    w.text(page, 153.75, 495.75, "/api/dashboard/", 15.75, INK, "mono", 250)
    w.text(page, 153.75, 516, "widgets/attendance", 15.75, INK, "mono", 250)
    w.text(page, 419.90625, 496.5, "근태 위젯 조회", 15.75, MUTED, max_width=140)
    w.text(page, 419.90625, 515.25, "(위젯별 GET 경로)", 14.25, MUTED, max_width=140)
    w.badge(page, 576.75, "GET", GREEN, 49.5)
    w.badge(page, 648.75, "GET", GREEN, 40.5)
    w.badge(page, 720, "DELETE", CORAL, 40.5)
    w.text(page, 153.75, 712.5, "/api/reservation/", 15.75, INK, "mono", 250)
    w.text(page, 153.75, 732.75, "{rsrvId}", 15.75, INK, "mono", 250)
    w.text(page, 419.90625, 720.75, "회의실 예약 삭제", 15.75, MUTED, max_width=140)

    # 13: grow upward to keep the bottom aligned with the code panel.
    reflow_point_box(doc[12], w, (906, 646.5, 1368, 751.5), 680.25,
                     ["HTTP 보안 필터가 닿지 않는 WebSocket 영역에",
                      "별도 인증 흐름을 설계했습니다."],
                     15.75, 15.75, 0xE5B23B, 0xC7BEAC)
    # 14: align the bottom with the left code panel, keeping the taller box.
    reflow_point_box(doc[13], w, (849, 646.5, 1368, 751.5), 680.25,
                     ["DB 커밋 후 채팅방 생성을 시도해",
                      "롤백 시 불필요한 생성을 막고 도메인 결합도를 낮췄습니다."],
                     17, 15.2, 0xF5BA2F, 0xD4C8B9)

    # 19: keep the overview consistent with the verified 12/01 CI snapshot.
    page = doc[18]
    line = erase_matching(page, "JUnit 152개")
    apply_erasure(page)
    w.text(page, 534, 342, "— JUnit 162개 · Playwright 779개 자동 검사 통과 시 GitHub Actions → GHCR → OCI 배포 (2026.12.01)",
           15.75, line["spans"][0]["color"], max_width=834)

    # 21: remove the separator while preserving the existing single-line layout.
    erase_label_separator(doc[20], "설계 포인트")
    apply_erasure(doc[20])

    # 22: retain the original text and code font; place the body below POINT.
    page = doc[21]
    first_line = source_chars(page, "POINT —")
    second_line = source_chars(page, "가리키는 게시본만 읽습니다.")
    label = first_line[:5]
    body_start = next(i for i, char in enumerate(first_line) if char["c"] == "고")
    body = first_line[body_start:]
    x_shift = 999 - body[0]["origin"][0]
    old_code = next(d["rect"] for d in page.get_drawings()
                    if d["fill"] and 1118 < d["rect"].x0 < 1120 and 435 < d["rect"].y0 < 438)
    erase(page, fitz.Rect(978, 416.25, 1368, 507))
    apply_erasure(page)
    box = fitz.Rect(978, 416.25, 1368, 534)
    page.draw_rect(box, color=None, fill=rgb(0x1E1C18), radius=9/min(box.width, box.height))
    code_box = old_code + (x_shift, 27, x_shift, 27)
    page.draw_rect(code_box, color=None, fill=rgb(0x2C2924), radius=3/min(code_box.width, code_box.height))
    write_original_chars(page, label)
    write_original_chars(page, body, dx=x_shift, dy=27)
    write_original_chars(page, second_line, dy=27)

    # 24: state the actual safeguards plainly and remove the example-only caption.
    page = doc[23]
    erase_matching(page, "초안과 게시본 분리, 동시 수정 감지,")
    erase_matching(page, "그렇게 만든 장치입니다.")
    erase_phrase(page, "(바뀐 내용은 예시)")
    apply_erasure(page)
    w.text(page, 1049.25, 378.75, "초안과 게시본을 분리하고, 동시 수정 충돌과", 12.75, 0xB6AE9B, max_width=297)
    w.text(page, 1049.25, 399.75, "사용 중인 파일 삭제를 막았습니다.", 12.75, 0xB6AE9B, max_width=297)

    # 25: distinguish test counts from unique features and explain variants.
    page = doc[24]
    erase_matching(page, "운영하며 생길 수 있는 문제를 먼저 정하고,")
    apply_erasure(page)
    w.text(page, 72, 202.5, "2026.12.01 CI 기준 941개: JUnit 162개(PostgreSQL 18) · Playwright 779개(주로 대체 API).", 12, MUTED, max_width=810)
    w.text(page, 72, 219, "구매·CMS·게임·반응형의 크기·입력별 반복 시나리오와 순수 함수 검사 포함. 실패 시 배포를 중단합니다.", 12, MUTED, max_width=810)

    # 28: replace only lettering over the existing dark gradient.
    page = doc[27]
    for fragment in ["흐름을 만들고", "끝까지 개선합니다.", "+82 010-4614-5056"]:
        erase_matching(page, fragment)
    apply_erasure(page)
    w.text(page, 72, 322.5, "화면에서 서버까지,", 60, CREAM, "display", 1100)
    w.text(page, 72, 391.5, "서비스의 흐름을 설계합니다.", 60, GREEN, "display", 1100)
    w.text(page, 522.609375, 746.25, "010-4614-5056", 18, 0xE9E2D2, "mono", 350)

    metadata = dict(doc.metadata)
    metadata.update(title="한재훈 포트폴리오", author="한재훈", subject=SLOGAN,
                    modDate="D:20261207000000+09'00'")
    doc.set_metadata(metadata)


def verify(doc):
    assert len(doc) == 28, "The current portfolio must retain all 28 pages"
    assert doc.metadata["title"] == "한재훈 포트폴리오"
    compact = lambda s: re.sub(r"\s+", "", s)
    all_text = compact("\n".join(page.get_text() for page in doc))
    for phrase in ["PR 136개", "자동화 검증 941개", "Redmine", "1:N 관계",
                   "widgets/attendance", "/api/reservation/{rsrvId}", "DELETE",
                   "JUnit 162개", "Playwright 779개", "순수 함수 검사", "010-4614-5056",
                   "초안과 게시본을 분리하고, 동시 수정 충돌과", "사용 중인 파일 삭제를 막았습니다."]:
        assert compact(phrase) in all_text, f"Expected PDF text missing: {phrase}"
    for phrase in ["Readmine", "괸계", "+82 010", "JUnit 152개", "Playwright 757개", "widgets/{type}", "/api/reservations/{id}",
                   "MyCrewSoft PR: 2026.11.11", "그렇게 만든 장치입니다.", "(바뀐 내용은 예시)"]:
        assert compact(phrase) not in all_text, f"Outdated PDF text remains: {phrase}"
    team_lines = [line for line in lines(doc[6]) if "Redmine" in line_text(line)]
    assert len(team_lines) == 1 and line_text(team_lines[0]).lstrip().startswith("·"), "Redmine must start on its own bullet line"
    github = next(line for line in lines(doc[6]) if "GitHub(feature" in line_text(line))
    assert github["spans"][0]["font"] == team_lines[0]["spans"][0]["font"], "Redmine must reuse the original GitHub font"
    assert github["spans"][0]["size"] == team_lines[0]["spans"][0]["size"]
    for number in [8, 21]:
        for line in lines(doc[number - 1]):
            if "설계 포인트" in line_text(line):
                assert not any(dash in line_text(line) for dash in "—―"), f"Separator remains on page {number}"
    for number in [13, 14, 22]:
        label_lines = [line for line in lines(doc[number - 1]) if line_text(line).strip() == "POINT"]
        assert len(label_lines) == 1, f"POINT needs its own line on page {number}"
        for phrase in ["POINT —", "POINT ―"]:
            assert compact(phrase) not in compact(doc[number - 1].get_text()), f"Separator remains on page {number}"
    for number in [1, 3, 28]:
        assert compact(SLOGAN) in compact(doc[number-1].get_text()), f"Slogan differs on page {number}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    repo_default = Path(__file__).resolve().parent.parent
    parser.add_argument("--repo", type=Path, default=repo_default)
    parser.add_argument("--input", type=Path, help="Original PDF (SHA-256 must match the pinned layout template)")
    parser.add_argument("--output", type=Path, required=True, help="Write a review copy before replacing deployment PDFs")
    parser.add_argument("--font-dir", type=Path)
    parser.add_argument("--mono-font", type=Path)
    args = parser.parse_args()
    data = args.input.read_bytes() if args.input else subprocess.check_output(
        ["git", "-C", str(args.repo), "show", f"{BASE_COMMIT}:portfolio.pdf"])
    if hashlib.sha256(data).hexdigest() != BASE_SHA256:
        raise ValueError("This script expects the original 28-page PDF; do not apply coordinate edits to a different layout")
    font_dir = args.font_dir or args.repo / "node_modules/pretendard/dist/public/static/alternative"
    mono_font = args.mono_font or args.repo / "scripts/pdf-fonts/JetBrainsMono-Regular.ttf"
    doc = fitz.open(stream=data, filetype="pdf")
    if len(doc) != 28:
        raise ValueError("Unexpected PDF page count")
    update(doc, Writer(font_dir, mono_font))
    verify(doc)
    doc.subset_fonts()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    doc.save(args.output, garbage=4, deflate=True)
    doc.close()
    with fitz.open(args.output) as saved:
        verify(saved)
    print(f"Verified text and metadata: {args.output} (28 pages)")


if __name__ == "__main__":
    main()
