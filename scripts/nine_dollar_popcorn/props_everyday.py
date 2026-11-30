"""Receipt Noir props: brand, food, everyday products, people and symbols (512x512 each)."""

from __future__ import annotations

import math

from kit import (BLUE, BLUE_D, BLUE_L, BUTTER, BUTTER_D, BUTTER_L, CREAM, GLINT, GREEN, GREEN_D,
                 INK, KRAFT, KRAFT_D, PAPER, PAPER_D, RED, RED_D, ROSE, SLATE, SOFT, STEEL,
                 STEEL_L, circ, ell, group, line, path, poly, rect, text)
from registry import prop

BUCKET = "M230,360 L570,360 L527,688 Q525,702 512,702 L288,702 Q275,702 273,688 Z"
KERNELS = [
    (345, 180, 46, BUTTER), (415, 160, 52, BUTTER_L), (478, 190, 42, BUTTER),
    (298, 250, 50, BUTTER_L), (372, 228, 58, BUTTER), (448, 232, 56, BUTTER_L),
    (514, 258, 46, BUTTER),
    (262, 322, 46, BUTTER), (334, 302, 56, BUTTER_L), (410, 294, 60, BUTTER),
    (486, 304, 54, BUTTER_L), (546, 324, 44, BUTTER),
]


def brand_mark(badge: bool = True) -> str:
    """The channel mark in its native 800x800 space (bucket, popcorn, optional $9 badge)."""
    stripes = "".join(
        poly([(230 + i * 340 / 7, 360), (230 + (i + 1) * 340 / 7, 360),
              (273 + (i + 1) * 254 / 7, 702), (273 + i * 254 / 7, 702)], RED if i % 2 == 0 else CREAM)
        for i in range(7))
    kernels = "".join(
        circ(cx, cy, r, tone, stroke=BUTTER_D, stroke_width=5)
        + circ(round(cx - r * 0.3, 1), round(cy - r * 0.32, 1), round(r * 0.24, 1), GLINT, opacity=0.85)
        for cx, cy, r, tone in KERNELS)
    seal = ""
    if badge:
        seal = (circ(400, 538, 98, INK) + circ(400, 538, 98, "none", stroke=BUTTER, stroke_width=7)
                + text("$9", 118, 400, 579, BUTTER, font="bold"))
    return (kernels + f'<clipPath id="bucket"><path d="{BUCKET}"/></clipPath>'
            + group(stripes + rect(216, 360, 368, 46, "#000", opacity=0.16),
                    clip_path="url(#bucket)")
            + rect(216, 338, 368, 40, CREAM, 14) + rect(216, 366, 368, 12, RED_D, 6, opacity=0.35)
            + seal)


@prop("popcorn", "brand", "The channel mascot: striped bucket with the $9 badge. The overpriced thing.")
def popcorn() -> str:
    return group(brand_mark(), "translate(256 262) scale(0.74) translate(-400 -404)")


@prop("popcorn_plain", "brand", "Popcorn bucket without the badge. Use when a price label is drawn by code.")
def popcorn_plain() -> str:
    return group(brand_mark(badge=False), "translate(256 262) scale(0.74) translate(-400 -404)")


@prop("soda_cup", "food", "Fountain drink with a straw. Concessions, cheap-to-make drinks, upsells.")
def soda_cup() -> str:
    return (group(rect(238, 40, 22, 190, BUTTER, 8) + rect(238, 70, 22, 24, RED) + rect(238, 126, 22, 24, RED),
                  "rotate(14 250 230)")
            + poly([(136, 190), (376, 190), (346, 450), (166, 450)], RED)
            + poly([(149, 290), (363, 290), (355, 360), (157, 360)], CREAM)
            + poly([(316, 190), (376, 190), (346, 450), (306, 450)], RED_D, opacity=0.5)
            + rect(116, 150, 280, 46, CREAM, 14) + rect(116, 182, 280, 14, PAPER_D, 7)
            + rect(156, 126, 200, 30, PAPER, 12))


@prop("hot_dog", "food", "Hot dog with mustard. Loss leaders, food-court pricing, combo deals.")
def hot_dog() -> str:
    return (rect(66, 250, 380, 130, KRAFT_D, 65) + rect(66, 236, 380, 120, KRAFT, 60)
            + rect(40, 200, 432, 90, RED_D, 45) + rect(40, 200, 432, 70, RED, 40)
            + path("M90,236 q26,-34 52,0 t52,0 t52,0 t52,0 t52,0 t52,0", stroke=BUTTER,
                   stroke_width=18, stroke_linecap="round")
            + ell(150, 316, 60, 10, GLINT, opacity=0.25))


@prop("ticket", "food", "Admission ticket. Cinemas, concerts, events, the entry price.")
def ticket() -> str:
    return (group(path("M76,156 H436 Q456,156 456,176 V222 A34,34 0 0 0 456,290 V336 Q456,356 436,356 "
                       "H76 Q56,356 56,336 V290 A34,34 0 0 0 56,222 V176 Q56,156 76,156 Z", BUTTER)
                  + rect(92, 186, 328, 140, "none", 10, stroke=BUTTER_D, stroke_width=6)
                  + text("ADMIT", 64, 256, 250, INK) + text("ONE", 64, 256, 312, RED),
                  "rotate(-10 256 256)"))


@prop("clapperboard", "food", "Film clapperboard. The movie business, studios, entertainment.")
def clapperboard() -> str:
    stripes = "".join(poly([(86 + i * 70, 150), (126 + i * 70, 150), (96 + i * 70, 206), (56 + i * 70, 206)],
                           CREAM) for i in range(6))
    return (group(rect(56, 150, 400, 56, INK, 8) + stripes, "rotate(-10 56 206)")
            + rect(56, 206, 400, 250, SLATE, 14) + rect(56, 206, 400, 56, INK, 8)
            + line(96, 320, 416, 320, STEEL, 6) + line(96, 380, 416, 380, STEEL, 6)
            + line(226, 286, 226, 430, STEEL, 6) + rect(96, 222, 120, 24, CREAM, 6))


@prop("cinema_screen", "food", "Cinema screen with curtains and seats. The theater, the audience.")
def cinema_screen() -> str:
    seats = "".join(rect(76 + i * 62, 396, 50, 70, RED_D, 14) for i in range(6))
    return (rect(86, 96, 340, 230, PAPER, 8) + rect(86, 96, 340, 230, BUTTER_L, 8, opacity=0.25)
            + path("M46,66 H146 Q110,200 126,346 H46 Z", RED) + path("M466,66 H366 Q402,200 386,346 H466 Z", RED)
            + rect(36, 50, 440, 34, RED_D, 10) + seats + rect(56, 440, 400, 30, INK))


@prop("coffee_cup", "food", "Takeaway coffee cup. Daily small purchases, cafes, the latte markup.")
def coffee_cup() -> str:
    return (path("M206,70 q-24,26 0,50", stroke=STEEL_L, stroke_width=10, stroke_linecap="round", opacity=0.6)
            + path("M276,56 q-24,30 0,60", stroke=STEEL_L, stroke_width=10, stroke_linecap="round", opacity=0.6)
            + poly([(146, 190), (366, 190), (336, 460), (176, 460)], CREAM)
            + poly([(156, 270), (356, 270), (344, 376), (168, 376)], KRAFT)
            + poly([(316, 190), (366, 190), (336, 460), (300, 460)], PAPER_D, opacity=0.7)
            + rect(126, 150, 260, 46, SLATE, 14) + rect(156, 128, 200, 30, SLATE, 12)
            + circ(256, 322, 30, KRAFT_D))


@prop("burger", "food", "Hamburger. Fast food, franchise economics, value menus.")
def burger() -> str:
    seeds = "".join(ell(x, y, 12, 6, CREAM, transform=f"rotate({r} {x} {y})")
                    for x, y, r in ((186, 150, 20), (256, 122, 0), (326, 150, -20), (220, 190, -10),
                                    (300, 192, 12)))
    return (path("M76,250 Q76,90 256,90 Q436,90 436,250 Z", KRAFT) + seeds
            + path("M56,266 q25,34 50,0 t50,0 t50,0 t50,0 t50,0 t50,0 t50,0 t50,0 V290 H56 Z", GREEN)
            + poly([(76, 286), (436, 286), (386, 344), (316, 300)], BUTTER)
            + rect(66, 300, 380, 60, RED_D, 26) + rect(76, 372, 360, 70, KRAFT, 30)
            + rect(76, 372, 360, 22, KRAFT_D, 11, opacity=0.5))


@prop("printer", "everyday", "Office printer. The cheap device that sells expensive refills.")
def printer() -> str:
    return (rect(146, 56, 220, 150, PAPER, 6) + rect(176, 90, 160, 10, STEEL, 5)
            + rect(176, 120, 120, 10, STEEL, 5)
            + rect(56, 196, 400, 190, STEEL_L, 26) + rect(56, 196, 400, 60, STEEL, 26)
            + rect(96, 290, 320, 30, INK, 10) + circ(396, 236, 12, GREEN) + circ(356, 236, 12, BUTTER)
            + rect(126, 306, 260, 150, PAPER, 6) + rect(156, 346, 200, 10, STEEL, 5)
            + rect(156, 376, 150, 10, STEEL, 5) + rect(156, 406, 180, 10, STEEL, 5))


@prop("ink_cartridge", "everyday", "Three ink cartridges. Refills, razor-and-blades pricing, consumables.")
def ink_cartridge() -> str:
    body = ""
    for index, color in enumerate((BLUE, RED, BUTTER)):
        x = 76 + index * 124
        body += (rect(x, 150, 104, 270, SLATE, 12) + rect(x, 150, 104, 44, INK, 12)
                 + rect(x + 14, 230, 76, 120, color, 8) + rect(x + 34, 420, 36, 30, STEEL, 6)
                 + path(f"M{x + 52},262 q-22,34 0,50 q22,-16 0,-50 Z", GLINT, opacity=0.55))
    return body


@prop("mattress", "everyday", "Bed with a mattress. Furniture retail, big-ticket markups.")
def mattress() -> str:
    dots = "".join(circ(126 + col * 66, 300 + row * 34, 6, PAPER_D) for row in range(2) for col in range(5))
    return (rect(56, 150, 50, 290, KRAFT_D, 12) + rect(406, 220, 50, 220, KRAFT_D, 12)
            + rect(56, 350, 400, 60, KRAFT, 10) + rect(76, 270, 360, 90, CREAM, 26) + dots
            + rect(96, 226, 130, 60, PAPER, 26) + rect(96, 264, 130, 22, PAPER_D, 11, opacity=0.6)
            + rect(76, 410, 30, 44, KRAFT_D, 6) + rect(406, 410, 30, 44, KRAFT_D, 6))


@prop("smartphone", "everyday", "Phone with apps. Free apps, subscriptions, attention as the product.")
def smartphone() -> str:
    colors = (RED, BUTTER, GREEN, BLUE, CREAM, ROSE, BLUE_L, KRAFT, GREEN_D)
    apps = "".join(rect(172 + (i % 3) * 60, 140 + (i // 3) * 64, 46, 46, colors[i], 12) for i in range(9))
    return (rect(136, 36, 240, 440, SLATE, 40) + rect(150, 50, 212, 412, INK, 30)
            + rect(160, 96, 192, 330, BLUE_D, 12) + apps + rect(226, 62, 60, 14, SLATE, 7)
            + rect(216, 438, 80, 10, STEEL, 5))


@prop("microphone", "everyday", "Stage microphone. Concerts, performers, live events.")
def microphone() -> str:
    mesh = "".join(line(180 + i * 26, 76, 180 + i * 26, 226, STEEL, 5) for i in range(7))
    return (group(rect(216, 226, 80, 230, SLATE, 30) + rect(216, 226, 80, 40, BUTTER, 10)
                  + circ(256, 150, 96, STEEL_L) + mesh + line(162, 150, 350, 150, STEEL, 5)
                  + circ(256, 150, 96, "none", stroke=STEEL, stroke_width=10)
                  + rect(240, 330, 32, 60, RED, 10), "rotate(24 256 256)"))


@prop("wedding_cake", "everyday", "Three-tier wedding cake. The 'wedding tax', event pricing.")
def wedding_cake() -> str:
    def tier(x: int, y: int, width: int, height: int) -> str:
        scallops = "".join(circ(x + 20 + i * 40, y + 6, 20, ROSE) for i in range(width // 40))
        return rect(x, y, width, height, CREAM, 10) + scallops + rect(x, y - 8, width, 16, PAPER, 8)

    return (path("M256,70 q-34,-44 -52,-10 q-10,30 52,70 q62,-40 52,-70 q-18,-34 -52,10 Z", RED)
            + tier(196, 150, 120, 80) + tier(146, 236, 220, 96) + tier(86, 340, 340, 110)
            + rect(56, 450, 400, 20, STEEL_L, 10))


@prop("suitcase", "everyday", "Rolling suitcase. Travel, baggage fees, airports.")
def suitcase() -> str:
    return (path("M206,116 V66 Q206,46 226,46 H286 Q306,46 306,66 V116", stroke=STEEL_L,
                 stroke_width=18, stroke_linecap="round")
            + rect(96, 116, 320, 320, BLUE, 30) + rect(96, 116, 320, 40, BLUE_D, 20, opacity=0.5)
            + rect(166, 116, 30, 320, BLUE_D) + rect(316, 116, 30, 320, BLUE_D)
            + rect(226, 236, 60, 44, CREAM, 8) + circ(156, 452, 22, INK) + circ(356, 452, 22, INK))


@prop("water_bottle", "everyday", "Bottled water. Paying for the free thing, packaging and convenience.")
def water_bottle() -> str:
    return (rect(216, 40, 80, 46, BLUE_D, 10)
            + path("M216,86 H296 Q296,150 336,180 V440 Q336,470 306,470 H206 Q176,470 176,440 "
                   "V180 Q216,150 216,86 Z", BLUE_L)
            + rect(176, 250, 160, 110, CREAM) + path("M176,330 q40,-30 80,0 t80,0 V360 H176 Z", BLUE)
            + rect(196, 190, 20, 250, GLINT, 10, opacity=0.45))


@prop("car", "everyday", "Compact car. Dealerships, fuel, insurance, the second-biggest purchase.")
def car() -> str:
    return (path("M76,290 Q90,180 196,170 H316 Q376,176 416,250 L456,262 Q476,270 476,300 V350 "
                 "Q476,366 456,366 H56 Q36,366 36,350 V310 Q40,294 76,290 Z", RED)
            + path("M36,326 H476 V350 Q476,366 456,366 H56 Q36,366 36,350 Z", RED_D)
            + path("M116,278 Q126,206 200,198 H246 V278 Z", BLUE_L)
            + path("M266,198 H310 Q352,204 384,278 H266 Z", BLUE_L)
            + circ(136, 370, 52, INK) + circ(136, 370, 22, STEEL_L)
            + circ(376, 370, 52, INK) + circ(376, 370, 22, STEEL_L) + rect(448, 286, 26, 22, BUTTER, 6))


@prop("house", "everyday", "House. Rent, landlords, mortgages, the biggest fixed cost.")
def house() -> str:
    return (rect(326, 110, 44, 100, RED_D, 4) + poly([(256, 70), (476, 250), (36, 250)], RED)
            + poly([(256, 70), (476, 250), (436, 250), (256, 104)], RED_D)
            + rect(86, 250, 340, 200, CREAM, 6) + rect(86, 250, 340, 24, PAPER_D)
            + rect(216, 320, 80, 130, BLUE_D, 8) + circ(280, 390, 8, BUTTER)
            + rect(116, 310, 70, 70, BLUE_L, 6) + rect(326, 310, 70, 70, BLUE_L, 6)
            + rect(56, 450, 400, 20, SLATE, 8))


@prop("office_tower", "everyday", "Corporate tower at night. Headquarters, the company, the boardroom.")
def office_tower() -> str:
    lit = {1, 2, 5, 7, 8, 10, 13, 14, 16, 19, 21, 22, 23}
    windows = "".join(rect(176 + (i % 4) * 44, 110 + (i // 4) * 54, 28, 36,
                           BUTTER if i in lit else SLATE, 4) for i in range(24))
    return (rect(146, 76, 220, 380, BLUE_D, 8) + rect(146, 76, 220, 20, BLUE) + windows
            + rect(66, 276, 80, 180, SLATE, 6) + rect(366, 216, 80, 240, SLATE, 6)
            + rect(236, 36, 40, 40, BLUE_D, 4) + rect(46, 450, 420, 22, SOFT, 8))


@prop("person", "people", "Customer pictogram. The buyer, the viewer, 'you'.")
def person() -> str:
    return circ(256, 150, 78, CREAM) + path("M106,470 V380 Q106,260 256,260 Q406,260 406,380 V470 Z", BLUE)


@prop("executive", "people", "Executive in a suit. The company, management, whoever sets the price.")
def executive() -> str:
    return (circ(256, 150, 78, CREAM)
            + path("M106,470 V380 Q106,260 256,260 Q406,260 406,380 V470 Z", SLATE)
            + poly([(206, 262), (306, 262), (256, 360)], PAPER)
            + poly([(240, 286), (272, 286), (282, 410), (256, 440), (230, 410)], RED))


@prop("worker", "people", "Employee with cap and apron. Labor cost, the person behind the counter.")
def worker() -> str:
    return (circ(256, 160, 78, CREAM) + path("M176,140 Q176,66 256,66 Q336,66 336,140 Z", RED)
            + rect(306, 124, 80, 22, RED_D, 10)
            + path("M106,470 V380 Q106,260 256,260 Q406,260 406,380 V470 Z", RED)
            + path("M186,300 H326 V470 H186 Z", CREAM) + rect(226, 340, 60, 50, PAPER_D, 8))


@prop("crowd", "people", "Three people. The market, demand, everyone who pays.")
def crowd() -> str:
    def one(dx: int, dy: int, tone: str, scale: float) -> str:
        return group(circ(256, 150, 78, CREAM) + path(
            "M106,470 V380 Q106,260 256,260 Q406,260 406,380 V470 Z", tone),
            f"translate({dx} {dy}) scale({scale})")

    return one(-20, 96, STEEL, 0.62) + one(216, 96, STEEL, 0.62) + one(46, 106, BUTTER, 0.82)


@prop("magnifier", "symbol", "Magnifying glass. Looking closer, the investigation, the hidden detail.")
def magnifier() -> str:
    return (group(rect(236, 300, 40, 180, RED_D, 18) + rect(236, 300, 40, 40, STEEL, 6),
                  "rotate(-45 256 256)")
            + circ(216, 216, 150, STEEL_L) + circ(216, 216, 118, BLUE_L)
            + path("M146,196 A76,76 0 0 1 206,136", stroke=GLINT, stroke_width=16,
                   stroke_linecap="round", opacity=0.8))


@prop("lock", "symbol", "Padlock. Lock-in, contracts, proprietary systems, no way out.")
def lock() -> str:
    return (path("M166,236 V166 Q166,76 256,76 Q346,76 346,166 V236", stroke=STEEL_L,
                 stroke_width=36, stroke_linecap="round")
            + rect(106, 226, 300, 230, BUTTER, 34) + rect(106, 226, 300, 36, BUTTER_L, 18)
            + circ(256, 322, 32, INK) + rect(242, 330, 28, 70, INK, 10))


@prop("clock", "symbol", "Wall clock. Time pressure, waiting, how long something takes.")
def clock() -> str:
    ticks = "".join(
        line(256 + 138 * math.cos(a), 256 + 138 * math.sin(a), 256 + 158 * math.cos(a),
             256 + 158 * math.sin(a), SLATE, 10) for a in (i * math.pi / 6 for i in range(12)))
    return (circ(256, 256, 200, SLATE) + circ(256, 256, 176, PAPER) + ticks
            + line(256, 256, 256, 150, INK, 16) + line(256, 256, 336, 286, INK, 16)
            + line(256, 256, 200, 350, RED, 7) + circ(256, 256, 16, RED))


@prop("calendar", "symbol", "Calendar with one date circled. Deadlines, subscriptions, recurring bills.")
def calendar() -> str:
    cells = "".join(rect(126 + col * 70, 250 + row * 62, 44, 36, PAPER_D, 8)
                    for row in range(3) for col in range(4))
    return (rect(76, 96, 360, 370, PAPER, 26) + rect(76, 96, 360, 110, RED, 26) + rect(76, 170, 360, 36, RED)
            + rect(156, 66, 26, 76, STEEL_L, 12) + rect(330, 66, 26, 76, STEEL_L, 12) + cells
            + circ(288, 330, 38, "none", stroke=RED, stroke_width=10))


@prop("lightbulb", "symbol", "Lightbulb. The insight, the trick revealed, 'here is why'.")
def lightbulb() -> str:
    rays = "".join(
        line(256 + 196 * math.cos(a), 196 + 196 * math.sin(a), 256 + 232 * math.cos(a),
             196 + 232 * math.sin(a), BUTTER_L, 12) for a in (math.radians(d) for d in range(180, 361, 36)))
    return (rays + path("M256,56 Q396,56 396,196 Q396,270 336,316 V356 H176 V316 Q116,270 116,196 "
                        "Q116,56 256,56 Z", BUTTER)
            + path("M206,196 l28,60 l22,-44 l22,44 l28,-60", stroke=BUTTER_D, stroke_width=12,
                   stroke_linecap="round", stroke_linejoin="round")
            + rect(186, 356, 140, 30, STEEL_L, 10) + rect(196, 392, 120, 26, STEEL, 10)
            + rect(216, 424, 80, 26, SLATE, 12) + ell(190, 140, 22, 40, GLINT, opacity=0.5,
                                                     transform="rotate(28 190 140)"))


@prop("chart_up", "symbol", "Rising bar chart. Growth, prices going up, profit rising.")
def chart_up() -> str:
    bars = "".join(rect(116 + i * 80, 380 - h, 54, h, GREEN, 8) for i, h in enumerate((70, 120, 180, 260)))
    return (bars + line(76, 86, 76, 400, CREAM, 12) + line(76, 400, 446, 400, CREAM, 12)
            + path("M116,270 L206,220 L286,150 L396,70", stroke=BUTTER, stroke_width=14,
                   stroke_linecap="round", stroke_linejoin="round")
            + poly([(410, 46), (430, 110), (366, 96)], BUTTER))


@prop("chart_down", "symbol", "Falling bar chart. Decline, shrinking margins, lost value.")
def chart_down() -> str:
    bars = "".join(rect(116 + i * 80, 380 - h, 54, h, RED, 8) for i, h in enumerate((260, 180, 120, 70)))
    return (bars + line(76, 86, 76, 400, CREAM, 12) + line(76, 400, 446, 400, CREAM, 12)
            + path("M116,90 L206,160 L286,220 L396,300", stroke=BUTTER, stroke_width=14,
                   stroke_linecap="round", stroke_linejoin="round")
            + poly([(412, 326), (350, 318), (396, 262)], BUTTER))


@prop("pie", "symbol", "Pie chart with one slice pulled out. Shares of a price, who gets what.")
def pie() -> str:
    def wedge(start: float, end: float, color: str, shift: float = 0.0) -> str:
        middle = math.radians((start + end) / 2)
        cx, cy = 256 + shift * math.cos(middle), 262 + shift * math.sin(middle)
        a, b = math.radians(start), math.radians(end)
        large = 1 if end - start > 180 else 0
        return path(f"M{cx:.1f},{cy:.1f} L{cx + 180 * math.cos(a):.1f},{cy + 180 * math.sin(a):.1f} "
                    f"A180,180 0 {large} 1 {cx + 180 * math.cos(b):.1f},{cy + 180 * math.sin(b):.1f} Z",
                    color)

    return wedge(-60, 150, RED) + wedge(150, 250, BLUE) + wedge(250, 300, BUTTER, 34)


@prop("document", "symbol", "Signed contract. Fine print, agreements, terms nobody reads.")
def document() -> str:
    lines = "".join(rect(146, 150 + i * 44, 220 - (i % 3) * 40, 14, STEEL, 7) for i in range(5))
    return (path("M106,46 H336 L406,116 V466 H106 Z", PAPER) + poly([(336, 46), (406, 116), (336, 116)], PAPER_D)
            + lines + path("M146,400 q20,-40 40,0 t40,0 q16,-24 34,-4", stroke=BLUE_D, stroke_width=8,
                           stroke_linecap="round")
            + circ(340, 396, 36, RED) + circ(340, 396, 22, RED_D))


@prop("scale", "symbol", "Balance scale. Trade-offs, fairness, comparing two options.")
def scale() -> str:
    def pan(x: int, y: int) -> str:
        return (line(x, 130, x - 70, y, STEEL_L, 6) + line(x, 130, x + 70, y, STEEL_L, 6)
                + path(f"M{x - 90},{y} H{x + 90} Q{x + 80},{y + 60} {x},{y + 60} Q{x - 80},{y + 60} {x - 90},{y} Z",
                       BUTTER))

    return (rect(242, 96, 28, 330, STEEL, 10) + group(rect(76, 116, 360, 26, STEEL_L, 12), "rotate(-8 256 130)")
            + circ(256, 110, 30, BUTTER) + pan(116, 290) + pan(396, 250)
            + rect(156, 420, 200, 36, SLATE, 14))


@prop("warning", "symbol", "Warning triangle. The catch, a hidden risk, 'watch out'.")
def warning() -> str:
    return (path("M256,56 Q276,56 288,76 L466,396 Q486,436 440,440 H72 Q26,436 46,396 L224,76 "
                 "Q236,56 256,56 Z", BUTTER)
            + rect(236, 170, 40, 150, INK, 16) + circ(256, 370, 26, INK))


@prop("megaphone", "symbol", "Megaphone. Advertising, marketing spend, hype.")
def megaphone() -> str:
    return (group(rect(180, 300, 50, 130, RED_D, 16) + poly([(96, 206), (336, 96), (336, 396), (96, 306)], RED)
                  + rect(56, 206, 60, 100, RED_D, 14) + rect(326, 76, 40, 340, CREAM, 16)
                  + path("M406,176 Q456,246 406,316", stroke=BUTTER, stroke_width=16, stroke_linecap="round")
                  + path("M440,126 Q520,246 440,366", stroke=BUTTER, stroke_width=16, stroke_linecap="round",
                         opacity=0.6), "rotate(-8 256 256) translate(-20 0)"))


@prop("crown", "symbol", "Crown. The market leader, the monopoly, who wins.")
def crown() -> str:
    return (poly([(66, 380), (46, 150), (156, 256), (256, 96), (356, 256), (466, 150), (446, 380)], BUTTER)
            + rect(66, 366, 380, 60, BUTTER_D, 14) + circ(256, 396, 20, RED) + circ(146, 396, 14, BLUE)
            + circ(366, 396, 14, BLUE) + circ(46, 150, 24, BUTTER_L) + circ(256, 96, 24, BUTTER_L)
            + circ(466, 150, 24, BUTTER_L))


@prop("target", "symbol", "Target with an arrow. The target customer, aiming a price at someone.")
def target() -> str:
    return (circ(246, 266, 190, RED) + circ(246, 266, 142, CREAM) + circ(246, 266, 94, RED)
            + circ(246, 266, 46, CREAM)
            + line(246, 266, 426, 86, INK, 16) + poly([(396, 56), (456, 56), (456, 116), (426, 86)], BUTTER)
            + poly([(246, 266), (286, 250), (262, 226)], INK))


@prop("badge_question", "symbol", "Question badge. The open question the video promises to answer.")
def badge_question() -> str:
    return circ(256, 256, 190, BUTTER_D) + circ(256, 256, 172, BUTTER) + text("?", 280, 256, 356, INK, font="bold")


@prop("badge_check", "symbol", "Green check badge. Confirmed, true, the fair deal.")
def badge_check() -> str:
    return (circ(256, 256, 190, GREEN_D) + circ(256, 256, 172, GREEN)
            + path("M156,262 L226,332 L360,188", stroke=CREAM, stroke_width=44, stroke_linecap="round",
                   stroke_linejoin="round"))


@prop("badge_cross", "symbol", "Red cross badge. False, the myth, the bad deal.")
def badge_cross() -> str:
    return (circ(256, 256, 190, RED_D) + circ(256, 256, 172, RED)
            + line(180, 180, 332, 332, CREAM, 44) + line(332, 180, 180, 332, CREAM, 44))


@prop("arrow", "symbol", "Bold arrow pointing right. Rotate it for flow, cause and direction.")
def arrow() -> str:
    return poly([(46, 206), (286, 206), (286, 116), (466, 256), (286, 396), (286, 306), (46, 306)], BUTTER)


@prop("star", "symbol", "Star. Premium, ratings, the 'special' version that costs more.")
def star() -> str:
    points = []
    for index in range(10):
        radius = 196 if index % 2 == 0 else 84
        angle = -math.pi / 2 + index * math.pi / 5
        points.append((256 + radius * math.cos(angle), 266 + radius * math.sin(angle)))
    return poly(points, BUTTER, stroke=BUTTER_D, stroke_width=10, stroke_linejoin="round")


@prop("gift", "symbol", "Gift box. 'Free' offers, bonuses, the thing given away to sell another.")
def gift() -> str:
    return (path("M256,150 q-80,-110 -110,-40 q-10,50 110,40 Z", RED_D)
            + path("M256,150 q80,-110 110,-40 q10,50 -110,40 Z", RED_D)
            + rect(66, 150, 380, 90, RED, 14) + rect(96, 240, 320, 220, RED, 10)
            + rect(96, 240, 320, 26, RED_D, opacity=0.6) + rect(226, 150, 60, 310, BUTTER)
            + rect(66, 180, 380, 30, BUTTER))


@prop("key", "symbol", "Key. Access, the one thing that unlocks the business model.")
def key() -> str:
    return (group(circ(160, 256, 110, BUTTER) + circ(160, 256, 46, INK) + rect(256, 232, 220, 48, BUTTER, 12)
                  + rect(376, 270, 36, 70, BUTTER, 8) + rect(430, 270, 36, 50, BUTTER, 8)
                  + circ(160, 256, 110, "none", stroke=BUTTER_D, stroke_width=10),
                  "rotate(-30 256 256)"))


@prop("kernel_sack", "food", "Sack of raw popcorn kernels. The cheap ingredient, the cost to make it.")
def kernel_sack() -> str:
    kernels = "".join(ell(x, y, 15, 19, BUTTER if i % 2 else BUTTER_L, stroke=BUTTER_D, stroke_width=4,
                          transform=f"rotate({r} {x} {y})")
                      for i, (x, y, r) in enumerate(((120, 440, -20), (166, 452, 14), (212, 446, -8),
                                                     (386, 448, 22), (426, 438, -16), (340, 456, 6))))
    return (path("M176,136 Q256,96 336,136 L330,176 H182 Z", KRAFT_D)
            + path("M182,176 H330 Q452,280 416,420 Q406,456 366,456 H146 Q106,456 96,420 Q60,280 182,176 Z", KRAFT)
            + path("M330,176 Q452,280 416,420 Q406,456 366,456 H330 Q380,330 330,176 Z", KRAFT_D, opacity=0.45)
            + rect(176, 166, 160, 22, RED, 10) + ell(256, 320, 70, 86, PAPER)
            + ell(256, 300, 18, 24, BUTTER, stroke=BUTTER_D, stroke_width=5)
            + ell(232, 346, 16, 21, BUTTER_L, stroke=BUTTER_D, stroke_width=5)
            + ell(280, 346, 16, 21, BUTTER, stroke=BUTTER_D, stroke_width=5) + kernels)


@prop("film_reel", "food", "Film reel. The movie itself, the studio's product, film rental.")
def film_reel() -> str:
    holes = "".join(circ(256 + 112 * math.cos(a), 256 + 112 * math.sin(a), 44, INK)
                    for a in (i * math.pi / 3 for i in range(6)))
    return (path("M256,430 Q420,470 470,400", stroke=SLATE, stroke_width=26, stroke_linecap="round")
            + circ(256, 256, 200, SLATE) + circ(256, 256, 184, STEEL) + holes + circ(256, 256, 36, INK)
            + circ(256, 256, 14, STEEL_L) + circ(256, 256, 200, "none", stroke=STEEL_L, stroke_width=8))


@prop("tv", "everyday", "Television at home. Streaming, staying in, the theater's competition.")
def tv() -> str:
    return (rect(46, 86, 420, 290, SLATE, 22) + rect(66, 106, 380, 250, BLUE_D, 10)
            + poly([(226, 186), (226, 276), (306, 231)], CREAM) + rect(226, 376, 60, 46, SLATE)
            + rect(146, 416, 220, 26, SLATE, 12) + circ(430, 366, 6, RED))


@prop("candy", "food", "Box of candy. The rest of the concession counter, impulse buys.")
def candy() -> str:
    dots = "".join(circ(170 + (i % 4) * 58, 250 + (i // 4) * 60, 22, color)
                   for i, color in enumerate((RED, BUTTER, GREEN, BLUE, BUTTER, BLUE, RED, GREEN, GREEN, RED,
                                              BLUE, BUTTER)))
    return (group(rect(116, 76, 280, 380, RED_D, 18) + rect(116, 76, 280, 366, RED, 18)
                  + rect(140, 100, 232, 70, CREAM, 10) + rect(160, 122, 192, 26, RED, 8) + dots,
                  "rotate(-8 256 256)"))


@prop("projector", "food", "Cinema projector. The screening itself, the theater's equipment and overhead.")
def projector() -> str:
    return (poly([(326, 250), (476, 180), (476, 380), (326, 310)], BUTTER_L, opacity=0.35)
            + circ(150, 150, 76, SLATE) + circ(150, 150, 30, STEEL) + circ(286, 136, 62, SLATE)
            + circ(286, 136, 24, STEEL) + rect(76, 206, 270, 150, STEEL, 20) + rect(76, 206, 270, 30, STEEL_L, 14)
            + rect(326, 246, 46, 70, SLATE, 8) + circ(140, 290, 20, RED)
            + poly([(166, 356), (126, 470), (150, 470), (206, 356)], SLATE)
            + poly([(256, 356), (296, 470), (272, 470), (216, 356)], SLATE))


@prop("recliner", "everyday", "Cinema recliner seat. Premium seating, the upgraded experience.")
def recliner() -> str:
    return (rect(136, 66, 240, 250, RED, 50) + rect(166, 96, 180, 150, RED_D, 30, opacity=0.5)
            + rect(76, 236, 80, 190, RED_D, 30) + rect(356, 236, 80, 190, RED_D, 30)
            + rect(136, 286, 240, 120, RED, 24) + rect(136, 286, 240, 30, RED_D, 14, opacity=0.5)
            + circ(396, 256, 20, INK) + circ(396, 256, 12, STEEL) + rect(156, 406, 30, 56, SLATE, 8)
            + rect(326, 406, 30, 56, SLATE, 8))


@prop("collectible_bucket", "brand", "Novelty collectible popcorn bucket. Merchandise sold as popcorn.")
def collectible_bucket() -> str:
    corn = "".join(circ(x, y, r, BUTTER_L if i % 2 else BUTTER, stroke=BUTTER_D, stroke_width=5)
                   for i, (x, y, r) in enumerate(((196, 130, 34), (250, 106, 40), (310, 124, 36), (224, 164, 34),
                                                  (284, 162, 36))))
    return (corn + path("M146,186 H366 L346,450 Q344,466 326,466 H186 Q168,466 166,450 Z", BLUE_D)
            + path("M146,186 H366 L362,236 H150 Z", BLUE) + path("M306,186 H366 L346,450 Q344,466 326,466 H300 Z",
                                                                 INK, opacity=0.25)
            + star_shape(256, 336, 76, BUTTER) + rect(126, 166, 260, 34, STEEL_L, 14)
            + path("M146,186 Q76,206 96,296", stroke=STEEL_L, stroke_width=14, stroke_linecap="round")
            + path("M366,186 Q436,206 416,296", stroke=STEEL_L, stroke_width=14, stroke_linecap="round"))


def star_shape(cx: float, cy: float, radius: float, fill: str) -> str:
    points = []
    for index in range(10):
        r = radius if index % 2 == 0 else radius * 0.44
        angle = -math.pi / 2 + index * math.pi / 5
        points.append((cx + r * math.cos(angle), cy + r * math.sin(angle)))
    return poly(points, fill)


@prop("ink_bottle", "everyday", "Refill ink bottle. Tank printers, cheap refills, the opposite of cartridge pricing.")
def ink_bottle() -> str:
    return (rect(166, 168, 180, 290, BLUE_D, 28) + rect(166, 168, 180, 60, BLUE, 28)
            + rect(206, 100, 100, 82, STEEL_L, 14) + rect(196, 84, 120, 34, INK, 12)
            + rect(196, 290, 120, 90, CREAM, 10) + circ(256, 335, 22, BLUE_D)
            + path("M346,168 V430 Q346,458 318,458 H300 V168 Z", INK, opacity=0.22))


@prop("chip", "everyday", "Small circuit chip. Authentication chips, locked cartridges, firmware checks.")
def chip() -> str:
    pins = ""
    for index in range(5):
        offset = 150 + index * 52
        pins += (rect(offset, 96, 24, 56, STEEL_L, 6) + rect(offset, 360, 24, 56, STEEL_L, 6)
                 + rect(96, offset - 40, 56, 24, STEEL_L, 6) + rect(360, offset - 40, 56, 24, STEEL_L, 6))
    return (pins + rect(140, 140, 232, 232, SLATE, 22) + rect(166, 166, 180, 180, INK, 14)
            + circ(206, 206, 14, BUTTER) + rect(206, 246, 100, 14, GREEN, 6) + rect(206, 282, 70, 14, GREEN, 6))
