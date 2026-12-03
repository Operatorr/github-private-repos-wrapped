import base64
import io
from calendar import day_name, month_name
from collections import Counter
from datetime import date, timedelta
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont, ImageOps

INK, PAPER, PINK, LIME = "#101011", "#f6f4ed", "#ff4dae", "#d7ff36"
BLUE, ORANGE, LILAC, GREEN = "#323aff", "#ff701d", "#c9b7fc", "#39d558"


@lru_cache(maxsize=256)
def font(size, mono):
    names = (
        ["Menlo.ttc", "DejaVuSansMono.ttf", "consola.ttf"]
        if mono
        else ["Arial Bold.ttf", "DejaVuSans-Bold.ttf", "arialbd.ttf"]
    )
    for name in names:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default(size=size)


class Card:
    def __init__(self, bg, fg, year, index, brand):
        self.im = Image.new("RGB", (1080, 1920), bg)
        self.d = ImageDraw.Draw(self.im)
        self.bg, self.fg = bg, fg
        for i in range(9):
            self.box(24 + i * 55, 23, 49, 4, fg if i <= index else self.tint(0.22), 2)
        self.box(32, 54, 15, 15, fg, 4)
        self.text(58, 52, brand, 15, mono=True)
        self.text(461, 52, year, 15, mono=True)

    def tint(self, ratio):
        from PIL.ImageColor import getrgb

        return tuple(
            round(a * (1 - ratio) + b * ratio)
            for a, b in zip(getrgb(self.bg), getrgb(self.fg))
        )

    def box(self, x, y, w, h, color, r=0):
        self.d.rounded_rectangle(
            tuple(round(v * 2) for v in (x, y, x + w, y + h)), r * 2, fill=color
        )

    def text(self, x, y, value, size, color=None, width=476, mono=False, outline=False):
        s = str(value)
        f = font(size * 2, mono)
        while f.getlength(s) > width * 2 and size > 4:
            size -= 1
            f = font(size * 2, mono)
        self.d.text(
            (x * 2, y * 2),
            s,
            font=f,
            anchor="lt",
            fill=self.bg if outline else color or self.fg,
            stroke_width=2 if outline else 0,
            stroke_fill=self.fg,
        )

    def tile(self, x, y, w, h, bg, fg, label, value):
        self.box(x, y, w, h, bg, 19)
        self.text(x + 15, y + 18, label, 13, fg, w - 30, True)
        self.text(x + 15, y + h * 0.47, value, int(h * 0.34), fg, w - 30)


def render(data, dest):
    year = data["year"]
    combined = any(a.startswith("bitbucket.org/") for a in data["accounts"])
    brand = "GIT WRAPPED" if combined else "GITHUB WRAPPED"
    days = Counter(date.fromisoformat(c["date"][:10]) for c in data["commits"])
    months, weekdays = Counter(), Counter()
    longest = run = 0
    previous = end = None
    for day, n in sorted(days.items()):
        months[day.month] += n
        weekdays[day.weekday()] += n
        run = run + 1 if previous and day - previous == timedelta(days=1) else 1
        if run > longest:
            longest, end = run, day
        previous = day
    best = max(months, key=months.get, default=0)
    peak = max(weekdays, key=weekdays.get, default=-1)
    month = month_name[best] or "—"
    weekday = day_name[peak] if peak >= 0 else "—"
    langs = Counter()
    for repo in data["repositories"]:
        langs.update(repo["languages"])
    ranked = langs.most_common(5)
    total = f"{sum(days.values()):,}"
    repos = len(data["repositories"])
    top = ranked[0][0] if ranked else "—"

    def save(c, name):
        c.im.save(dest / (name + ".png"))

    def heat(c, y, dark, bright):
        first = date(year, 1, 1)
        start = first - timedelta(days=first.weekday())
        for i in range((date(year, 12, 31) - start).days + 1):
            day = start + timedelta(days=i)
            if day >= first:
                c.box(
                    32 + i // 7 * 9,
                    y + i % 7 * 9,
                    7,
                    7,
                    bright if days[day] else dark,
                    2,
                )

    c = Card(BLUE, PAPER, year, 0, brand)
    c.text(32, 173, "LONGEST STREAK", 17, LIME, mono=True)
    c.text(32, 229, "You kept showing up.", 42)
    c.text(24, 316, longest, 245, LIME, 492)
    c.text(32, 560, "days straight.", 68)
    for i in range(14):
        c.box(i * 42 - 18, 700, 35, 35, LIME if i < longest else c.tint(0.18), 6)
    if end:
        start = end - timedelta(days=longest - 1)
        c.text(32, 874, f"{start:%b %d}  →  {end:%b %d}".upper(), 20, mono=True)
    c.text(32, 909, "YOUR BEST RUN", 14, mono=True)
    save(c, "01-streak")

    c = Card(PINK, INK, year, 1, brand)
    for i in range(3):
        c.text(-28, 145 + i * 80, "git commit git commit", 78, width=860, outline=True)
    c.text(32, 483, "TOTAL COMMITS", 18, mono=True)
    c.text(24, 548, total, 153, width=492)
    c.text(32, 736, "Typing, clicking, shipping.", 38)
    c.text(32, 803, f"Across {repos} repositories.", 24)
    c.box(-30, 909, 183, 100, INK, 18)
    c.box(-39, 901, 183, 100, ORANGE, 18)
    save(c, "02-commits")

    c = Card(ORANGE, INK, year, 2, brand)
    c.text(32, 170, "MOST PRODUCTIVE MONTH", 17, mono=True)
    c.text(32, 230, "Your moment was", 44)
    c.text(28, 320, month, 95)
    c.text(32, 442, f"{months[best]:,} commits", 28)
    for i in range(1, 13):
        x = 32 + (i - 1) * 40
        height = round(9 * months[i] / max(months.values())) if best else 0
        if months[i]:
            height = max(1, height)
        for j in range(height):
            c.box(
                x,
                858 - j * 37,
                32,
                32,
                LILAC
                if i == best and j == height - 1
                else INK
                if i == best
                else c.tint(0.27),
                5,
            )
        c.text(x + 9, 908, month_name[i][0], 14, mono=True)
    save(c, "03-month")

    c = Card(LILAC, INK, year, 3, brand)
    c.text(32, 151, "PEAK PERFORMANCE DAY", 17, mono=True)
    c.text(32, 206, "One day stood out.", 44)
    for i, name in enumerate(day_name):
        c.text(32, 323 + i * 72, name, 64 if i == peak else 54, outline=i != peak)
    c.text(
        32,
        886,
        f"{weekdays[peak]:,} commits on {weekday}s." if days else "A fresh calendar.",
        23,
    )
    save(c, "04-weekday")

    c = Card(PAPER, INK, year, 4, brand)
    c.text(32, 158, "TOP LANGUAGES", 17, mono=True)
    c.text(32, 219, "Your code spoke.", 53)
    c.box(32, 351, 476, 190, INK, 24)
    c.text(55, 376, "01", 66, LIME)
    c.text(55, 466, top, 47, PAPER, 425)
    if ranked:
        c.text(
            366,
            382,
            f"{ranked[0][1] / langs.total():.0%} OF BYTES",
            13,
            LIME,
            mono=True,
        )
    for i, (name, n) in enumerate(ranked[1:], 2):
        y = 575 + (i - 2) * 71
        c.text(32, y, f"{i:02}", 26)
        c.text(104, y, name, 29, width=290)
        c.text(449, y, f"{n / langs.total():.0%}", 17)
        c.box(32, y + 47, 476, 1, INK)
    c.text(32, 919, "LANGUAGE BYTES IN ACTIVE GITHUB REPOSITORIES", 13, mono=True)
    save(c, "05-languages")

    metrics = [
        ("COMMITS", total),
        ("DAY STREAK", longest),
        ("BEST MONTH", month),
        ("BEST DAY", weekday),
        ("PEAK DAY COMMITS", max(days.values(), default=0)),
        ("REPOSITORIES", repos),
        ("TOP LANGUAGE", top),
    ]
    c = Card(BLUE, PAPER, year, 5, brand)
    title_x = 32
    if data.get("avatar_jpeg"):
        with Image.open(io.BytesIO(base64.b64decode(data["avatar_jpeg"]))) as image:
            photo = ImageOps.fit(
                image.convert("RGB"), (216, 216), method=Image.Resampling.LANCZOS
            )
        mask = Image.new("L", photo.size)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, 215, 215), radius=39, fill=255)
        c.im.paste(photo, (64, 202), mask)
        title_x = 160
    c.text(title_x, 119, f"My {year}", 67, width=508 - title_x)
    c.text(title_x + 3, 185, "YEAR IN CODE", 12, mono=True)

    c.box(32, 235, 273, 222, PINK, 22)
    c.text(48, 253, "COMMITS", 14, INK, mono=True)
    c.text(46, 298, total, 76, INK, 242)
    for i in range(12):
        n = months[i + 1]
        h = max(3, round(49 * n / max(1, months[best])))
        c.box(48 + i * 20, 439 - h, 16, h, INK if i + 1 == best else "#ad3678", 2)

    c.box(315, 235, 193, 222, PAPER, 22)
    c.text(331, 253, "STREAK", 14, INK, mono=True)
    c.text(329, 293, longest, 72, INK, 160)
    c.text(331, 366, "days in a row", 19, INK)
    if end:
        # One mini bar per day of the longest run, scaled to its busiest day.
        start = end - timedelta(days=longest - 1)
        counts = [days[start + timedelta(days=i)] for i in range(longest)]
        # Bin unusually long runs to keep bars readable at story size.
        bins = min(longest, 20)
        peaks = [
            max(counts[i * longest // bins : (i + 1) * longest // bins])
            for i in range(bins)
        ]
        step = min(17, 160 / bins)
        for i, n in enumerate(peaks):
            h = max(4, round(30 * n / max(peaks)))
            c.box(331 + i * step, 439 - h, step - 2, h, INK, 2)

    c.tile(32, 469, 174, 132, LILAC, INK, "BEST MONTH", month)
    c.tile(216, 469, 135, 132, ORANGE, INK, "BEST DAY", weekday[:3])
    c.tile(361, 469, 147, 132, INK, PAPER, "REPOSITORIES", repos)
    c.text(32, 632, "GITHUB LANGUAGES", 14, mono=True)
    c.text(260, 621, top, 30, width=248)
    colors = (PINK, PAPER, LILAC, ORANGE, INK)
    c.box(32, 667, 476, 18, "#777cff", 4)
    x = 32
    for i, (name, n) in enumerate(ranked):
        share = n / langs.total()
        width = 476 * share
        c.box(x, 667, width, 18, colors[i])
        x += width
    legend = [(name, n, colors[i]) for i, (name, n) in enumerate(ranked)]
    other = langs.total() - sum(n for _, n in ranked)
    if other:
        legend.append(("Other", other, "#777cff"))
    for i, (name, n, color) in enumerate(legend):
        x, y = 32 + i % 3 * 160, 706 + i // 3 * 26
        c.box(x, y + 1, 10, 10, color, 2)
        c.text(x + 16, y, f"{name} {n / langs.total():.0%}", 13, width=139)
    c.text(32, 796, "COMMIT CALENDAR", 14, mono=True)
    heat(c, 830, "#535bfa", LIME)
    c.text(32, 913, "JAN", 12, mono=True)
    c.text(482, 913, "DEC", 12, mono=True)
    save(c, "06-bento")

    c = Card(GREEN, INK, year, 6, brand)
    c.text(32, 134, f"My {year}", 76)
    heat(c, 257, c.tint(0.12), INK)
    c.text(32, 379, "TOP LANGUAGES", 15, mono=True)
    c.text(286, 379, "PEAK MOMENTS", 15, mono=True)
    for i, (name, _) in enumerate(ranked):
        c.text(32, 420 + i * 40, name, 25, width=238)
    c.text(286, 419, month, 29, width=218)
    c.text(286, 466, weekday, 29, width=218)
    for i, (label, val) in enumerate([metrics[0], metrics[1], metrics[5]]):
        y = 652 + i * 87
        c.box(32, y, 476, 2, INK)
        c.text(32, y + 37, label, 15, mono=True)
        c.text(287, y + 15, val, 48, width=212)
    save(c, "07-poster")

    c = Card(INK, PAPER, year, 7, brand)
    c.text(32, 139, "This year I shipped", 43)
    c.text(24, 215, total, 154, LIME, width=490)
    c.text(32, 382, "commits.", 64)
    for i, (label, val) in enumerate(metrics[1:]):
        bright = i in (0, 5)
        x, y = 32 + i % 2 * 242, 487 + i // 2 * 104
        c.box(x, y, 234, 96, LIME, 12)
        if not bright:
            c.box(x + 2, y + 2, 230, 92, INK, 11)
        c.text(x + 12, y + 12, label, 13, INK if bright else LIME, mono=True)
        c.text(x + 12, y + 48, val, 33, INK if bright else PAPER, 208)
    heat(c, 855, "#2b301c", LIME)
    save(c, "08-headline")

    c = Card("#181c21", PAPER, year, 8, brand)
    c.text(32, 140, "Year in code", 64)
    c.box(32, 280, 476, 142, "#252c32", 20)
    heat(c, 306, "#343e43", "#56dc91")
    c.text(48, 383, f"{total} commits in {year}", 17)
    for i, (label, val) in enumerate(
        metrics[1:] + [metrics[0], ("ACCOUNTS", len(data["accounts"]))]
    ):
        c.tile(
            32 + i % 2 * 242, 455 + i // 2 * 112, 234, 104, "#2b3238", PAPER, label, val
        )
    save(c, "09-dashboard")
