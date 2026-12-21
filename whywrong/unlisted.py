"""Plausible wrong rules that are deliberately NOT in the library.

The app never loads these as answers. They create the "unlisted" sample
students and measure whether WhyWrong admits it doesn't know.
"""
SUBTRACTION = {
    "reduces next column but still flips digits": """
def rule(a, b):
    top = digits(a)
    bot = digits(b, len(top))
    out = []
    owe = 0
    for i in range(len(top)):
        t = top[i] - owe
        owe = 0
        if t < bot[i]:
            owe = 1
        out = out + [abs(t - bot[i])]
    return number(out)""",
    "copies the bottom digit when the top is too small": """
def rule(a, b):
    top = digits(a)
    bot = digits(b, len(top))
    out = []
    for i in range(len(top)):
        out = out + [top[i] - bot[i] if top[i] >= bot[i] else bot[i]]
    return number(out)""",
    "copies the top digit when it is too small": """
def rule(a, b):
    top = digits(a)
    bot = digits(b, len(top))
    out = []
    for i in range(len(top)):
        out = out + [top[i] - bot[i] if top[i] >= bot[i] else top[i]]
    return number(out)""",
}
FRACTIONS = {
    "right top, larger bottom": "def rule(n1, d1, n2, d2):\n    return [n1 * d2 + n2 * d1, max(d1, d2)]",
    "multiplies tops, adds bottoms": "def rule(n1, d1, n2, d2):\n    return [n1 * n2, d1 + d2]",
    "adds each top to the other bottom": "def rule(n1, d1, n2, d2):\n    return [n1 + d2 + n2 + d1, d1 * d2]",
}
