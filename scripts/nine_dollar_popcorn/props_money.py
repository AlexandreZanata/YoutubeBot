"""Receipt Noir props: money, retail and supply chain. Each prop fills a 512x512 box."""

from __future__ import annotations

import math

from kit import (BLUE, BLUE_D, BLUE_L, BUTTER, BUTTER_D, BUTTER_L, CREAM, GLINT, GREEN, GREEN_D,
                 INK, KRAFT, KRAFT_D, PAPER, PAPER_D, RED, RED_D, ROSE, SLATE, SOFT, STEEL,
                 STEEL_L, circ, ell, group, line, path, poly, rect, text)
from registry import prop


@prop("coin", "money", "Single gold coin. Money in general, one unit of cost.")
def coin() -> str:
    return (circ(256, 256, 176, BUTTER_D) + circ(256, 256, 160, BUTTER)
            + circ(256, 256, 124, "none", stroke=BUTTER_D, stroke_width=12)
            + text("$", 210, 256, 330, BUTTER_D, font="bold")
            + ell(196, 170, 40, 22, GLINT, opacity=0.55, transform="rotate(-35 196 170)"))


@prop("coin_stack", "money", "Stack of coins. Savings, margin piling up, small amounts adding up.")
def coin_stack() -> str:
    body = ""
    for index in range(5):
        y = 392 - index * 54
        body += (rect(116, y, 280, 44, BUTTER_D) + ell(256, y + 44, 140, 38, BUTTER_D)
                 + ell(256, y, 140, 38, BUTTER)
                 + ell(256, y, 104, 26, "none", stroke=BUTTER_D, stroke_width=8))
    return body + ell(206, 166, 34, 9, GLINT, opacity=0.6)


@prop("dollar_bill", "money", "One banknote. Cash, a payment, the customer's money.")
def dollar_bill() -> str:
    return (rect(36, 136, 440, 240, GREEN_D, 22) + rect(52, 152, 408, 208, GREEN, 14)
            + rect(72, 172, 368, 168, "none", 8, stroke=GREEN_D, stroke_width=6)
            + circ(256, 256, 66, GREEN_D) + text("$", 96, 256, 290, CREAM, font="bold")
            + circ(112, 256, 20, GREEN_D) + circ(400, 256, 20, GREEN_D))


@prop("cash_stack", "money", "Bundle of banknotes with a paper band. Large sums, revenue, profit.")
def cash_stack() -> str:
    body = ""
    for index, shade in enumerate((GREEN_D, GREEN_D, GREEN)):
        y = 300 - index * 44
        body += rect(56, y, 400, 120, GREEN_D, 16) + rect(66, y + 8, 380, 96, shade if index < 2 else GREEN, 10)
    return (body + rect(206, 212, 100, 208, PAPER) + rect(206, 212, 100, 14, PAPER_D)
            + text("$", 70, 256, 330, GREEN_D, font="bold"))


@prop("wallet", "money", "Wallet with a banknote showing. The customer's budget, what people can spend.")
def wallet() -> str:
    return (rect(150, 96, 250, 150, GREEN, 12) + rect(168, 112, 214, 60, GREEN_D, 8)
            + rect(56, 166, 400, 260, RED_D, 40) + rect(56, 186, 400, 240, RED, 40)
            + rect(316, 262, 160, 92, RED_D, 30) + circ(360, 308, 22, BUTTER)
            + circ(360, 308, 9, BUTTER_D))


@prop("credit_card", "money", "Payment card. Card fees, credit, loyalty programs, paying without cash.")
def credit_card() -> str:
    dots = "".join(circ(96 + block * 86 + dot * 16, 316, 6, CREAM)
                   for block in range(4) for dot in range(4))
    return (rect(46, 126, 420, 264, BLUE_D, 30) + rect(46, 126, 420, 250, BLUE, 30)
            + rect(88, 190, 76, 58, BUTTER, 10) + line(88, 219, 164, 219, BUTTER_D, 5)
            + line(126, 190, 126, 248, BUTTER_D, 5) + dots
            + circ(378, 196, 34, RED) + circ(416, 196, 34, BUTTER, opacity=0.9))


@prop("piggy_bank", "money", "Piggy bank with a coin. Saving, household money, the small spender.")
def piggy_bank() -> str:
    return (rect(170, 370, 44, 70, RED_D, 12) + rect(300, 370, 44, 70, RED_D, 12)
            + ell(250, 290, 176, 128, ROSE) + poly([(150, 200), (176, 124), (224, 190)], RED_D)
            + ell(410, 300, 44, 54, RED_D) + circ(398, 290, 9, INK) + circ(424, 290, 9, INK)
            + circ(330, 250, 12, INK) + rect(206, 172, 96, 16, INK, 8)
            + path("M76,290 q-40,-10 -28,-46 q12,-26 34,-8", stroke=RED_D, stroke_width=12,
                   stroke_linecap="round")
            + circ(254, 104, 48, BUTTER_D) + circ(254, 104, 40, BUTTER)
            + text("$", 54, 254, 124, BUTTER_D, font="bold"))


@prop("money_bag", "money", "Sack of money. A big payout, the profit somebody keeps.")
def money_bag() -> str:
    return (path("M196,150 L164,84 Q256,116 348,84 L316,150 Z", GREEN_D)
            + path("M196,150 C70,250 60,440 256,440 C452,440 442,250 316,150 Z", GREEN)
            + rect(186, 136, 140, 34, BUTTER, 14)
            + text("$", 170, 256, 370, CREAM, font="bold")
            + ell(150, 300, 22, 52, GLINT, opacity=0.18, transform="rotate(18 150 300)"))


@prop("safe", "money", "Steel safe. Protected profit, secrets, money kept out of sight.")
def safe() -> str:
    ticks = "".join(
        line(256 + 86 * math.cos(a), 266 + 86 * math.sin(a), 256 + 100 * math.cos(a),
             266 + 100 * math.sin(a), STEEL_L, 6)
        for a in (i * math.pi / 6 for i in range(12)))
    return (rect(100, 430, 60, 34, SOFT, 6) + rect(352, 430, 60, 34, SOFT, 6)
            + rect(66, 66, 380, 380, SLATE, 30) + rect(98, 98, 316, 316, STEEL, 18)
            + rect(98, 98, 316, 22, STEEL_L, 10) + circ(256, 266, 78, INK) + ticks
            + circ(256, 266, 34, BUTTER) + line(256, 266, 256, 214, BUTTER_D, 10)
            + rect(372, 216, 22, 100, SLATE, 10))


@prop("bank", "money", "Bank building with columns. Banks, lenders, the financial system.")
def bank() -> str:
    columns = "".join(rect(120 + i * 80, 212, 36, 170, CREAM, 4) + rect(146 + i * 80, 212, 10, 170, PAPER_D)
                      for i in range(4))
    return (poly([(256, 60), (470, 180), (42, 180)], CREAM) + circ(256, 138, 30, BUTTER)
            + text("$", 40, 256, 152, BUTTER_D, font="bold") + rect(66, 180, 380, 30, PAPER_D, 4)
            + columns + rect(66, 382, 380, 30, PAPER_D, 4) + rect(40, 412, 432, 34, CREAM, 6))


@prop("price_tag", "retail", "Red price tag with a dollar sign. The price the customer sees.")
def price_tag() -> str:
    return (path("M60,220 q30,-90 100,-110", stroke=CREAM, stroke_width=8, stroke_linecap="round")
            + group(path("M176,112 H410 Q440,112 440,142 V370 Q440,400 410,400 H176 L70,256 Z", RED_D)
                    + path("M176,112 H410 Q440,112 440,142 V356 Q440,386 410,386 H176 L78,250 Z", RED)
                    + circ(160, 250, 26, INK) + circ(160, 250, 26, "none", stroke=CREAM, stroke_width=7)
                    + text("$", 210, 312, 324, CREAM, font="bold"),
                    "rotate(-12 256 256)"))


@prop("receipt", "retail", "Printed receipt with a red total. Itemized costs, where the money goes.")
def receipt() -> str:
    zigzag = "".join(f"L{376 - step * 24 - 12},{452 if step % 2 == 0 else 472} " for step in range(10))
    rows = "".join(rect(166, 170 + i * 44, 110 + (i % 3) * 22, 14, STEEL, 7)
                   + rect(306, 170 + i * 44, 40, 14, SLATE, 7) for i in range(5))
    return (path(f"M136,50 H376 V462 {zigzag}L136,462 Z", PAPER)
            + rect(352, 50, 24, 412, PAPER_D) + rect(166, 92, 180, 26, INK, 6) + rows
            + line(166, 392, 346, 392, STEEL, 4, stroke_dasharray="8 10")
            + rect(166, 412, 70, 20, RED, 6) + rect(286, 412, 60, 20, RED, 6))


@prop("barcode", "retail", "Barcode label. A product on a shelf, scanning, inventory.")
def barcode() -> str:
    widths = (10, 5, 16, 5, 9, 14, 5, 5, 16, 9, 5, 14, 9, 5, 16, 5, 10, 5, 14, 9)
    bars, x = "", 108
    for index, width in enumerate(widths):
        if index % 2 == 0:
            bars += rect(x, 152, width, 176, INK)
        x += width + 5
    return (rect(66, 106, 380, 300, PAPER, 22) + rect(66, 382, 380, 24, PAPER_D, 12) + bars
            + text("0 09 00 9", 34, 256, 368, SLATE, font="mono_bold", spacing=4))


@prop("cash_register", "retail", "Cash register showing 9.00. The point of sale, the moment of paying.")
def cash_register() -> str:
    keys = "".join(rect(118 + col * 40, 282 + row * 34, 30, 24, CREAM, 6)
                   for row in range(3) for col in range(4))
    return (rect(142, 56, 70, 110, PAPER, 4) + rect(152, 76, 50, 8, STEEL, 4)
            + rect(152, 96, 36, 8, STEEL, 4)
            + rect(176, 110, 220, 130, SLATE, 18) + rect(196, 132, 180, 74, INK, 10)
            + text("9.00", 62, 286, 192, BUTTER, font="mono_bold")
            + rect(76, 240, 360, 170, RED, 22) + rect(76, 240, 360, 24, RED_D, 12) + keys
            + rect(300, 282, 110, 92, RED_D, 12) + circ(355, 328, 22, BUTTER)
            + rect(56, 396, 400, 64, RED_D, 14) + rect(216, 420, 80, 16, CREAM, 8))


@prop("shopping_cart", "retail", "Supermarket cart. Shopping, the basket of things people buy.")
def shopping_cart() -> str:
    grid = "".join(line(170 + i * 54, 178, 180 + i * 46, 318, BLUE_D, 8) for i in range(5))
    return (line(46, 100, 112, 100, STEEL_L, 18) + line(112, 100, 160, 330, STEEL_L, 18)
            + poly([(128, 168), (440, 168), (404, 330), (158, 330)], BLUE) + grid
            + line(134, 222, 428, 222, BLUE_D, 8) + line(146, 276, 416, 276, BLUE_D, 8)
            + line(160, 372, 400, 372, STEEL_L, 16) + line(160, 330, 160, 372, STEEL_L, 16)
            + circ(190, 420, 34, SLATE) + circ(190, 420, 14, STEEL_L)
            + circ(376, 420, 34, SLATE) + circ(376, 420, 14, STEEL_L))


@prop("shopping_bag", "retail", "Paper shopping bag. A purchase, retail, brand-name goods.")
def shopping_bag() -> str:
    return (path("M190,170 C190,60 322,60 322,170", stroke=BUTTER_D, stroke_width=16,
                 stroke_linecap="round")
            + rect(106, 160, 300, 290, BUTTER, 18) + rect(106, 160, 300, 40, BUTTER_L, 18)
            + poly([(346, 160), (406, 160), (406, 450), (366, 450)], BUTTER_D, opacity=0.55)
            + circ(190, 180, 12, INK) + circ(322, 180, 12, INK)
            + text("%", 150, 236, 372, RED, font="bold"))


@prop("storefront", "retail", "Small shop with a striped awning. A retailer, a local business.")
def storefront() -> str:
    awning = "".join(
        path(f"M{56 + i * 50},130 H{106 + i * 50} V196 A25,25 0 0 1 {56 + i * 50},196 Z",
             RED if i % 2 == 0 else CREAM) for i in range(8))
    return (rect(76, 180, 360, 262, CREAM, 6) + rect(76, 180, 360, 60, PAPER_D)
            + rect(110, 264, 150, 120, BLUE_L, 8) + rect(110, 264, 150, 24, BLUE)
            + rect(300, 264, 100, 178, BLUE_D, 8) + circ(382, 356, 9, BUTTER)
            + rect(96, 64, 320, 66, SLATE, 12) + rect(126, 86, 260, 22, BUTTER, 8) + awning
            + rect(46, 442, 420, 22, SLATE, 8))


@prop("coupon", "retail", "Discount coupon with a percent sign. Promotions, deals, loyalty bait.")
def coupon() -> str:
    return (path("M76,146 H436 Q456,146 456,166 V216 A40,40 0 0 0 456,296 V346 Q456,366 436,366 "
                 "H76 Q56,366 56,346 V296 A40,40 0 0 0 56,216 V166 Q56,146 76,146 Z", BUTTER)
            + line(176, 166, 176, 346, BUTTER_D, 6, stroke_dasharray="14 12")
            + text("%", 170, 320, 316, RED, font="bold") + circ(120, 256, 18, BUTTER_D))


@prop("sale_badge", "retail", "Starburst sale badge. A sale, a discount claim, marketing pressure.")
def sale_badge() -> str:
    points = []
    for index in range(32):
        radius = 196 if index % 2 == 0 else 158
        angle = index * math.pi / 16
        points.append((256 + radius * math.cos(angle), 256 + radius * math.sin(angle)))
    return (poly(points, RED_D) + circ(256, 256, 150, RED)
            + text("%", 220, 256, 334, CREAM, font="bold"))


@prop("factory", "supply", "Factory with chimneys. Manufacturing, the cost to make something.")
def factory() -> str:
    roof = "".join(poly([(66 + i * 95, 250), (66 + i * 95, 180), (161 + i * 95, 250)], STEEL)
                   for i in range(4))
    windows = "".join(rect(100 + i * 82, 300, 46, 46, BUTTER, 6) for i in range(4))
    return (circ(150, 70, 30, CREAM, opacity=0.4) + circ(190, 44, 22, CREAM, opacity=0.3)
            + rect(110, 110, 46, 150, RED_D, 4) + rect(110, 110, 46, 20, RED)
            + rect(330, 150, 46, 110, RED_D, 4) + rect(330, 150, 46, 20, RED) + roof
            + rect(66, 250, 380, 190, STEEL_L, 6) + rect(66, 250, 380, 22, STEEL) + windows
            + rect(206, 372, 100, 68, SLATE, 6) + rect(46, 440, 420, 22, SLATE, 8))


@prop("warehouse", "supply", "Warehouse with a roller door. Storage, distribution, inventory.")
def warehouse() -> str:
    slats = "".join(rect(166, 262 + i * 30, 180, 8, STEEL) for i in range(6))
    return (poly([(256, 80), (476, 190), (36, 190)], BLUE_D) + rect(66, 190, 380, 250, BLUE)
            + rect(66, 190, 380, 20, BLUE_D, opacity=0.5) + rect(156, 250, 200, 190, SLATE, 8) + slats
            + circ(256, 150, 20, CREAM) + rect(380, 392, 54, 48, KRAFT, 6)
            + rect(80, 372, 60, 68, KRAFT, 6) + rect(80, 400, 60, 8, KRAFT_D)
            + rect(46, 440, 420, 22, SLATE, 8))


@prop("box", "supply", "Cardboard box. A product, a shipment, packaging cost.")
def box() -> str:
    return (poly([(96, 190), (256, 130), (416, 190), (256, 250)], KRAFT)
            + poly([(96, 190), (256, 250), (256, 440), (96, 380)], KRAFT)
            + poly([(416, 190), (256, 250), (256, 440), (416, 380)], KRAFT_D)
            + poly([(166, 164), (196, 153), (356, 213), (326, 224)], CREAM)
            + poly([(326, 224), (356, 213), (356, 290), (326, 301)], PAPER_D)
            + rect(126, 300, 80, 52, PAPER, 6, transform="skewY(20) translate(0 -46)"))


@prop("delivery_truck", "supply", "Delivery truck. Shipping, logistics, the cost of moving goods.")
def delivery_truck() -> str:
    return (rect(36, 150, 290, 220, CREAM, 14) + rect(36, 290, 290, 40, RED)
            + rect(326, 210, 150, 160, RED, 16) + rect(326, 330, 150, 40, RED_D, 12)
            + poly([(356, 232), (436, 232), (458, 300), (356, 300)], BLUE_L)
            + rect(36, 362, 440, 22, SLATE, 8) + circ(126, 392, 50, INK) + circ(126, 392, 22, STEEL_L)
            + circ(386, 392, 50, INK) + circ(386, 392, 22, STEEL_L) + rect(456, 320, 20, 18, BUTTER, 4))


@prop("cargo_ship", "supply", "Container ship. Imports, global supply chains, overseas production.")
def cargo_ship() -> str:
    colors = (RED, BLUE, BUTTER, GREEN, BLUE, RED, GREEN, BUTTER)
    boxes = "".join(rect(96 + (i % 4) * 66, 250 - (i // 4) * 50, 60, 44, colors[i], 4)
                    for i in range(8))
    waves = path("M30,430 q30,-24 60,0 t60,0 t60,0 t60,0 t60,0 t60,0 t60,0 t60,0",
                 stroke=BLUE, stroke_width=12, stroke_linecap="round")
    return (rect(376, 180, 70, 120, CREAM, 6) + rect(388, 196, 46, 22, BLUE_D, 4) + boxes
            + poly([(46, 300), (466, 300), (416, 404), (96, 404)], RED_D)
            + poly([(46, 300), (466, 300), (456, 322), (56, 322)], INK, opacity=0.35) + waves)


@prop("airplane", "supply", "Airliner in profile. Airlines, air freight, travel pricing.")
def airplane() -> str:
    windows = "".join(circ(170 + i * 34, 244, 9, BLUE_D) for i in range(7))
    return (poly([(86, 236), (56, 130), (112, 130), (176, 232)], RED)
            + poly([(226, 262), (300, 262), (206, 396), (160, 396)], STEEL)
            + path("M76,232 H380 Q470,236 470,266 Q470,292 380,292 H130 Q66,288 76,232 Z", CREAM)
            + path("M130,292 H380 Q452,290 468,272 Q440,280 380,280 H110 Z", PAPER_D)
            + path("M410,244 Q446,248 458,262 H404 Z", BLUE_D) + windows
            + poly([(92, 262), (40, 240), (40, 262), (110, 280)], STEEL_L))


@prop("globe", "supply", "Globe. The world market, international trade, everywhere at once.")
def globe() -> str:
    clip = '<clipPath id="g"><circle cx="256" cy="256" r="170"/></clipPath>'
    land = (path("M120,170 q60,-50 110,-10 q20,40 -20,70 q-10,50 -60,40 q-50,-40 -30,-100 Z", GREEN)
            + path("M290,130 q70,-20 120,40 q-10,60 -70,60 q-60,-30 -50,-100 Z", GREEN)
            + path("M250,300 q60,-10 90,40 q-10,70 -60,90 q-50,-50 -30,-130 Z", GREEN))
    return (f"<defs>{clip}</defs>" + circ(256, 256, 180, BLUE_D) + circ(256, 256, 170, BLUE)
            + group(land, clip_path="url(#g)")
            + ell(256, 256, 70, 170, "none", stroke=BLUE_D, stroke_width=6, opacity=0.6)
            + line(86, 256, 426, 256, BLUE_D, 6, opacity=0.6)
            + ell(196, 170, 36, 18, GLINT, opacity=0.3, transform="rotate(-30 196 170)"))


@prop("gear", "supply", "Gear wheel. A mechanism, how a system works behind the scenes.")
def gear() -> str:
    teeth = "".join(
        rect(226, 56, 60, 80, STEEL, 10, transform=f"rotate({index * 45} 256 256)")
        for index in range(8))
    return teeth + circ(256, 256, 150, STEEL) + circ(256, 256, 150, "none", stroke=STEEL_L,
                                                     stroke_width=10) + circ(256, 256, 60, INK)
