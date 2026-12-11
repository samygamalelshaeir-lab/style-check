"""The app window.

Arabic first, English one click away. One job: paste text, get an estimate with
a confidence figure, and never a verdict about whether the story is true.

Deliberate behaviour, all of it measured rather than assumed:

- Arabic and English each have their own model. Text in any other script gets a
  plain answer that the app only judges Arabic and English, and no number.
- Short text still gets an estimate, with the weakness stated next to it.
- Arabic results always carry an "experimental" badge: the Arabic model scores
  at chance when it is tested on fact-checkers it was not trained on, and the
  window says so instead of hiding it in the README.
"""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QGuiApplication
from PySide6.QtWidgets import (QApplication, QFrame, QHBoxLayout, QLabel,
                               QProgressBar, QPushButton, QTextEdit, QVBoxLayout,
                               QWidget)

sys.path.insert(0, str(Path(__file__).resolve().parent))
from preprocess import prepare, prepare_arabic  # noqa: E402
from scorer import Model  # noqa: E402

APP_NAME = "كاشف الأسلوب"

# Arabic: "experimental" shows the estimate with the measured warning attached.
# "none" gives no number at all and explains why. Flipping this one line is the
# whole change; the app, the tests and the exe stay the same otherwise.
ARABIC_MODE = "experimental"
SHORT_TEXT_WORDS = 40
UNCLEAR_BELOW = 0.60

TEXT = {
    "ar": {
        "title": "كاشف الأسلوب",
        "subtitle": "تقدير من طريقة الكتابة، مش حكم على الخبر",
        "placeholder": "الصق نص الخبر هنا… كل ما النص يبقى أطول، التقدير يبقى أوضح.",
        "button": "قدّر",
        "clear": "مسح",
        "copy": "انسخ النتيجة",
        "lang_switch": "English",
        "result_title": "التقدير",
        "conf": "قوة التقدير",
        "verdict_fake": "أسلوب الكتابة أقرب للأخبار غير الموثوقة",
        "verdict_real": "أسلوب الكتابة أقرب للأخبار الموثوقة",
        "verdict_unclear": "التقدير مش واضح",
        "unclear_note": "الأسلوب بين الاتنين، فمفيش تقدير تقدر تعتمد عليه.",
        "empty": "الصق نص الأول.",
        "other_lang_title": "مفيش تقدير للنص ده",
        "other_lang": "البرنامج بيقدّر عربي وإنجليزي بس. النص اللي لصقته مش واحد منهم، "
                      "فمش هيديك رقم، لأن الرقم هنا هيبقى تخمين مش تقدير.",
        "short_note": "النص قصير (أقل من 40 كلمة)، والتقدير على نص قصير أضعف بكتير.",
        "ar_experimental_title": "تقدير عربي تجريبي",
        "ar_experimental": "الموديل العربي اتدرب على بيانات تحقق من صحة الادعاءات. لما اتجرّب "
                           "على جهات تحقق تانية ما كانش بيفرّق (نتيجة حوالي 0.5، يعني زي التخمين)، "
                           "فخد الرقم ده كإشارة ضعيفة مش كنتيجة.",
        "ar_none_title": "مفيش تقدير عربي",
        "ar_none": "البرنامج مش بيدي رقم للعربي دلوقتي. الموديل العربي اتدرب على بيانات "
                   "تحقق من صحة الادعاءات، ولما اتجرّب على جهات تحقق تانية ما كانش بيفرّق "
                   "(نتيجة حوالي 0.5، يعني زي التخمين). رقم بالشكل ده مش تقدير، فمفيش رقم.",
        "lang_ar": "اللغة: عربي",
        "lang_en": "اللغة: إنجليزي",
        "disclaimer_title": "اقرأ ده قبل ما تعتمد على أي رقم",
        "disclaimer": [
            "ده تقدير من أسلوب الكتابة والكلمات، مش فحص للحقائق.",
            "البرنامج مش بيتحقق من المصدر، ولا من كاتب الخبر، ولا من تاريخ النشر.",
            "النتيجة مش حكم إن الخبر صحيح أو غلط، ومفيش أي نسبة «صحة» في الشاشة.",
            "الرقم اللي بتشوفه هو قوة التقدير من الموديل على النص ده، مش احتمال إن الخبر صح.",
        ],
        "conf_note": "الرقم معناه إن الموديل، في نصوص زي دي، بيطلع صح في حوالي {pct} من كل 100 حالة. "
                     "مش معناه إن الخبر صح أو غلط بنفس النسبة.",
        "copied": "النتيجة اتنسخت.",
    },
    "en": {
        "title": "Style Check",
        "subtitle": "An estimate from how it is written, not a verdict on the story",
        "placeholder": "Paste the article here. The longer the text, the clearer the estimate.",
        "button": "Estimate",
        "clear": "Clear",
        "copy": "Copy result",
        "lang_switch": "العربية",
        "result_title": "Estimate",
        "conf": "Strength of the estimate",
        "verdict_fake": "The writing style is closer to unreliable news",
        "verdict_real": "The writing style is closer to reliable news",
        "verdict_unclear": "The estimate is unclear",
        "unclear_note": "The style sits between the two, so there is no estimate worth relying on.",
        "empty": "Paste some text first.",
        "other_lang_title": "No estimate for this text",
        "other_lang": "This app estimates Arabic and English only. What you pasted is neither, "
                      "so it gives no number: a number here would be a guess wearing a percentage.",
        "short_note": "The text is short (under 40 words). Estimates on short text are much weaker.",
        "ar_experimental_title": "Experimental Arabic estimate",
        "ar_experimental": "The Arabic model was trained on fact-checking data. Tested on "
                           "fact-checkers it never saw, it did not separate the two classes "
                           "(macro-F1 about 0.5, i.e. chance), so treat this number as a weak "
                           "signal, not a result.",
        "ar_none_title": "No Arabic estimate",
        "ar_none": "The app gives no number for Arabic right now. The Arabic model was trained "
                   "on fact-checking data and, tested on fact-checkers it never saw, it did not "
                   "separate the two classes (macro-F1 about 0.5, i.e. chance). A number from "
                   "that is not an estimate, so there is no number.",
        "lang_ar": "Language: Arabic",
        "lang_en": "Language: English",
        "disclaimer_title": "Read this before you trust any number",
        "disclaimer": [
            "This is an estimate from writing style and wording. It does not fact-check.",
            "It does not check the source, the author, or the publication date.",
            "It is not a verdict on whether the story is true, and there is no 'truth score' here.",
            "The number is the model's strength of estimate on this text, not the chance the story is true.",
        ],
        "conf_note": "What the number means: on texts like this one, the model was right about "
                     "{pct}% of the time. It is not the chance that the story is true.",
        "copied": "Result copied.",
    },
}


# English function words. A French or Spanish paragraph uses the Latin alphabet
# too, so the script alone cannot tell English from not-English; this can.
EN_FUNCTION_WORDS = {
    "the", "of", "and", "to", "in", "a", "is", "that", "for", "on", "as", "with",
    "was", "were", "are", "be", "been", "by", "it", "from", "at", "this", "which",
    "but", "not", "or", "have", "has", "had", "they", "he", "she", "we", "you",
    "his", "her", "their", "its", "an", "will", "would", "said", "after", "who",
    "than", "into", "about", "over", "also", "more", "when", "there", "these",
}

# Letters used by Persian and Urdu but not by Arabic. If they show up in numbers,
# the text is Arabic script but not Arabic.
NON_ARABIC_SCRIPT = set("پچژگکیٹڈڑںھے")


def detect_language(text: str) -> str:
    """Arabic, English, or something else.

    Script first, then a function-word check for Latin text, because French,
    German and Turkish are all Latin script and must not be handed to the
    English model.
    """
    arabic = sum(1 for ch in text if "\u0600" <= ch <= "\u06ff")
    latin = sum(1 for ch in text if ("a" <= ch <= "z") or ("A" <= ch <= "Z"))
    letters = arabic + latin
    if letters == 0:
        return "other"

    if arabic / letters > 0.30:
        foreign = sum(1 for ch in text if ch in NON_ARABIC_SCRIPT)
        if foreign >= 3 and foreign / max(arabic, 1) > 0.01:
            return "other"
        return "ar"

    if latin / letters > 0.30:
        tokens = [t.strip(".,;:!?\"'()").lower() for t in text.split()]
        tokens = [t for t in tokens if t]
        if not tokens:
            return "other"
        hits = sum(1 for t in tokens if t in EN_FUNCTION_WORDS)
        return "en" if hits / len(tokens) >= 0.08 else "other"

    return "other"


def resource_path(name: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    for candidate in (base / "models" / name, base / name):
        if candidate.exists():
            return candidate
    return base / "models" / name


class App(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.ui_lang = "ar"
        self.models: dict[str, Model] = {}
        for lang in ("en", "ar"):
            path = resource_path(f"model_{lang}.json")
            if path.exists():
                self.models[lang] = Model.load(path)
        self.setWindowTitle(APP_NAME)
        self.resize(980, 760)
        self._build()
        self._apply_language()

    # -- layout ------------------------------------------------------------
    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(26, 22, 26, 18)
        root.setSpacing(12)

        self.title = QLabel()
        self.title.setObjectName("title")
        self.subtitle = QLabel()
        self.subtitle.setObjectName("subtitle")
        self.lang_button = QPushButton()
        self.lang_button.setObjectName("ghost")
        self.lang_button.clicked.connect(self._toggle_language)

        head = QHBoxLayout()
        head.addWidget(self.title)
        head.addStretch(1)
        head.addWidget(self.lang_button)
        root.addLayout(head)
        root.addWidget(self.subtitle)

        self.input = QTextEdit()
        self.input.setObjectName("input")
        self.input.setMinimumHeight(240)
        self.input.setLayoutDirection(Qt.LeftToRight)
        root.addWidget(self.input, 3)

        buttons = QHBoxLayout()
        self.run_button = QPushButton()
        self.run_button.setObjectName("primary")
        self.run_button.clicked.connect(self._run)
        self.clear_button = QPushButton()
        self.clear_button.setObjectName("ghost")
        self.clear_button.clicked.connect(lambda: self.input.clear())
        self.copy_button = QPushButton()
        self.copy_button.setObjectName("ghost")
        self.copy_button.clicked.connect(self._copy)
        buttons.addWidget(self.run_button)
        buttons.addWidget(self.clear_button)
        buttons.addStretch(1)
        buttons.addWidget(self.copy_button)
        root.addLayout(buttons)

        self.card = QFrame()
        self.card.setObjectName("card")
        card_layout = QVBoxLayout(self.card)
        card_layout.setContentsMargins(18, 14, 18, 14)
        card_layout.setSpacing(8)
        self.verdict = QLabel()
        self.verdict.setObjectName("verdict")
        self.verdict.setWordWrap(True)
        self.meta = QLabel()
        self.meta.setObjectName("meta")
        self.meta.setWordWrap(True)
        self.bar = QProgressBar()
        self.bar.setObjectName("bar")
        self.bar.setRange(0, 100)
        self.bar.setValue(0)
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(10)
        self.conf_label = QLabel()
        self.conf_label.setObjectName("conf")
        self.note = QLabel()
        self.note.setObjectName("note")
        self.note.setWordWrap(True)
        self.notes_box = QVBoxLayout()
        self.notes_box.setSpacing(6)
        card_layout.addWidget(self.verdict)
        card_layout.addWidget(self.meta)
        card_layout.addWidget(self.conf_label)
        card_layout.addWidget(self.bar)
        card_layout.addWidget(self.note)
        card_layout.addLayout(self.notes_box)
        root.addWidget(self.card, 0)

        self.disc_title = QLabel()
        self.disc_title.setObjectName("discTitle")
        root.addWidget(self.disc_title)
        self.disc = QLabel()
        self.disc.setObjectName("disc")
        self.disc.setWordWrap(True)
        self.disc.setTextInteractionFlags(Qt.TextSelectableByMouse)
        root.addWidget(self.disc)
        root.addStretch(1)

        self.setStyleSheet(STYLE)

    # -- language ----------------------------------------------------------
    def _toggle_language(self) -> None:
        self.ui_lang = "en" if self.ui_lang == "ar" else "ar"
        self._apply_language()

    def _apply_language(self) -> None:
        t = TEXT[self.ui_lang]
        rtl = self.ui_lang == "ar"
        self.setLayoutDirection(Qt.RightToLeft if rtl else Qt.LeftToRight)
        self.setWindowTitle(t["title"])
        self.title.setText(t["title"])
        self.subtitle.setText(t["subtitle"])
        self.lang_button.setText(t["lang_switch"])
        self.input.setPlaceholderText(t["placeholder"])
        self.run_button.setText(t["button"])
        self.clear_button.setText(t["clear"])
        self.copy_button.setText(t["copy"])
        self.disc_title.setText(t["disclaimer_title"])
        self.disc.setText("\n".join("• " + line for line in t["disclaimer"]))
        if not self.result_state:
            self.verdict.setText(t["result_title"])
            self.meta.setText("")
            self.conf_label.setText("")
            self.note.setText("")

    # -- actions -----------------------------------------------------------
    def _run(self) -> None:
        t = TEXT[self.ui_lang]
        raw = self.input.toPlainText().strip()
        if not raw:
            self._show_plain(t["empty"])
            return

        lang = detect_language(raw)
        self.input.setLayoutDirection(Qt.RightToLeft if lang == "ar" else Qt.LeftToRight)
        if lang == "other":
            self._show_other(t)
            return

        if lang == "ar" and ARABIC_MODE == "none":
            self._show_no_arabic(t)
            return

        prepared = prepare_arabic(raw) if lang == "ar" else prepare(raw, strip_cues=True)
        words = len(raw.split())
        result = self.models[lang].score(prepared)
        p_real = result["p_real"]
        confidence = max(p_real, 1.0 - p_real)
        self.result_state = {"lang": lang, "p_real": p_real, "confidence": confidence, "words": words}

        if confidence < UNCLEAR_BELOW:
            verdict = t["verdict_unclear"]
            colour = "#8a6d1f"
        elif p_real >= 0.5:
            verdict = t["verdict_real"]
            colour = "#1f6f43"
        else:
            verdict = t["verdict_fake"]
            colour = "#a03030"

        self.verdict.setText(verdict)
        self.verdict.setStyleSheet(f"color: {colour};")
        self.meta.setText(t["lang_ar"] if lang == "ar" else t["lang_en"])
        pct = min(99, round(confidence * 100))
        self.conf_label.setText(f"{t['conf']}: {pct}%")
        self.bar.setValue(int(round(confidence * 100)))
        self.bar.setStyleSheet(
            "QProgressBar { background: #ece7dc; border: none; border-radius: 5px; }"
            f"QProgressBar::chunk {{ background: {colour}; border-radius: 5px; }}")
        self.note.setText(t["conf_note"].format(pct=pct))

        while self.notes_box.count():
            item = self.notes_box.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        if words < SHORT_TEXT_WORDS:
            self._add_note(t["short_note"])
        if confidence < UNCLEAR_BELOW:
            self._add_note(t["unclear_note"])
        if lang == "ar":
            self._add_note(f"<b>{t['ar_experimental_title']}</b><br>{t['ar_experimental']}", warn=True)

    def _show_no_arabic(self, t: dict) -> None:
        """Arabic with no number: the honest answer when the model cannot judge."""
        self.result_state = {"lang": "ar-none"}
        self.verdict.setText(t["ar_none_title"])
        self.verdict.setStyleSheet("color: #7a3b12;")
        self.meta.setText(t["lang_ar"])
        self.conf_label.setText("")
        self.note.setText(t["ar_none"])
        self.bar.setValue(0)
        while self.notes_box.count():
            item = self.notes_box.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def _show_other(self, t: dict) -> None:
        self.result_state = {"lang": "other"}
        self.verdict.setText(t["other_lang_title"])
        self.verdict.setStyleSheet("color: #444;")
        self.meta.setText("")
        self.conf_label.setText("")
        self.note.setText(t["other_lang"])
        self.bar.setValue(0)
        while self.notes_box.count():
            item = self.notes_box.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def _show_plain(self, message: str) -> None:
        self.result_state = None
        self.verdict.setText(message)
        self.meta.setText("")
        self.conf_label.setText("")
        self.note.setText("")
        self.bar.setValue(0)

    def _add_note(self, text: str, warn: bool = False) -> None:
        label = QLabel(text)
        label.setWordWrap(True)
        label.setObjectName("warn" if warn else "note2")
        label.setTextFormat(Qt.RichText)
        self.notes_box.addWidget(label)

    def _copy(self) -> None:
        t = TEXT[self.ui_lang]
        state = getattr(self, "result_state", None)
        if not state:
            return
        if state.get("lang") == "ar-none":
            body = f"{t['ar_none_title']}\n{t['ar_none']}"
        elif state.get("lang") == "other":
            body = f"{t['other_lang_title']}\n{t['other_lang']}"
        else:
            pct = round(state["confidence"] * 100)
            body = "\n".join([
                self.verdict.text(),
                f"{t['conf']}: {pct}%",
                self.meta.text(),
                "",
                t["disclaimer_title"] + ":",
                *("• " + line for line in t["disclaimer"]),
            ])
        QGuiApplication.clipboard().setText(body)
        self.note.setText(t["copied"])

    result_state = None


STYLE = """
QWidget { background: #f6f4ef; color: #1b1b1b; font-family: 'Segoe UI', 'Cairo', 'DejaVu Sans'; font-size: 15px; }
#title { font-size: 26px; font-weight: 700; color: #14342b; }
#subtitle { color: #5a5a52; font-size: 14px; }
#input { background: #ffffff; border: 1px solid #d8d3c7; border-radius: 10px; padding: 10px;
         font-size: 15px; selection-background-color: #cfe3d8; }
#primary { background: #14342b; color: #ffffff; border: none; border-radius: 8px;
           padding: 10px 26px; font-weight: 600; }
#primary:hover { background: #1d4a3c; }
#ghost { background: transparent; border: 1px solid #cfc9bb; border-radius: 8px; padding: 8px 16px; }
#ghost:hover { background: #ece7dc; }
#card { background: #ffffff; border: 1px solid #e2ddd1; border-radius: 12px; }
#verdict { font-size: 20px; font-weight: 700; }
#meta { color: #6b6b62; font-size: 13px; }
#conf { font-size: 15px; font-weight: 600; color: #14342b; }
#bar { background: #ece7dc; border-radius: 5px; }
#barFill { background: #14342b; border-radius: 5px; }
#note { color: #55554d; font-size: 13px; }
#note2 { color: #55554d; font-size: 13px; background: #f6f4ef; border-radius: 6px; padding: 6px 8px; }
#warn { color: #7a3b12; font-size: 13px; background: #fdf1e3; border-radius: 6px; padding: 8px 10px; }
#discTitle { font-weight: 700; color: #14342b; font-size: 14px; }
#disc { color: #4c4c45; font-size: 13px; background: #efeadf; border-radius: 8px; padding: 10px 12px; }
"""


def main() -> None:
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setFont(QFont("Segoe UI", 10))
    window = App()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
