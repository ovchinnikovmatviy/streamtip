from string import Template

COLORS = dict(
    bg="#111214", surface="#191B1E", field="#141517", border="#2B2D31",
    text="#EDEEF0", muted="#A5A9B1", accent="#A9C6A0", ink="#182219",
    success="#55B886", error="#E18484", warning="#D6B477",
)
MARGIN, GAP, SMALL = 24, 16, 8
STYLE = Template("""
QWidget { background:transparent; color:$text; font-size:14px }
QWidget#page, QScrollArea, QWidget#window { background:$bg; border:0 }
QFrame#summary { background:$surface; border:1px solid $border; border-radius:9px }
QFrame#line { background:$border; border:0 }
QLabel { color:$muted; font-size:12px }
QLabel#brand { color:$text; font-size:22px; font-weight:600; letter-spacing:-0.6px }
QLabel#title { color:$text; font-size:18px; font-weight:600 }
QLabel#value { color:$text; font-size:30px; font-weight:500; font-family:Menlo }
QLabel#number { color:$text; font-size:14px; font-family:Menlo }
QLabel#mono { font-family:Menlo; font-size:12px }
QLabel#comment { font-size:13px }
QLabel#caption { color:$text; font-weight:500 }
QLineEdit, QPushButton {
    border:1px solid #44474d; border-radius:7px; padding:0 12px;
    min-height:36px; max-height:36px; background:$field;
    selection-background-color:$accent; selection-color:$ink;
}
QLineEdit:hover, QPushButton:hover { border-color:$muted }
QPushButton { background:$surface; font-weight:500 }
QPushButton:hover { background:#25282b }
QPushButton:pressed { background:#33373a }
QPushButton#preset { min-height:30px; max-height:30px; font-size:13px }
QPushButton:checked { background:#223026; border-color:$accent; color:$accent }
QPushButton#primary { background:$accent; color:$ink; border-color:$accent; font-weight:600 }
QPushButton#primary:hover { background:#bad7b2 }
QPushButton#primary:pressed { background:#90ad88 }
QPushButton:disabled, QPushButton#primary:disabled, QLineEdit:disabled {
    color:#838790; background:$surface; border-color:$border;
}
QLineEdit:focus, QPushButton:focus, QPushButton#primary:focus {
    border:2px solid $text; padding:0 11px; min-height:34px; max-height:34px;
}
QPushButton#preset:focus { min-height:28px; max-height:28px }
QToolTip { color:$text; background:$surface; border:1px solid $border; padding:6px }
""").substitute(COLORS)
STYLE += f"""
QTextEdit {{ background:transparent; color:{COLORS['muted']}; font-size:13px; padding:0; border:0 }}
"""
