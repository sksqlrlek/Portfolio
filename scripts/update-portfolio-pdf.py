"""Update the verified 28-page PDF without reprinting the older HTML export.

The immutable Git PDF is the layout template. Only named text regions, the
requested POINT box bounds, the page 26 troubleshooting case (text, figure and
result bar), the page 4 Frontend chips and the page 18 case 02 text column change;
other screenshots, links and page order stay intact.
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
DEEP_GREEN = 0x2E7D52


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
    """Erase one phrase and return its glyphs, so new text can start where it began."""
    chars = [dict(char, font=span["font"], size=span["size"], color=span["color"])
             for block in page.get_text("rawdict")["blocks"]
             for line in block.get("lines", []) for span in line["spans"] for char in span["chars"]]
    text = "".join(char["c"] for char in chars).replace("\u00a0", " ")
    start = text.find(phrase)
    if start < 0 or text.find(phrase, start + 1) >= 0:
        raise ValueError(f"Expected the phrase once on page {page.number + 1}: {phrase}")
    matched = chars[start:start + len(phrase)]
    for char in matched:
        erase(page, char["bbox"])
    return matched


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


def chars_in(page, rect):
    """Original glyphs inside one region, for labels that move with the new layout."""
    area = fitz.Rect(rect)
    chars = [dict(char, font=span["font"], size=span["size"], color=span["color"])
             for block in page.get_text("rawdict")["blocks"] for line in block.get("lines", [])
             for span in line["spans"] for char in span["chars"]]
    return [char for char in chars if area.contains(fitz.Rect(char["bbox"]))]


def rounded_path(rect, radius, page_height):
    # PDF path operators (origin bottom-left) for a rounded rectangle.
    k = radius * 0.5523
    x0, x1, y0, y1, r = rect.x0, rect.x1, page_height - rect.y1, page_height - rect.y0, radius
    return " ".join([
        f"{x0 + r:.4f} {y0:.4f} m", f"{x1 - r:.4f} {y0:.4f} l",
        f"{x1 - r + k:.4f} {y0:.4f} {x1:.4f} {y0 + r - k:.4f} {x1:.4f} {y0 + r:.4f} c",
        f"{x1:.4f} {y1 - r:.4f} l",
        f"{x1:.4f} {y1 - r + k:.4f} {x1 - r + k:.4f} {y1:.4f} {x1 - r:.4f} {y1:.4f} c",
        f"{x0 + r:.4f} {y1:.4f} l",
        f"{x0 + r - k:.4f} {y1:.4f} {x0:.4f} {y1 - r + k:.4f} {x0:.4f} {y1 - r:.4f} c",
        f"{x0:.4f} {y0 + r:.4f} l",
        f"{x0:.4f} {y0 + r - k:.4f} {x0 + r - k:.4f} {y0:.4f} {x0 + r:.4f} {y0:.4f} c", "h"])


def add_stream(doc, operators):
    xref = doc.get_new_xref()
    doc.update_object(xref, "<<>>")
    doc.update_stream(xref, operators.encode("ascii"))
    return xref


def framed_image(page, frame, image_rect, image_file, radius, fill, border):
    """Match the original screenshot frame: one rounded clip holds the fill and the image."""
    doc = page.parent
    page.wrap_contents()
    clip = fitz.Rect(frame) + (0.375, 0.375, -0.375, -0.375)
    before = page.get_contents()
    page.insert_image(image_rect, filename=str(image_file))
    added = page.get_contents()[len(before):]
    if len(added) != 1:
        raise ValueError(f"Page {page.number + 1}: expected one new image content stream")
    r, g, b = rgb(fill)
    start = add_stream(doc, f"q {rounded_path(clip, radius, page.rect.height)} W n {r:.4f} {g:.4f} {b:.4f} rg "
                            f"{frame.x0:.4f} {page.rect.height - frame.y1:.4f} {frame.width:.4f} {frame.height:.4f} re f")
    contents = before + [start] + added + [add_stream(doc, "Q")]
    doc.xref_set_key(page.xref, "Contents", "[" + " ".join(f"{ref} 0 R" for ref in contents) + "]")
    page.draw_rect(clip, color=rgb(border), width=0.75, radius=radius / min(clip.width, clip.height))


def drawings_in(page, rect):
    """Vector paths (chip backgrounds and icons) lying inside one region."""
    area = fitz.Rect(rect) + (-0.5, -0.5, 0.5, 0.5)
    return [d for d in page.get_drawings() if area.contains(d["rect"])]


def copy_drawings(page, drawings, dx, dy):
    """Redraw captured vector paths at an offset, keeping fill, stroke and opacity."""
    shift = fitz.Point(dx, dy)
    for d in drawings:
        shape = page.new_shape()
        for item in d["items"]:
            if item[0] == "l":
                shape.draw_line(item[1] + shift, item[2] + shift)
            elif item[0] == "c":
                shape.draw_bezier(*(point + shift for point in item[1:5]))
            elif item[0] == "re":
                shape.draw_rect(item[1] + (dx, dy, dx, dy))
            elif item[0] == "qu":
                shape.draw_quad(fitz.Quad(*(point + shift for point in item[1])))
            else:
                raise ValueError(f"Page {page.number + 1}: unsupported path item {item[0]}")
        shape.finish(fill=d.get("fill"), color=d.get("color"), width=d.get("width") or 1,
                     closePath=d.get("closePath", False), even_odd=d.get("even_odd", False),
                     fill_opacity=d.get("fill_opacity") or 1, stroke_opacity=d.get("stroke_opacity") or 1,
                     lineJoin=d.get("lineJoin") or 0, lineCap=max(d.get("lineCap") or (0,)))
        shape.commit()


def code_chip(page, w, x, baseline, text, body_size):
    """Inline <code> as on page 18: 0.88em JetBrains Mono on a rounded cream chip."""
    size = round(body_size * 0.88, 2)
    text_x = x + 5.48
    x1 = text_x + w.fonts["mono"].text_length(text, fontsize=size) + 5.33
    chip = fitz.Rect(x, baseline - 17.25, x1, baseline + 6)
    page.draw_rect(chip, color=None, fill=rgb(0xF3EAD6), radius=3.75 / min(chip.width, chip.height))
    edge = chip + (0.375, 0.375, -0.375, -0.375)
    page.draw_rect(edge, color=rgb(0xE2DCC4), width=0.75, radius=3.375 / min(edge.width, edge.height))
    w.text(page, text_x, baseline, text, size, 0xC2554F, "mono")
    return x1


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
            "bold": font_dir / "Pretendard-Bold.ttf",
            "display": font_dir / "Pretendard-ExtraBold.ttf",
            "mono": mono_font,
        }
        self.fonts = {name: fitz.Font(fontfile=str(file)) for name, file in self.files.items()}
        self.pending = {}  # page number -> lettering, drawn by finish()

    def text(self, page, x, baseline, text, size, color, face="body", max_width=None, spacing=0):
        width = self.fonts[face].text_length(text, fontsize=size) + spacing * (len(text) - 1)
        if max_width is not None and width > max_width:
            raise ValueError(f"Page {page.number + 1}: text exceeds available width: {text}")
        # Letter spacing (used by card titles) needs one glyph at a time.
        for part in (text if spacing else [text]):
            self.pending.setdefault(page.number, []).append((x, baseline, part, size, color, face))
            x += self.fonts[face].text_length(part, fontsize=size) + spacing
        return x

    def _insert(self, page, run, render_mode):
        x, baseline, text, size, color, face = run
        page.insert_text((x, baseline), text, fontsize=size, color=rgb(color), render_mode=render_mode,
                         fontname="Refresh" + face, fontfile=str(self.files[face]))

    def finish(self, doc):
        """Draw the collected lettering as filled glyph outlines, the way the original Type3
        text is drawn, so viewers such as Edge render old and new text with the same weight.
        An invisible copy (render mode 3) on top keeps the words searchable and copyable."""
        for number, runs in sorted(self.pending.items()):
            page = doc[number]
            scratch = fitz.open()
            overlay = scratch.new_page(width=page.rect.width, height=page.rect.height)
            for run in runs:
                self._insert(overlay, run, 0)
            svg = fitz.open(stream=overlay.get_svg_image(text_as_path=True).encode("utf-8"), filetype="svg")
            outlines = fitz.open("pdf", svg.convert_to_pdf())
            if outlines[0].rect != page.rect or outlines[0].get_text().strip():
                raise ValueError(f"Page {number + 1}: outline overlay must match the page and hold no text")
            page.show_pdf_page(page.rect, outlines, 0)
            for run in runs:
                self._insert(page, run, 3)
        self.pending.clear()

    def runs(self, page, x, baseline, parts, size, max_width):
        """One line mixing weights and colours, e.g. a bold label inside body text."""
        width = sum(self.fonts[face].text_length(text, fontsize=size) for text, _, face in parts)
        if width > max_width:
            raise ValueError(f"Page {page.number + 1}: text exceeds available width: "
                             + "".join(text for text, _, _ in parts))
        for text, color, face in parts:
            x = self.text(page, x, baseline, text, size, color, face)
        return x

    def badge(self, page, baseline, text, color, old_width):
        # Keep the existing pill's rounded corners and cover its previous fill.
        rect = fitz.Rect(86.25, baseline - 17.25, 86.25 + old_width, baseline + 7.5)
        if text == "DELETE":
            rect.x1 = 140.25
        page.draw_rect(rect, color=None, fill=rgb(color), radius=0.18)
        size = 11.5 if text == "DELETE" else 14.25
        width = self.fonts["mono"].text_length(text, fontsize=size)
        self.text(page, rect.x0 + (rect.width - width) / 2, baseline, text, size, 0xFFFFFF, "mono")


def review_fixes(doc, w):
    """2026-12-08 accuracy review: wording, numbers and labels checked against the code."""
    # 01: one spelling of the name, as in the terminal card and the resume.
    page = doc[0]
    start = erase_phrase(page, "  HAN JAE HUN")[1]["origin"]  # keep a single space after "·"
    apply_erasure(page)
    w.text(page, start[0], start[1], "Han Jaehun", 18, 0x8B8474, max_width=300)

    # 04: no project used Bootstrap. Drop the chip and let the row wrap as the
    # browser would: TypeScript moves up beside HTML/CSS, Playwright starts row three.
    page = doc[3]
    bootstrap = fitz.Rect(664.87, 359.62, 797.62, 391.12)
    typescript = fitz.Rect(534.37, 399.38, 676.12, 430.88)
    playwright = fitz.Rect(684.38, 399.38, 826.12, 430.88)
    labels = {"Bootstrap": bootstrap, "TypeScript": typescript, "Playwright": playwright}
    for label, rect in labels.items():
        if "".join(c["c"] for c in chars_in(page, rect)).strip() != label:
            raise ValueError(f"Page 4: the {label} chip moved; check the template")
    moves = [(typescript, bootstrap.x0 - typescript.x0, 381.0 - 420.75),
             (playwright, 569.25 - 719.25, 0)]  # labels start where HTML/CSS starts
    captured = [(chars_in(page, rect), drawings_in(page, rect), dx, dy) for rect, dx, dy in moves]
    for rect in labels.values():
        erase(page, rect)
    apply_erasure(page)
    # The card is plain white, so a white patch hides the old chips and icons. The 2pt
    # margin keeps anti-aliased chip borders from showing at low zoom.
    for rect in [bootstrap, fitz.Rect(typescript.x0, typescript.y0, playwright.x1, playwright.y1)]:
        page.draw_rect(rect + (-2, -2, 2, 2), color=None, fill=rgb(0xFFFFFF))
    for chars, drawings, dx, dy in captured:
        copy_drawings(page, drawings, dx, dy)
        write_original_chars(page, chars, dx, dy)

    # 05: the table of contents files Tech Stack & Process under 02.
    page = doc[4]
    four = [c for c in source_chars(page, "D E V E L O P M E N T") if c["c"] == "4"]
    two = [c for c in source_chars(doc[3], "T E C H") if c["c"] == "2"]
    if len(four) != 1 or len(two) != 1 or four[0]["font"] != two[0]["font"]:
        raise ValueError("Page 5: expected one '4' sharing the page 4 header font")
    erase(page, four[0]["bbox"])
    apply_erasure(page)
    write_original_chars(page, [dict(two[0], origin=four[0]["origin"])])

    # 06: the patterns live in meeting creation and integrated search, not the AI
    # pipeline. A short section goes in the free space below the tech stack.
    page = doc[5]
    dash = source_chars(page, "대시보드 11종 위젯")[0]
    erase_phrase(page, " (팩토리 메서드 + 템플릿 메서드 패턴)")
    summary = erase_phrase(page, "10개 이상 도메인 풀스택 구현")[0]["origin"]
    apply_erasure(page)
    w.text(page, summary[0], summary[1], "11개 도메인 풀스택 구현", 18, 0xCFC7B7, max_width=1347 - summary[0])
    heading, bullet = 544.5, 578.25  # 22.5pt below the chips, then the 개발 주요 사항 spacing
    w.text(page, 534, heading, "설계 패턴", 19.5, GREEN, "bold", 200)
    write_original_chars(page, [dash], dy=bullet - dash["origin"][1])
    w.runs(page, 559.58, bullet, [("회의 생성", 0xF4EFE4, "bold"), ("은 템플릿 메서드 + 단순 팩토리, ", 0xD8D0C0, "body"),
                                  ("통합검색", 0xF4EFE4, "bold"), ("은 템플릿 메서드 + 도메인별 팩토리 6개로 구현", 0xD8D0C0, "body")],
           15.75, 1368 - 559.58)

    # 10: the table shows selected endpoints, not a template.
    page = doc[9]
    start = erase_phrase(page, "양식")[0]["origin"]
    apply_erasure(page)
    w.text(page, start[0], start[1], "발췌", 19.5, DEEP_GREEN, "bold", 40)

    # 15: the service counts overlapping rows before INSERT. Nothing in the database
    # (lock or constraint) enforces it, so "DB 쿼리 레벨에서 차단" overstated it.
    page = doc[14]
    start = erase_phrase(page, "DB 쿼리 레벨에서 차단합")[0]["origin"]
    apply_erasure(page)
    w.runs(page, start[0], start[1], [("저장 전에 쿼리로 검사", INK, "bold"), ("합", MUTED, "body")],
           17.25, 1344.75 - start[0])  # same emphasis as the phrase it replaces

    # 18: wording fixes, and the measured result gets its own heading. Merging the
    # timer bullet into one line frees the height that heading needs.
    page = doc[17]
    problem = erase_phrase(page, "자모음 합성으로 인해 무분별한 중복 API 요청이 발생함.")[0]["origin"]
    timer = erase_phrase(page, "을 활용해 타자 입력 중인 중간 요청을")[0]["origin"]
    # The bursts were seen in local test logs; no overload actually happened, so call it a risk.
    overload = erase_phrase(page, "를 유발함.")[0]["origin"]
    load_line = source_chars(page, "부하 절감")
    learn_label = source_chars(page, "배운 점")
    for fragment in ["물리적으로 차단", "부하 절감", "배운 점", "크롬 개발자 도구(Network 탭)",
                     "습니다. 대량의 데이터", "를 사전에 차단하는", "를 고려하는 설계 시야"]:
        erase_matching(page, fragment)
    apply_erasure(page)
    page.draw_rect(fitz.Rect(314.25, 645.75, 363, 670.5), color=None, fill=rgb(0xFFFFFF))  # old LIKE chip
    w.text(page, problem[0], problem[1], "자모 조합으로 인해 무분별한 중복 API 요청이 발생함.", 17.25, MUTED,
           max_width=700.5 - problem[0])
    w.text(page, timer[0], timer[1], "으로 입력 중인 중간 요청을 보내지 않음", 17.25, MUTED, max_width=700.5 - timer[0])
    w.text(page, overload[0], overload[1], " 위험이 있음.", 17.25, MUTED, max_width=700.5 - overload[0])
    write_original_chars(page, load_line, dy=543 - load_line[0]["origin"][1])
    # Same rhythm as the other headings: 36pt above a heading, 30pt to its text, 27.75pt per line.
    w.text(page, 99.75, 579, "결과", 18, DEEP_GREEN, "bold", 100)
    w.runs(page, 99.75, 609, [("크롬 개발자 도구(Network 탭) 실측 기준 ", MUTED, "body"),
                              ("API 호출 횟수 80% 이상 감소", MUTED, "bold")], 17.25, 600.75)
    write_original_chars(page, learn_label, dy=645 - learn_label[0]["origin"][1])
    x = w.runs(page, 99.75, 675, [("대량 데이터를 다루는 ", MUTED, "body")], 17.25, 600.75)
    x = code_chip(page, w, x, 675, "LIKE", 17.25)
    w.runs(page, x, 675, [(" 검색에서는 연쇄적인 Full Table Scan 오버헤드를 사전에", MUTED, "body")], 17.25, 700.5 - x)
    w.text(page, 99.75, 702.75, "차단해야 함을 깨달았고, 서버와 DB 리소스를 고려하는 설계 시야를 갖추게 되었습니다.",
           17.25, MUTED, max_width=600.75)

    # 25: the backend limit was raised to 512MB after the 11/17 Metaspace OOM.
    page = doc[24]
    erase_matching(page, "OCI 1GB 메모리를")
    erase_matching(page, "버(Caddy) 96MB로")
    apply_erasure(page)
    w.runs(page, 939, 709.5, [("OCI 1GB 메모리를 ", MUTED, "body"),
                              ("DB 256MB · 백엔드 512MB(JVM 힙 최대 220MB) ·", INK, "bold")], 13.5, 409.5)
    w.runs(page, 939, 730.5, [("웹 서버(Caddy) 96MB", INK, "bold"),
                              ("로 나눠 컨테이너마다 한도를 정했습니다.", MUTED, "body")], 13.5, 409.5)

    # 27: separate the team's structure from the author's part. FrontController and Action
    # were first committed by a teammate; the author's PRs are recommendations, admin
    # statistics and admin movie management (web Cinema Talk detail says the same).
    page = doc[26]
    label = source_chars(page, "배운 점")
    chips = [fitz.Rect(678.75, 327.75, 813.75, 349.5), fitz.Rect(831, 327.75, 893.25, 349.5),
             fitz.Rect(1207.5, 327.75, 1245.75, 349.5)]  # FrontController, Action, .do
    for chip in chips:
        if len(drawings_in(page, chip + (-1, -1, 1, 1))) != 2:
            raise ValueError("Page 27: expected each code chip as one fill and one border")
        erase(page, chip + (-3, -3, 3, 3))
    # First pass, chips only: remove line art wholly inside these areas (each chip's fill and
    # border; the border needs the 3pt margin) and keep the text, so each line can still be
    # erased whole below. Do not use "remove if touched": it also drops the page background.
    page.apply_redactions(images=0, graphics=1, text=1)
    for fragment in ["순수 Servlet 기반", "API 배치 수집", "인터페이스로", "Properties 기반 Command",
                     "프레임워크를 단순히", "배운 점"]:
        erase_matching(page, fragment)
    apply_erasure(page)
    w.text(page, 654, 240, "Spring 없이 Servlet FrontController 패턴으로 만든 5인 팀의 영화 정보 · 커뮤니티 웹 서비스",
           16.5, 0xCFC7B7, max_width=706)
    w.text(page, 654, 266.25, "— 이 중 장르 기반 추천, 관리자 통계 대시보드, 관리자 영화 관리 담당", 16.5, 0xCFC7B7,
           max_width=706)
    # Text starts where the second feature's text starts; the original dash stays.
    w.runs(page, 678.86, 343.5, [("관리자 통계 대시보드", 0xF4EFE4, "bold"),
                                 (" 구현 (7·30·90·365일 또는 직접 고른 기간을 같은 길이의 직전 기간과 비교해 증감률 표시,",
                                  0xD8D0C0, "body")], 15, 1360 - 678.86)
    w.text(page, 678.86, 366, "DAILY_VISIT 테이블로 일별 방문자 추이를 쌓아 Chart.js로 시각화)", 15, 0xD8D0C0,
           max_width=1360 - 678.86)
    # The lesson needs two lines: grow the box upward by one 27.75pt line. The larger box
    # has the same fill, border and corners and fully covers the old one.
    page.draw_rect(fitz.Rect(654.375, 640.125, 1367.625, 751.125), color=rgb(0x322E27), fill=rgb(0x1B1915),
                   width=0.75, radius=10.125 / (751.125 - 640.125))
    write_original_chars(page, label, dy=670.5 - label[0]["origin"][1])
    w.text(page, 674.25, 699.75, "교육과정에서 배운 FrontController 패턴을 팀 프로젝트에 적용하며, 요청이 FrontController",
           17.25, 0xCFC7B7, max_width=672.75)
    w.text(page, 674.25, 727.5, "→ Action → Service → DAO로 흐르는 과정을 따라가 Spring이 대신해 주는 일을 이해했습니다.",
           17.25, 0xCFC7B7, max_width=672.75)


def update(doc, w, noblack_image):
    # 03 About Me: use the cover slogan and concrete AA experience.
    page = doc[2]
    for fragment in ["문제의 원인을 끝까지 파고들고,", "분석·설계부터 직접 하는 개발자",
                     "단순히 코드를 작성하는 데 그치지 않고,", "까지 전 과정을 직접 경험하며"]:
        erase_matching(page, fragment)
    apply_erasure(page)
    w.text(page, 432, 217.5, "화면에서 서버까지,", 40.5, INK, "display", 936)
    w.text(page, 432, 268.5, "서비스의 흐름을 설계합니다.", 40.5, CORAL, "display", 936)
    w.text(page, 432, 316.5, "요구사항 분석·설계부터 구현·테스트까지 서비스의 전 과정을 경험했습니다.", 19.5, MUTED, max_width=936)
    w.text(page, 432, 349.5, "4인 팀의 AA로 협업 가이드를 작성해 공통 응답·예외 처리·Git 규칙을 정했습니다.", 19.5, MUTED, max_width=936)
    # Same four as the web home: two measured improvements, two roles.
    w.text(page, 432, 393, "검색 API 호출 80% 감소 · 초기 전송량 66% 감소 · 4인 팀 AA · 의뢰부터 운영까지 1인 개발",
           21, INK, "semi", 936)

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
    # N°BLACK ran September to December: swap only the last month digit (11 → 12)
    # with the line's own "2" glyph; the monospace header keeps every other glyph in place.
    period = source_chars(page, "2026.09 – 2026.11")
    month_digit, two = period[16], period[10]
    assert month_digit["c"] == "1" and two["c"] == "2", "Unexpected page 19 period layout"
    erase(page, fitz.Rect(month_digit["bbox"]) + (1, 0, -1, 0))
    apply_erasure(page)
    write_original_chars(page, [two], dx=month_digit["origin"][0] - two["origin"][0])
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

    # 26: follow the site's N°BLACK troubleshooting. Case 01 gains the placement-rule fix;
    # case 03 (admin screen) becomes the home payload case from the 2026.12.07 PageSpeed reports.
    page = doc[25]
    solution = next(line for line in lines(page) if "상세 화면 역할 분리" in line_text(line))
    learn_label = chars_in(page, (1124, 548, 1158, 563.5))
    result_line = chars_in(page, (760, 694, 1340, 710))
    if "".join(c["c"] for c in learn_label).strip() != "배운 점" or "".join(c["c"] for c in result_line[:2]) != "결과":
        raise ValueError("Page 26 case 03 labels moved; check the template")
    result_x = result_line[2]["origin"][0]
    erase_matching(page, "대표가 관리자 화면을 어려워해")
    for rect in [(748, 393, 1112, 446),      # cause
                 (748, 472, 1112, 624),      # fixes
                 (1124, 507, 1351, 630),     # caption and lesson
                 (760, 694, 1340, 728)]:     # two-line result
        erase(page, rect)
    apply_erasure(page)
    old_image = [info["xref"] for info in page.get_image_info(xrefs=True)
                 if info["xref"] and fitz.Rect(1120, 370, 1355, 510).contains(fitz.Rect(info["bbox"]))]
    if len(old_image) != 1:
        raise ValueError("Expected the page 26 admin screenshot")
    page.delete_image(old_image[0])
    # Cover the old frame, divider and taller result bar (1px wider to hide anti-aliased edges).
    page.draw_rect(fitz.Rect(1124.25, 375, 1350.75, 544), color=None, fill=rgb(0xFFFFFF))
    page.draw_rect(fitz.Rect(748.5, 684.75, 1350.75, 738.75), color=None, fill=rgb(0xFFFFFF))

    image_file = Path(noblack_image)
    pixmap = fitz.Pixmap(str(image_file))
    image = fitz.Rect(1127.25, 376.5, 1348.5, 376.5 + 221.25 * pixmap.height / pixmap.width)
    frame = fitz.Rect(1125, 375.75, 1350, image.y1 + 0.75)
    framed_image(page, frame, image, image_file, 5.625, 0xF7F2E7, 0xE4DAC4)
    caption = ["홈에서 받는 파일 — 방 PNG·폰트 전체·큰 로고가 빠짐.",
               "개선 후 3.4MB 중 1.4MB는 홈이 뜬 뒤 받는 방 이미지"]
    divider = frame.y1 + 15.75 * len(caption) + 8.25
    page.draw_rect(fitz.Rect(1125, divider, 1350, divider + 0.75), color=None, fill=rgb(0xE4DAC4))
    lesson = divider + 17.25
    write_original_chars(page, learn_label, dy=lesson - learn_label[0]["origin"][1])
    bar = fitz.Rect(749.25, 703.5, 1350, 738)  # one line, like case 02
    page.draw_rect(bar, color=None, fill=rgb(0x1E1C18), radius=7.5 / min(bar.width, bar.height))
    write_original_chars(page, result_line[:2], dy=18)

    w.runs(page, solution["bbox"][2], solution["spans"][0]["origin"][1],
           [(" · ", MUTED, "body"), ("배치 규칙 정리", INK, "bold")], 12, 1351.5 - solution["bbox"][2])
    w.text(page, 749.25, 363, "점수는 92점이었지만 홈 첫 화면에서만 약 6MB를 받고 있어, 필요한 것만 먼저 받도록 바꿨다",
           15.75, INK, "display", 1350 - 749.25, spacing=-0.22)
    for i, text in enumerate(["홈에서 쓰지 않는 MY ROOM 방 이미지(PNG 1.9MB)와 Galmuri 폰트",
                              "전체(약 500KB)를 받았고, 로고·배경·캐릭터도 표시 크기보다 컸습니다.",
                              "외부 CDN에서 불러온 Pretendard가 첫 표시를 약 750ms 늦췄습니다."]):
        w.text(page, 749.25, 405.75 + 18 * i, text, 12, MUTED, max_width=360)
    baseline = 484.5
    for label, first, rest in [
        ("필요할 때 받기", "MY ROOM 이미지는 홈 게임이 다 그려진 뒤 미리", "받고, 바로 MY ROOM에 들어가면 그때 받음"),
        ("폰트 나누기", "자주 쓰는 글자(약 50KB)만 먼저 받고, 드문 글자가", "나오면 원본을 받아 같은 글꼴로 그림"),
        ("이미지 크기 맞추기", "로고는 WebP(12KB)로, 캐릭터 시트는", "768×512로, 홈 배경은 거의 무손실 WebP로 줄임"),
        ("외부 연결 없애기", "Pretendard를 사이트 CSS에 합쳐 외부 연결을 없앰", None),
        ("직접 정한 기준", "픽셀아트가 뭉개지지 않도록, 줄인 이미지는 전후", "화면을 4배로 확대해 픽셀 경계가 유지되는지 확인"),
    ]:
        # As in the original list, the dash hangs left and every line starts at the indent.
        w.text(page, 749.25, baseline, "—", 12, 0x2E7D52)
        w.runs(page, 766.73, baseline, [(label, INK, "bold"), (" — " + first, MUTED, "body")], 12, 360 - 17.48)
        if rest:
            baseline += 18
            w.text(page, 766.73, baseline, rest, 12, MUTED, max_width=360 - 17.48)
        baseline += 21
    for i, text in enumerate(caption):
        w.text(page, 1125, frame.y1 + 15.75 * (i + 1), text, 10.5, 0x6E665A, max_width=225)
    for i, parts in enumerate([
        [("성능 점수가 높아도 ", MUTED, "body"), ("측정 도구가 무엇을 재는지", INK, "bold")],
        [("알아야 실제 문제가 보인다는 걸 배웠습니다.", MUTED, "body")],
        [("점수 대신 전송 목록을 보고 원인을 찾았습니다.", MUTED, "body")],
    ]):
        w.runs(page, 1125, lesson + 16.5 * (i + 1), parts, 11.25, 225)
    w.text(page, result_x, 724.5, "전체 42.5% 감소, 지연 프리로드 제외 시 약 66% 감소, PageSpeed 모바일 92 → 95점 · 데스크톱 96 → 99점",
           12, 0xE9E2D2, max_width=bar.x1 - 12 - result_x)

    # 28: replace only lettering over the existing dark gradient.
    page = doc[27]
    for fragment in ["흐름을 만들고", "끝까지 개선합니다.", "+82 010-4614-5056"]:
        erase_matching(page, fragment)
    apply_erasure(page)
    w.text(page, 72, 322.5, "화면에서 서버까지,", 60, CREAM, "display", 1100)
    w.text(page, 72, 391.5, "서비스의 흐름을 설계합니다.", 60, GREEN, "display", 1100)
    w.text(page, 522.609375, 746.25, "010-4614-5056", 18, 0xE9E2D2, "mono", 350)
    review_fixes(doc, w)
    w.finish(doc)

    metadata = dict(doc.metadata)
    metadata.update(title="한재훈 포트폴리오", author="한재훈", subject=SLOGAN,
                    modDate="D:20261208000000+09'00'")
    doc.set_metadata(metadata)


def verify_review_fixes(doc, compact):
    page_text = lambda number: compact(doc[number - 1].get_text())
    def row_text(number, y, x_max=1440):
        """Glyphs on one baseline in reading order, even when written as separate objects."""
        row = [line for line in lines(doc[number - 1])
               if abs(line["spans"][0]["origin"][1] - y) < 0.01 and line["bbox"][0] < x_max]
        return compact("".join(line_text(line) for line in sorted(row, key=lambda line: line["bbox"][0])))

    assert row_text(5, 76.5) == "DEVELOPMENTPROCESS·02", "Page 5 header must read 02"
    assert row_text(1, 746.25) == "한재훈·HanJaehun", "Page 1 footer must spell the name as Han Jaehun"
    assert row_text(10, 189.75, x_max=560) == "API명세(발췌)", "Page 10 subheading must read 발췌"
    assert row_text(15, 371.25).endswith("동일시간대중복예약을저장전에쿼리로검사합"), \
        "Page 15 must describe the overlap check as a query before saving"
    overload = row_text(18, 300.75)
    assert overload == "단어하나입력당10회이상의대형쿼리가유입되어서버및DB과부하위험이있음.", \
        f"Page 18 must call the query burst an overload risk: {overload!r}"
    # The new month digit sits inside the original line, so order the header glyph by glyph.
    header = sorted((char["origin"][0], char["c"])
                    for block in doc[18].get_text("rawdict")["blocks"] for line in block.get("lines", [])
                    for span in line["spans"] for char in span["chars"] if abs(char["origin"][1] - 81.75) < 0.01)
    period = compact("".join(c for _, c in header))
    assert period.startswith("2026.09–2026.12·풀스택/1인개발"), f"Page 19 period must end in December: {period!r}"
    assert len({x for x, _ in header}) == len(header), "Page 19 header glyphs must not overlap"
    expected = {
        6: ["전자결재기안까지자동화구현", "설계패턴", "회의생성은템플릿메서드+단순팩토리,",
            "통합검색은템플릿메서드+도메인별팩토리6개로구현", "11개도메인풀스택구현"],
        18: ["자모조합으로인해", "중간요청을보내지않음", "결과", "API호출횟수80%이상감소",
             "LIKE", "차단해야함을깨달았고"],
        25: ["백엔드512MB(JVM힙최대220MB)·", "웹서버(Caddy)96MB", "로나눠컨테이너마다한도를정했습니다."],
        27: ["Spring없이ServletFrontController패턴으로만든5인팀의영화정보·커뮤니티웹서비스",
             "—이중장르기반추천,관리자통계대시보드,관리자영화관리담당", "관리자통계대시보드구현(7·30·90·365일",
             "DAILY_VISIT테이블로일별방문자추이를쌓아Chart.js로시각화)",
             "교육과정에서배운FrontController패턴을팀프로젝트에적용하며,요청이FrontController",
             "→Action→Service→DAO로흐르는과정을따라가Spring이대신해주는일을이해했습니다."],
    }
    for number, phrases in expected.items():
        for phrase in phrases:
            assert phrase in page_text(number), f"Expected page {number} text missing: {phrase}"

    def baseline(number, text):
        found = [line for line in lines(doc[number - 1]) if compact(line_text(line)) == compact(text)]
        assert len(found) == 1, f"Page {number}: expected one line '{text}'"
        return found[0]["bbox"][0], found[0]["spans"][0]["origin"][1]

    # Page 4 rows wrap like the browser: TypeScript beside HTML/CSS, Playwright alone below.
    assert abs(baseline(4, "TypeScript")[1] - baseline(4, "HTML/CSS")[1]) < 0.01
    assert baseline(4, "TypeScript")[0] > baseline(4, "HTML/CSS")[0] + 100
    assert abs(baseline(4, "Playwright")[0] - baseline(4, "HTML/CSS")[0]) < 0.01
    # Page 18 reads 해결 → 결과 → 배운 점 inside the card.
    solved, result, learned = (baseline(18, label)[1] for label in ["해결", "결과", "배운 점"])
    assert solved < result < learned < 719.25, "Page 18 headings out of order"
    # Page 27: the code chips are gone and the lesson box grew upward around two lines.
    # New lettering is drawn as outlines too, so look for the chips' own fill and border colours.
    chip_colours = {(0x2C, 0x29, 0x24), (0x3C, 0x37, 0x2F)}
    to_rgb = lambda c: c and tuple(round(v * 255) for v in c)
    assert not [d for d in drawings_in(doc[26], fitz.Rect(670, 320, 1260, 356))
                if to_rgb(d.get("fill")) in chip_colours or to_rgb(d.get("color")) in chip_colours], \
        "Page 27 code chips remain"
    assert abs(baseline(27, "배운 점")[1] - 670.5) < 0.01, "Page 27 lesson label must move up one line"
    pix = doc[26].get_pixmap(dpi=36)  # half scale: (500, 300) is the empty area under the tech stack
    assert max(pix.pixel(500, 300)) < 0x30, "Page 27 lost its dark background"
    assert any(abs(d["rect"].y0 - 640.125) < 0.01 and d.get("fill") for d in doc[26].get_drawings()), \
        "Page 27 lesson box must start at 640.125pt"


def verify(doc):
    assert len(doc) == 28, "The current portfolio must retain all 28 pages"
    assert doc.metadata["title"] == "한재훈 포트폴리오"
    compact = lambda s: re.sub(r"\s+", "", s)
    all_text = compact("\n".join(page.get_text() for page in doc))
    for phrase in ["검색 API 호출 80% 감소 · 초기 전송량 66% 감소 · 4인 팀 AA · 의뢰부터 운영까지 1인 개발",
                   "4인 팀의 AA로 협업 가이드를 작성해 공통 응답·예외 처리·Git 규칙을 정했습니다.",
                   "Redmine", "1:N 관계",
                   "widgets/attendance", "/api/reservation/{rsrvId}", "DELETE",
                   "JUnit 162개", "Playwright 779개", "순수 함수 검사", "010-4614-5056",
                   "초안과 게시본을 분리하고, 동시 수정 충돌과", "사용 중인 파일 삭제를 막았습니다."]:
        assert compact(phrase) in all_text, f"Expected PDF text missing: {phrase}"
    for phrase in ["Readmine", "괸계", "+82 010", "JUnit 152개", "Playwright 757개", "widgets/{type}", "/api/reservations/{id}",
                   "MyCrewSoft PR: 2026.11.11", "그렇게 만든 장치입니다.", "(바뀐 내용은 예시)",
                   "HAN JAE HUN", "Bootstrap", "팩토리 메서드", "10개 이상 도메인", "API 명세 (양식)",
                   "자모음 합성", "물리적으로 차단", "80% 이상 절감", "384MB", "DB 쿼리 레벨에서 차단",
                   "MVC 패턴 직접 구현", "TMDB API 배치 수집", "내부 동작 원리를 직접 구현",
                   "PR 136개", "자동화 검증 941개", "협업 가이드 19장", "19장의 협업 가이드", "2026.09 – 2026.11", "과부하를 유발함", "첫 화면 전송량"]:
        assert compact(phrase) not in all_text, f"Outdated PDF text remains: {phrase}"
    verify_review_fixes(doc, compact)
    noblack = compact(doc[25].get_text())
    solution = [line for line in lines(doc[25]) if "상세 화면 역할 분리" in line_text(line)]
    addition = [line for line in lines(doc[25]) if compact(line_text(line)) == "·배치규칙정리"]
    assert len(solution) == 1 and len(addition) == 1, "Case 01 needs one fix line and one added fix"
    assert abs(addition[0]["bbox"][0] - solution[0]["bbox"][2]) < 0.5, "The added fix must continue the case 01 line"
    assert abs(addition[0]["spans"][0]["origin"][1] - solution[0]["spans"][0]["origin"][1]) < 0.01
    for phrase in ["점수는 92점이었지만 홈 첫 화면에서만 약 6MB를 받고 있어, 필요한 것만 먼저 받도록 바꿨다",
                   "외부 연결 없애기", "측정 도구가 무엇을 재는지",
                   "전체 42.5% 감소, 지연 프리로드 제외 시 약 66% 감소, PageSpeed 모바일 92 → 95점 · 데스크톱 96 → 99점",
                   "전체(약 500KB)", "자주 쓰는 글자(약 50KB)"]:
        assert compact(phrase) in noblack, f"Expected page 26 text missing: {phrase}"
    for phrase in ["대표가 관리자 화면을 어려워해", "3단계 등록", "MY ROOM 자리", "관리자 화면의 사용자는", "운영 제품 9개",
                   "2026.12.07", "5.8MB", "493KB", "48KB"]:
        assert compact(phrase) not in noblack, f"Outdated page 26 text remains: {phrase}"
    for number in [1, 3, 6, 8, 10, 13, 14, 15, 18, 19, 24, 25, 26, 27, 28]:
        added = [span for span in doc[number - 1].get_texttrace()
                 if "Pretendard" in span["font"] or "JetBrains" in span["font"]]
        assert added and all(span["type"] == 3 for span in added), \
            f"Page {number}: new lettering must be outlines under invisible text"
    sizes = [(image[2], image[3]) for image in doc[25].get_images(full=True)]
    assert (2056, 797) in sizes and (1516, 858) not in sizes, "Page 26 must show the payload figure, not the admin screenshot"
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
    parser.add_argument("--noblack-image", type=Path, help="JPEG copy of the site's payload comparison (MuPDF cannot read WebP)")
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
    noblack_image = args.noblack_image or args.repo / "scripts/pdf-assets/noblack-payload-before-after.jpg"
    update(doc, Writer(font_dir, mono_font), noblack_image)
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
