"""デジタル庁デザインシステムに沿った画像づくり。

config.json に "design": "dads" があるアカウント用(グリーンエイジ、マンマチャオ)。
考え方:
- 文字は写真に直接のせず、白い板の上に濃い色で書く(どんな写真でもコントラスト4.5:1以上)
- 書体は Noto Sans JP(見出し700、本文400)
- 余白は24px(Webの8pxの3倍)の倍数、角丸は48px(16pxの3倍)
- 本文と店舗名は48px以上(Webの16pxの3倍)
色は公式のデザイントークン(@digital-go-jp/design-tokens)の値。
"""
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

WHITE = "#ffffff"
GRAY_900 = "#1a1a1a"  # 見出し
GRAY_800 = "#333333"  # 本文

MARGIN = 72      # 画像の端から板まで(リールのズームで切れない幅)
PADDING = 48     # 板の中の左右の余白
PADDING_Y = 32   # 板の中の上下の余白(写真を隠しすぎないよう控えめ)
RADIUS = 48
HEAD_MAX, HEAD_ONE_LINE_MIN, HEAD_MIN = 96, 80, 64
BODY = 48
NO_LINE_START = "。、，．,.!?！？」』）)ー"

WINDOWS_FONT = Path("C:/Windows/Fonts/NotoSansJP-VF.ttf")  # 手元で試すとき用


def font(size, weight):
    """Noto Sans JP を読み込む。weight は "Regular" か "Bold"。"""
    try:
        out = subprocess.run(
            ["fc-match", "-f", "%{file}|%{index}", f"Noto Sans CJK JP:style={weight}"],
            capture_output=True, text=True, timeout=10,
        ).stdout.strip()
        path, _, index = out.partition("|")
        if "NotoSansCJK" in path and Path(path).exists():
            return ImageFont.truetype(path, size, index=int(index or 0))
    except (OSError, subprocess.SubprocessError):
        pass
    if WINDOWS_FONT.exists():
        f = ImageFont.truetype(str(WINDOWS_FONT), size)
        f.set_variation_by_name(weight)
        return f
    raise SystemExit("[エラー] Noto Sans JP が見つかりません")


def wrap(text, f, max_width):
    lines = []
    for paragraph in text.split("\n"):
        current = ""
        for ch in paragraph:
            if current and ch not in NO_LINE_START and f.getlength(current + ch) > max_width:
                lines.append(current)
                current = ch
            else:
                current += ch
        lines.append(current)
    return lines


def fit_headline(headline, max_width, max_height):
    """見出しの大きさを決める。まず、指定された改行のまま入る大きさを探し、無理なら折り返す。"""
    for size in range(HEAD_MAX, HEAD_ONE_LINE_MIN - 1, -4):
        f = font(size, "Bold")
        lines = headline.split("\n")
        if all(f.getlength(line) <= max_width for line in lines) and len(lines) * size * 1.4 <= max_height:
            return f, lines, int(size * 1.4)
    for size in range(HEAD_ONE_LINE_MIN, HEAD_MIN - 1, -4):
        f = font(size, "Bold")
        lines = wrap(headline, f, max_width)
        if len(lines) * size * 1.4 <= max_height:
            break
    return f, lines, int(size * 1.4)


def wrap_body(text, f, max_width):
    """補足の折り返し。2行に分けるときは、なるべく「、」「。」の後ろで切る。"""
    if "\n" not in text and f.getlength(text) > max_width:
        for i, ch in enumerate(text[:-1]):
            if ch in "、。" and f.getlength(text[:i + 1]) <= max_width and f.getlength(text[i + 1:]) <= max_width:
                return [text[:i + 1], text[i + 1:]]
    return wrap(text, f, max_width)


def render(headline, subtext, out_path, size, key_color, footer, photo=None, top=48, foot_bottom=120):
    """top は上の板の位置、foot_bottom は店舗名の位置(どちらも画像の端からのpx)。"""
    width, height = size
    if photo:
        img = ImageOps.exif_transpose(Image.open(photo)).convert("RGB")
        img = ImageOps.fit(img, (width, height), method=Image.LANCZOS)
    else:
        img = Image.new("RGB", (width, height), key_color)
    draw = ImageDraw.Draw(img)

    # 上の板(見出しと補足)。見出しの大きさは補足に左右されない(リールの2場面でそろえるため)
    text_width = width - (MARGIN + PADDING) * 2
    head_font, head_lines, head_gap = fit_headline(headline, text_width, int(height * 0.22))
    if width > height:  # 横長(Google用)は、入るなら見出しを1行にして板を低くする
        one_line = headline.replace("\n", "")
        small = font(HEAD_MIN, "Bold")
        if small.getlength(one_line) <= text_width:
            head_font, head_lines, head_gap = small, [one_line], int(HEAD_MIN * 1.4)
    sub_font = font(BODY, "Regular")
    sub_lines = wrap_body(subtext, sub_font, text_width) if subtext.strip() else []
    sub_gap = int(BODY * 1.5)

    panel_height = PADDING_Y * 2 + len(head_lines) * head_gap
    if sub_lines:
        panel_height += 16 + len(sub_lines) * sub_gap
    draw.rounded_rectangle([MARGIN, top, width - MARGIN, top + panel_height], radius=RADIUS, fill=WHITE)

    x = MARGIN + PADDING
    y = top + PADDING_Y
    # 板の左側のキーカラーの線(お店の色)
    draw.rounded_rectangle([MARGIN + 20, y + 16, MARGIN + 32, top + panel_height - PADDING_Y - 16], radius=6, fill=key_color)
    # anchor="lm" は行の中央に文字を置く指定(書体が違っても上下がそろう)
    for line in head_lines:
        draw.text((x, y + head_gap / 2), line, font=head_font, fill=GRAY_900, anchor="lm")
        y += head_gap
    if sub_lines:
        y += 16
        for line in sub_lines:
            draw.text((x, y + sub_gap / 2), line, font=sub_font, fill=GRAY_800, anchor="lm")
            y += sub_gap

    # 下の店舗名(キーカラーの板に白い文字)
    foot_lines = [line for line in ([footer] if isinstance(footer, str) else footer) if line]
    if foot_lines:
        foot_font = font(BODY, "Bold")
        foot_gap = int(BODY * 1.5)
        box_width = max(foot_font.getlength(line) for line in foot_lines) + PADDING * 2
        box_height = foot_gap * len(foot_lines) + 48
        bottom = height - max(64, foot_bottom - 56)
        draw.rounded_rectangle(
            [(width - box_width) / 2, bottom - box_height, (width + box_width) / 2, bottom],
            radius=24, fill=key_color,
        )
        for i, line in enumerate(foot_lines):
            center = bottom - box_height + 24 + foot_gap * (i + 0.5)
            draw.text((width / 2, center), line, font=foot_font, fill=WHITE, anchor="mm")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, "JPEG", quality=92)
