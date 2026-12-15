from markupsafe import Markup

LAV, LAVD, CREAM, BLUE, PEACH, MINT = "var(--lav)", "var(--lav-d)", "var(--illo, #FFF9F0)", "var(--blue)", "var(--peach)", "var(--mint)"
INK, SKIN, HAIR, LEAF, POT = "var(--ink)", "#FFCDB0", "#6B5B95", "#9FD9BF", "var(--peach)"

STUDENT = f"""<svg viewBox="0 0 240 180" role="img" aria-label="Student studying with a laptop">
<ellipse cx="120" cy="166" rx="108" ry="9" fill="{MINT}"/>
<rect x="30" y="128" width="180" height="10" rx="5" fill="{PEACH}"/>
<rect x="46" y="138" width="8" height="28" rx="3" fill="{PEACH}"/><rect x="186" y="138" width="8" height="28" rx="3" fill="{PEACH}"/>
<rect x="96" y="60" width="52" height="26" rx="13" fill="{LAVD}"/>
<path d="M104 40 a18 18 0 0 1 36 0 v6 h-36z" fill="{HAIR}"/>
<circle cx="122" cy="50" r="17" fill="{SKIN}"/>
<path d="M105 46 a17 17 0 0 1 34 0 q-17 -8 -34 0z" fill="{HAIR}"/>
<circle cx="116" cy="52" r="2" fill="{INK}"/><circle cx="128" cy="52" r="2" fill="{INK}"/>
<path d="M117 58 q5 4 10 0" stroke="{INK}" stroke-width="1.8" fill="none" stroke-linecap="round"/>
<circle cx="111" cy="57" r="3" fill="{PEACH}"/><circle cx="133" cy="57" r="3" fill="{PEACH}"/>
<rect x="76" y="78" width="92" height="50" rx="7" fill="{INK}"/>
<rect x="82" y="84" width="80" height="38" rx="4" fill="{BLUE}"/>
<rect x="88" y="91" width="38" height="5" rx="2.5" fill="{CREAM}"/><rect x="88" y="101" width="54" height="5" rx="2.5" fill="{LAVD}"/><rect x="88" y="111" width="28" height="5" rx="2.5" fill="{CREAM}"/>
<rect x="66" y="126" width="112" height="5" rx="2.5" fill="{LAVD}"/>
<rect x="172" y="120" width="32" height="8" rx="2" fill="{LAVD}"/><rect x="176" y="112" width="28" height="8" rx="2" fill="{BLUE}"/><rect x="174" y="104" width="30" height="8" rx="2" fill="{PEACH}"/>
<rect x="40" y="108" width="22" height="20" rx="5" fill="{POT}"/>
<ellipse cx="46" cy="100" rx="5" ry="11" fill="{LEAF}" transform="rotate(-20 46 100)"/><ellipse cx="56" cy="98" rx="5" ry="12" fill="{LEAF}" transform="rotate(18 56 98)"/>
<path d="M200 36 l3 8 8 3 -8 3 -3 8 -3 -8 -8 -3 8 -3z" fill="{LAVD}"/>
<path d="M32 50 l2 5 5 2 -5 2 -2 5 -2 -5 -5 -2 5 -2z" fill="{PEACH}"/>
</svg>"""

ROBOT = f"""<svg viewBox="0 0 140 140" role="img" aria-label="Friendly study robot">
<ellipse cx="70" cy="135" rx="38" ry="5" fill="{MINT}"/>
<line x1="70" y1="14" x2="70" y2="32" stroke="{LAVD}" stroke-width="4" stroke-linecap="round"/><circle cx="70" cy="11" r="6" fill="{PEACH}"/>
<rect x="14" y="52" width="12" height="26" rx="6" fill="{LAVD}"/><rect x="114" y="52" width="12" height="26" rx="6" fill="{LAVD}"/>
<rect x="24" y="30" width="92" height="72" rx="26" fill="{BLUE}"/>
<rect x="36" y="43" width="68" height="44" rx="18" fill="{CREAM}"/>
<circle cx="56" cy="62" r="6" fill="{INK}"/><circle cx="84" cy="62" r="6" fill="{INK}"/>
<circle cx="58" cy="60" r="2" fill="#fff"/><circle cx="86" cy="60" r="2" fill="#fff"/>
<ellipse cx="46" cy="76" rx="6" ry="4" fill="{PEACH}"/><ellipse cx="94" cy="76" rx="6" ry="4" fill="{PEACH}"/>
<path d="M62 76 q8 8 16 0" stroke="{INK}" stroke-width="2.5" fill="none" stroke-linecap="round"/>
<rect x="44" y="104" width="52" height="28" rx="14" fill="{LAVD}"/>
<path d="M70 124 l-7 -7 a4.5 4.5 0 0 1 7 -5 a4.5 4.5 0 0 1 7 5z" fill="{MINT}"/>
</svg>"""

BOOK = f"""<svg viewBox="0 0 120 100" role="img" aria-label="Open book and pencil">
<ellipse cx="60" cy="90" rx="46" ry="6" fill="{MINT}"/>
<path d="M60 26 C46 18 26 18 12 24 V74 C26 68 46 68 60 76Z" fill="{CREAM}" stroke="{LAVD}" stroke-width="3" stroke-linejoin="round"/>
<path d="M60 26 C74 18 94 18 108 24 V74 C94 68 74 68 60 76Z" fill="{LAV}" stroke="{LAVD}" stroke-width="3" stroke-linejoin="round"/>
<path d="M22 36 h28 M22 46 h24 M22 56 h28 M70 36 h28 M70 46 h22" stroke="{LAVD}" stroke-width="3" stroke-linecap="round"/>
<g transform="rotate(35 92 20)"><rect x="84" y="2" width="9" height="34" rx="2" fill="{PEACH}"/><path d="M84 36 h9 l-4.5 9z" fill="{SKIN}"/></g>
</svg>"""

CALENDAR = f"""<svg viewBox="0 0 120 100" role="img" aria-label="Calendar">
<ellipse cx="60" cy="92" rx="44" ry="5" fill="{MINT}"/>
<rect x="22" y="16" width="76" height="68" rx="12" fill="{CREAM}" stroke="{LAVD}" stroke-width="3"/>
<path d="M22 28 a12 12 0 0 1 12 -12 h52 a12 12 0 0 1 12 12 v8 h-76z" fill="{LAVD}"/>
<rect x="38" y="8" width="6" height="16" rx="3" fill="{INK}"/><rect x="76" y="8" width="6" height="16" rx="3" fill="{INK}"/>
<g fill="{BLUE}"><circle cx="40" cy="52" r="5"/><circle cx="60" cy="52" r="5"/><circle cx="80" cy="52" r="5"/><circle cx="40" cy="70" r="5"/><circle cx="60" cy="70" r="5"/></g>
<circle cx="80" cy="70" r="8" fill="{PEACH}"/><path d="M76 70 l3 3 6 -6" stroke="{INK}" stroke-width="2.5" fill="none" stroke-linecap="round" stroke-linejoin="round"/>
</svg>"""

CHECKLIST = f"""<svg viewBox="0 0 120 100" role="img" aria-label="Checklist">
<ellipse cx="60" cy="93" rx="38" ry="5" fill="{MINT}"/>
<rect x="30" y="12" width="60" height="78" rx="10" fill="{CREAM}" stroke="{LAVD}" stroke-width="3"/>
<rect x="46" y="5" width="28" height="14" rx="7" fill="{LAVD}"/>
<circle cx="44" cy="38" r="6" fill="{MINT}"/><path d="M41 38 l2.5 2.5 4.5 -5" stroke="{INK}" stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round"/>
<circle cx="44" cy="56" r="6" fill="{BLUE}"/><circle cx="44" cy="74" r="6" fill="{PEACH}"/>
<path d="M56 38 h22 M56 56 h22 M56 74 h16" stroke="{LAVD}" stroke-width="3.5" stroke-linecap="round"/>
</svg>"""

TROPHY = f"""<svg viewBox="0 0 120 100" role="img" aria-label="Trophy">
<ellipse cx="60" cy="93" rx="36" ry="5" fill="{MINT}"/>
<path d="M42 22 H78 V46 C78 60 70 68 60 68 C50 68 42 60 42 46Z" fill="{POT}"/>
<path d="M42 30 H30 a6 6 0 0 0 -6 6 c0 10 8 16 18 16 M78 30 H90 a6 6 0 0 1 6 6 c0 10 -8 16 -18 16" stroke="{PEACH}" stroke-width="5" fill="none" stroke-linecap="round"/>
<rect x="54" y="68" width="12" height="12" fill="{POT}"/><rect x="42" y="80" width="36" height="9" rx="4" fill="{LAVD}"/>
<path d="M60 30 l4 8 9 1 -7 6 2 9 -8 -5 -8 5 2 -9 -7 -6 9 -1z" fill="{CREAM}"/>
</svg>"""

WALLET = f"""<svg viewBox="0 0 120 100" role="img" aria-label="Wallet and coin">
<ellipse cx="60" cy="92" rx="42" ry="5" fill="{MINT}"/>
<circle cx="84" cy="22" r="13" fill="{PEACH}" stroke="{POT}" stroke-width="3"/><path d="M84 15 v14" stroke="{POT}" stroke-width="3" stroke-linecap="round"/>
<rect x="18" y="30" width="84" height="54" rx="13" fill="{LAVD}"/>
<path d="M18 44 a13 13 0 0 1 13 -14 h58 a13 13 0 0 1 13 14z" fill="{BLUE}"/>
<circle cx="86" cy="62" r="8" fill="{CREAM}"/><circle cx="86" cy="62" r="3" fill="{LAVD}"/>
</svg>"""

CHAT = f"""<svg viewBox="0 0 120 100" role="img" aria-label="Chat bubbles">
<ellipse cx="60" cy="93" rx="40" ry="5" fill="{MINT}"/>
<path d="M18 16 h60 a12 12 0 0 1 12 12 v18 a12 12 0 0 1 -12 12 h-36 l-14 12 v-12 h-10 a12 12 0 0 1 -12 -12 v-18 a12 12 0 0 1 12 -12z" fill="{BLUE}"/>
<g fill="{CREAM}"><circle cx="38" cy="38" r="4"/><circle cx="52" cy="38" r="4"/><circle cx="66" cy="38" r="4"/></g>
<path d="M54 64 h42 a12 12 0 0 1 12 12 v4 a8 8 0 0 1 -8 8 h-8 v8 l-12 -8 h-26 a12 12 0 0 1 -12 -12 v0 a12 12 0 0 1 12 -12z" fill="{LAVD}" opacity="0.9" transform="translate(-4 -14) scale(0.95)"/>
</svg>"""


INK2 = "var(--ink)"
PINK = "var(--pink)"

def _pip(mood):
    eyes = {
        "happy": f'<circle cx="62" cy="66" r="17" fill="#fff"/><circle cx="98" cy="66" r="17" fill="#fff"/><circle cx="64" cy="68" r="7" fill="{INK2}" stroke="none"/><circle cx="100" cy="68" r="7" fill="{INK2}" stroke="none"/><circle cx="66" cy="65" r="2.5" fill="#fff" stroke="none"/><circle cx="102" cy="65" r="2.5" fill="#fff" stroke="none"/>',
        "think": f'<circle cx="62" cy="66" r="17" fill="#fff"/><circle cx="98" cy="66" r="17" fill="#fff"/><circle cx="68" cy="61" r="7" fill="{INK2}" stroke="none"/><circle cx="104" cy="61" r="7" fill="{INK2}" stroke="none"/><circle cx="70" cy="58" r="2.5" fill="#fff" stroke="none"/><circle cx="106" cy="58" r="2.5" fill="#fff" stroke="none"/>',
        "cheer": f'<circle cx="62" cy="66" r="17" fill="#fff"/><circle cx="98" cy="66" r="17" fill="#fff"/><path d="M52 70 q10 -14 20 0 M88 70 q10 -14 20 0" fill="none"/>',
        "sleep": f'<circle cx="62" cy="66" r="17" fill="#fff"/><circle cx="98" cy="66" r="17" fill="#fff"/><path d="M52 66 q10 10 20 0 M88 66 q10 10 20 0" fill="none"/>',
    }[mood]
    extra = {
        "happy": "",
        "think": f'<g transform="translate(118 8)"><circle cx="18" cy="16" r="16" fill="{CREAM}"/><path d="M12 12 q0 -7 7 -7 q8 0 8 7 q0 5 -6 7 v3" fill="none"/><circle cx="21" cy="29" r="1.5" fill="{INK2}"/></g>',
        "cheer": f'<path d="M136 22 l3 8 8 3 -8 3 -3 8 -3 -8 -8 -3 8 -3z" fill="{PEACH}"/><path d="M20 30 l2 6 6 2 -6 2 -2 6 -2 -6 -6 -2 6 -2z" fill="{BLUE}"/>',
        "sleep": f'<text x="116" y="30" font-family="Fredoka,sans-serif" font-size="20" font-weight="600" fill="{INK2}" stroke="none">z</text><text x="130" y="16" font-family="Fredoka,sans-serif" font-size="14" font-weight="600" fill="{INK2}" stroke="none">z</text>',
    }[mood]
    wings = (f'<path d="M30 76 C10 60 8 40 22 30 C34 46 38 62 34 80z" fill="{LAV}"/><path d="M130 76 C150 60 152 40 138 30 C126 46 122 62 126 80z" fill="{LAV}"/>'
             if mood == "cheer" else
             f'<path d="M30 88 C14 96 14 122 32 128 C38 114 38 100 30 88z" fill="{LAV}"/><path d="M130 88 C146 96 146 122 128 128 C122 114 122 100 130 88z" fill="{LAV}"/>')
    return f"""<svg viewBox="0 0 160 170" role="img" aria-label="Pip the study owl">
<g stroke="{INK2}" stroke-width="3" stroke-linejoin="round" stroke-linecap="round">
<ellipse cx="80" cy="162" rx="46" ry="6" fill="{MINT}" stroke="none"/>
<path d="M62 150 q-5 11 6 11 h9 q0 -8 -4 -11z" fill="{PEACH}"/><path d="M98 150 q5 11 -6 11 h-9 q0 -8 4 -11z" fill="{PEACH}"/>
{wings}
<path d="M30 80 C30 40 52 22 80 22 C108 22 130 40 130 80 C130 125 108 152 80 152 C52 152 30 125 30 80Z" fill="{LAVD}"/>
<path d="M42 40 L36 14 L62 30z" fill="{LAVD}"/><path d="M118 40 L124 14 L98 30z" fill="{LAVD}"/>
<ellipse cx="80" cy="112" rx="30" ry="34" fill="{CREAM}"/>
<path d="M68 100 q4 5 8 0 M84 100 q4 5 8 0 M76 114 q4 5 8 0 M64 120 q4 5 8 0 M88 120 q4 5 8 0" fill="none" stroke="{LAVD}" stroke-width="2.5"/>
{eyes}
<path d="M80 74 l-9 11 h18z" fill="{PEACH}"/>
<ellipse cx="42" cy="84" rx="7" ry="4.5" fill="{PINK}" stroke="none"/><ellipse cx="118" cy="84" rx="7" ry="4.5" fill="{PINK}" stroke="none"/>
<path d="M46 32 L80 14 L114 32 L80 48z" fill="{INK2}"/><path d="M64 41 v10 q16 9 32 0 v-10" fill="{INK2}"/>
<path d="M114 32 L120 56" fill="none" stroke="{PEACH}" stroke-width="3"/><circle cx="120" cy="58" r="4" fill="{PEACH}"/>
{extra}
</g></svg>"""

NOTEBOOK = f"""<svg viewBox="0 0 120 100"><ellipse cx="60" cy="92" rx="40" ry="5" fill="{MINT}"/>
<rect x="26" y="10" width="68" height="80" rx="9" fill="{PEACH}"/><rect x="36" y="10" width="58" height="80" rx="9" fill="{CREAM}"/>
<path d="M46 30 h38 M46 44 h38 M46 58 h26" stroke="{LAVD}" stroke-width="3"/>
<g fill="{LAVD}"><circle cx="30" cy="24" r="4"/><circle cx="30" cy="42" r="4"/><circle cx="30" cy="60" r="4"/><circle cx="30" cy="78" r="4"/></g>
<path d="M78 70 l10 -10 6 6 -10 10 -8 2z" fill="{BLUE}"/></svg>"""
CLIPBOARD = f"""<svg viewBox="0 0 120 100"><ellipse cx="60" cy="92" rx="38" ry="5" fill="{MINT}"/>
<rect x="30" y="14" width="60" height="76" rx="9" fill="{BLUE}"/><rect x="38" y="24" width="44" height="60" rx="5" fill="{CREAM}"/>
<rect x="46" y="8" width="28" height="14" rx="6" fill="{LAVD}"/>
<path d="M46 42 l5 5 9 -10 M46 62 l5 5 9 -10" fill="none" stroke="{INK2}" stroke-width="3"/><path d="M66 44 h10 M66 64 h10" stroke="{LAVD}" stroke-width="3"/></svg>"""
BULB = f"""<svg viewBox="0 0 120 100"><ellipse cx="60" cy="92" rx="30" ry="4" fill="{MINT}"/>
<path d="M60 8 C38 8 28 24 28 40 C28 54 38 58 42 70 H78 C82 58 92 54 92 40 C92 24 82 8 60 8Z" fill="{PEACH}"/>
<rect x="44" y="70" width="32" height="12" rx="5" fill="{LAVD}"/><rect x="48" y="82" width="24" height="8" rx="4" fill="{BLUE}"/>
<path d="M54 52 v-14 l6 8 6 -8 v14" fill="none" stroke="{INK2}" stroke-width="3"/>
<path d="M14 24 l8 4 M10 46 h9 M106 24 l-8 4 M110 46 h-9" stroke="{LAVD}" stroke-width="3" fill="none"/></svg>"""
PDFDOC = f"""<svg viewBox="0 0 120 100"><ellipse cx="60" cy="92" rx="36" ry="5" fill="{MINT}"/>
<path d="M30 8 h40 l20 20 v60 a4 4 0 0 1 -4 4 h-56 a4 4 0 0 1 -4 -4 v-76 a4 4 0 0 1 4 -4z" fill="{CREAM}"/><path d="M70 8 v20 h20" fill="{LAV}"/>
<rect x="34" y="50" width="34" height="16" rx="5" fill="{PEACH}"/><path d="M40 58 h22" stroke="{INK2}" stroke-width="3"/><path d="M40 30 h20 M40 40 h26" stroke="{LAVD}" stroke-width="3"/>
<circle cx="76" cy="72" r="10" fill="{BLUE}"/><path d="M83 79 l9 9" stroke="{INK2}" stroke-width="4"/></svg>"""
DBICON = f"""<svg viewBox="0 0 120 100"><ellipse cx="60" cy="92" rx="34" ry="4" fill="{MINT}"/>
<path d="M30 22 v50 c0 8 13 14 30 14 s30 -6 30 -14 v-50" fill="{BLUE}"/><ellipse cx="60" cy="22" rx="30" ry="12" fill="{LAV}"/>
<path d="M30 40 c0 8 13 14 30 14 s30 -6 30 -14 M30 57 c0 8 13 14 30 14 s30 -6 30 -14" fill="none"/></svg>"""
CODEWIN = f"""<svg viewBox="0 0 120 100"><ellipse cx="60" cy="92" rx="40" ry="4" fill="{MINT}"/>
<rect x="12" y="14" width="96" height="68" rx="10" fill="{CREAM}"/><path d="M12 24 a10 10 0 0 1 10 -10 h76 a10 10 0 0 1 10 10 v6 h-96z" fill="{LAVD}"/>
<circle cx="24" cy="22" r="2.5" fill="{PEACH}"/><circle cx="33" cy="22" r="2.5" fill="{MINT}"/>
<path d="M44 46 l-12 10 12 10 M76 46 l12 10 -12 10 M66 42 l-12 28" fill="none" stroke="{INK2}" stroke-width="4"/></svg>"""
CALC = f"""<svg viewBox="0 0 120 100"><ellipse cx="60" cy="92" rx="30" ry="4" fill="{MINT}"/>
<rect x="30" y="8" width="60" height="80" rx="10" fill="{LAV}"/><rect x="38" y="16" width="44" height="20" rx="5" fill="{BLUE}"/>
<g fill="{PEACH}"><circle cx="44" cy="50" r="5"/><circle cx="60" cy="50" r="5"/><circle cx="76" cy="50" r="5"/><circle cx="44" cy="66" r="5"/><circle cx="60" cy="66" r="5"/></g><circle cx="76" cy="68" r="5" fill="{LAVD}"/><circle cx="44" cy="80" r="0"/>
<path d="M70 24 h8 M74 20 v8" stroke="{INK2}" stroke-width="2.5" fill="none"/></svg>"""
FLASK = f"""<svg viewBox="0 0 120 100"><ellipse cx="60" cy="92" rx="34" ry="4" fill="{MINT}"/>
<path d="M48 8 h24 M52 8 v28 L28 76 a10 10 0 0 0 9 14 h46 a10 10 0 0 0 9 -14 L68 36 V8" fill="{CREAM}"/>
<path d="M37 64 h46 l8 14 a8 8 0 0 1 -8 12 h-46 a8 8 0 0 1 -8 -12z" fill="{MINT}"/><circle cx="52" cy="76" r="4" fill="{CREAM}"/><circle cx="68" cy="70" r="3" fill="{CREAM}"/>
<circle cx="94" cy="26" r="5" fill="{PEACH}"/><circle cx="26" cy="38" r="4" fill="{BLUE}"/></svg>"""
STAR = f'<svg viewBox="0 0 40 40"><path d="M20 3 l5 11 12 1.5 -9 8 2.5 12 -10.5 -6 -10.5 6 2.5 -12 -9 -8 12 -1.5z" fill="{PEACH}" stroke="{INK2}" stroke-width="2.5" stroke-linejoin="round"/></svg>'
SQUIGGLE = f'<svg viewBox="0 0 80 20"><path d="M4 12 q9 -12 18 0 t18 0 t18 0 t18 0" fill="none" stroke="{LAVD}" stroke-width="4" stroke-linecap="round"/></svg>'
CLOUD = f'<svg viewBox="0 0 90 50"><path d="M20 44 a14 14 0 0 1 2 -28 a20 20 0 0 1 38 -4 a16 16 0 0 1 14 32z" fill="#fff" stroke="{INK2}" stroke-width="2.5" stroke-linejoin="round"/></svg>'
PENCIL = f'<svg viewBox="0 0 90 30"><g stroke="{INK2}" stroke-width="2.5" stroke-linejoin="round"><rect x="20" y="6" width="52" height="18" rx="3" fill="{PEACH}"/><path d="M20 6 L4 15 L20 24z" fill="{SKIN}"/><rect x="72" y="6" width="12" height="18" rx="3" fill="{LAVD}"/></g></svg>'

ART = {"student": STUDENT, "robot": ROBOT, "book": BOOK, "calendar": CALENDAR, "checklist": CHECKLIST,
       "trophy": TROPHY, "wallet": WALLET, "chat": CHAT, "notebook": NOTEBOOK, "clipboard": CLIPBOARD, "bulb": BULB,
       "pdf": PDFDOC, "db": DBICON, "code": CODEWIN, "calc": CALC, "flask": FLASK,
       "star": STAR, "squiggle": SQUIGGLE, "cloud": CLOUD, "pencil": PENCIL}

import re as _re
def _outline(svg):
    if svg.lstrip().startswith("<svg") and "<g stroke=" not in svg[:260] and 'viewBox="0 0 40 40"' not in svg and 'viewBox="0 0 80 20"' not in svg and 'viewBox="0 0 90' not in svg:
        svg = _re.sub(r'(<ellipse [^>]*fill="var(--mint)")/>', r'\1 stroke="none"/>', svg)
        m = _re.match(r'(<svg[^>]*>)', svg)
        return m.group(1) + '<g stroke="var(--ink)" stroke-width="2.6" stroke-linejoin="round" stroke-linecap="round">' + svg[m.end():-6] + '</g></svg>'
    return svg
ART = {k: _outline(v) for k, v in ART.items()}

SUBJECT_MAP = [
    (("dbms", "database", "sql", "data"), "db"),
    (("code", "program", "python", "java", "software", "web", "operating", "os", "computer", "network"), "code"),
    (("math", "discrete", "statist", "calcul", "algebra", "ada", "algorithm", "dsa", "dms"), "calc"),
    (("chem", "physic", "science", "bio", "lab"), "flask"),
    (("ai", "ml", "machine", "neural", "learning", "intelligen"), "bulb"),
]


def pip(mood="happy", size="md"):
    if mood not in ("happy", "think", "cheer", "sleep"):
        mood = "happy"
    return Markup(f'<span class="art art-{size} pip-art">{_pip(mood)}</span>')


def subject_art(name, size="sm"):
    n = (name or "").lower()
    key = "book"
    for words, art_name in SUBJECT_MAP:
        if any(w in n for w in words):
            key = art_name
            break
    return art(key, size)


def art(name, size="md"):
    svg = ART.get(name)
    if svg is None:
        return Markup("")
    return Markup(f'<span class="art art-{size}" aria-hidden="false">{svg}</span>')
