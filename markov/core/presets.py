from __future__ import annotations

from dataclasses import dataclass

from .markov import Rule, parse_rules


@dataclass(frozen=True)
class Preset:
    key: str
    title: str
    description: str
    alphabet: str
    sample_input: str
    expected_output: str
    rules_text: str

    @property
    def rules(self) -> list[Rule]:
        return parse_rules(self.rules_text)


PRESETS: tuple[Preset, ...] = (
    Preset(
        key="unary_sum",
        title="Сумма чисел в унарной системе",
        description="Удаляет знак «+», склеивая две цепочки единиц.",
        alphabet="1+",
        sample_input="111+11",
        expected_output="11111",
        rules_text="+ -> ε",
    ),
    Preset(
        key="binary_inc",
        title="Инкремент двоичного числа",
        description="Бегунок # доходит до конца слова, затем маркер | переносит единицу влево.",
        alphabet="01",
        sample_input="1011",
        expected_output="1100",
        rules_text=(
            "#0 -> 0#\n"
            "#1 -> 1#\n"
            "# -> |\n"
            "1| -> |0\n"
            "0| ->. 1\n"
            "| ->. 1\n"
            "ε -> #"
        ),
    ),
    Preset(
        key="reverse",
        title="Обращение слова над алфавитом {a, b}",
        description="Буквы по одной переносятся в начало через переносчики A и B.",
        alphabet="ab",
        sample_input="abb",
        expected_output="bba",
        rules_text=(
            "aA -> Aa\n"
            "aB -> Ba\n"
            "bA -> Ab\n"
            "bB -> Bb\n"
            "^A -> ^a\n"
            "^B -> ^b\n"
            "|a -> A|\n"
            "|b -> B|\n"
            "| -> ε\n"
            "^ ->. ε\n"
            "ε -> ^|"
        ),
    ),
    Preset(
        key="remove_spaces",
        title="Удаление пробелов из текста",
        description="Каждый пробел заменяется пустой строкой.",
        alphabet="",
        sample_input="н о р м а л ь н ы й   а л г о р и т м",
        expected_output="нормальныйалгоритм",
        rules_text='" " -> ε',
    ),
    Preset(
        key="text_replace",
        title="Замена слов в тексте",
        description="Заменяет каждое вхождение слова «кот» на «кошка».",
        alphabet="",
        sample_input="кот и кот",
        expected_output="кошка и кошка",
        rules_text="кот -> кошка",
    ),
)

PRESETS_BY_KEY = {preset.key: preset for preset in PRESETS}


def get_preset(key: str) -> Preset:
    return PRESETS_BY_KEY[key]
