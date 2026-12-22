"""Known wrong rules, written in the same restricted language the AI must use.

These are error patterns long described in maths-education work on "buggy
procedures" (Brown & Burton, 1978, and later). `digits` lists units first.
"""


def R(id, name, why, teach, source):
    return dict(id=id, name=name, why=why, teach=teach, source=source.strip(), origin="library")


def _columns(setup, inner):
    """A subtraction rule that works column by column, starting from the units."""
    head = "def rule(a, b):\n    top = digits(a)\n    bot = digits(b, len(top))\n    out = []\n"
    loop = "    for i in range(len(top)):\n"
    ind = lambda text, n: "".join(" " * n + l + "\n" for l in text.strip("\n").split("\n")) if text else ""
    return head + ind(setup, 4) + loop + ind(inner, 8) + "    return number(out)"


SUBTRACTION = [
    R("smaller-from-larger", "Takes the smaller digit from the larger one",
      "In each column the student subtracts the smaller digit from the larger, whichever is on top. Borrowing never happens.",
      "Use base-ten blocks for 52 − 27. Ask: “You have 2 ones. Can you hand me 7?” Let the student feel the need to break open a ten.",
      _columns("", "out = out + [abs(top[i] - bot[i])]")),
    R("borrow-no-reduce", "Borrows, but never reduces the next column",
      "The student adds ten to the column that needs it, but forgets to take that ten away from the next column.",
      "Have the student cross out the tens digit and write the new one before subtracting any ones. Then check by adding the answer back.",
      _columns("", "out = out + [(top[i] - bot[i]) % 10]")),
    R("zero-when-stuck", "Writes 0 when the top digit is too small",
      "When the top digit is smaller, the student decides nothing can be taken away and writes 0.",
      "Ask whether 52 − 27 = 30 can be right by checking 30 + 27. Then show where the extra ones come from.",
      _columns("", "out = out + [max(0, top[i] - bot[i])]")),
    R("borrow-adds", "Adds one to the next column after borrowing",
      "The student mixes up borrowing with carrying in addition: after borrowing, the next column goes up by one instead of down.",
      "Compare carrying and borrowing side by side with blocks. Ask: “Did we put a ten in, or take one out?”",
      _columns("extra = 0", """
t = top[i] + extra
extra = 0
if t < bot[i]:
    t = t + 10
    extra = 1
out = out + [(t - bot[i]) % 10]""")),
    R("always-borrow", "Borrows in every column, even when not needed",
      "The student reduces the next column each time, as if borrowing were a step that always happens.",
      "Before each column, ask one question: “Is the top digit big enough?” Mix sums that need borrowing with sums that don’t.",
      _columns("", """
t = top[i]
if i > 0:
    t = t - 1
out = out + [(t - bot[i]) % 10]""")),
    R("zero-minus-n-is-n", "Copies the bottom digit when the top is 0",
      "When the top digit is 0, the student just copies the bottom digit. Everything else is done correctly.",
      "Act it out: “You have 0 sweets. Can you give me 6?” Then practise sums with a 0 in the top number.",
      _columns("owe = 0", """
if top[i] == 0 and bot[i] > 0:
    out = out + [bot[i]]
    owe = 0
else:
    t = top[i] - owe
    owe = 0
    if t < bot[i]:
        t = t + 10
        owe = 1
    out = out + [t - bot[i]]""")),
    R("zero-minus-n-is-0", "Writes 0 when the top digit is 0",
      "When the top digit is 0, the student writes 0. Everything else is done correctly.",
      "Check by adding back: does the answer plus the bottom number make the top number? Then regroup a 0 with blocks.",
      _columns("owe = 0", """
if top[i] == 0:
    out = out + [0]
    owe = 0
else:
    t = top[i] - owe
    owe = 0
    if t < bot[i]:
        t = t + 10
        owe = 1
    out = out + [t - bot[i]]""")),
    R("borrow-from-zero-stops", "Turns 0 into 9 but stops there",
      "When borrowing from a 0, the student changes it to 9 but never takes one from the column after it.",
      "Use 403 as 4 hundreds, 0 tens, 3 ones. Break a hundred into ten tens first, then break one of those tens.",
      _columns("owe = 0", """
t = top[i]
if owe and t == 0:
    t = 9
    owe = 0
else:
    t = t - owe
    owe = 0
if t < bot[i]:
    t = t + 10
    owe = 1
out = out + [t - bot[i]]""")),
    R("borrow-skips-zero", "Skips over a 0 when borrowing",
      "The next digit is 0, so the student borrows from the one after it and leaves the 0 as it was.",
      "Ask what a hundred becomes when it is broken up: ten tens, not ten ones. Draw each exchange.",
      _columns("", """
t = top[i]
if t < bot[i]:
    t = t + 10
    j = i + 1
    while j < len(top) - 1 and top[j] == 0:
        j = j + 1
    if j < len(top):
        top[j] = top[j] - 1
out = out + [(t - bot[i]) % 10]""")),
    R("stops-early", "Stops when the bottom number runs out",
      "The student only works in columns where both numbers have a digit, so the leftover digits on the left vanish.",
      "Write the bottom number with a 0 in the empty place. Ask: “If I take nothing away, what is left?”",
      """
def rule(a, b):
    top = digits(a)
    bot = digits(b)
    out = []
    owe = 0
    for i in range(min(len(top), len(bot))):
        t = top[i] - owe
        owe = 0
        if t < bot[i]:
            t = t + 10
            owe = 1
        out = out + [t - bot[i]]
    return number(out)"""),
    R("adds-instead", "Adds instead of subtracting",
      "The student adds the two numbers, perhaps without noticing the sign.",
      "Ask the student to circle the sign and say the sum aloud before starting. Check the answer is smaller than the top number.",
      "def rule(a, b):\n    return a + b"),
]


def F(expr, setup=""):
    return "def rule(n1, d1, n2, d2):\n" + (f"    {setup}\n" if setup else "") + f"    return [{expr}]"


FRACTIONS = [
    R("add-tops-bottoms", "Adds the tops and adds the bottoms",
      "The student treats a fraction as two separate whole numbers and adds each pair.",
      "Try 1/2 + 1/2. This rule gives 2/4, which is still a half. Ask: “Can two halves make a half?”",
      F("n1 + n2, d1 + d2")),
    R("add-tops-multiply-bottoms", "Multiplies the bottoms but leaves the tops alone",
      "The student knows the bottoms must match and multiplies them, but never scales the tops to fit.",
      "Shade 1/2 on a strip of six. How many sixths is that? Show that the top has to change with the bottom.",
      F("n1 + n2, d1 * d2")),
    R("lcd-no-scale", "Finds a common bottom but leaves the tops alone",
      "The student finds the lowest common denominator correctly, then adds the original tops.",
      "Ask for an equal fraction first: 1/4 = ?/12. Only add once both fractions have been rewritten.",
      F("n1 + n2, lcm(d1, d2)")),
    R("larger-bottom", "Adds the tops and keeps the larger bottom",
      "The student adds the tops and picks the larger denominator as the answer’s denominator.",
      "Use fraction strips. Lay 1/2 and 1/3 against thirds and see that the half doesn’t fit a whole number of them.",
      F("n1 + n2, max(d1, d2)")),
    R("first-bottom", "Adds the tops and keeps the first bottom",
      "The student copies the first denominator and ignores the second.",
      "Swap the order: 1/2 + 1/3 and 1/3 + 1/2. This rule gives two different answers. Ask if that can be right.",
      F("n1 + n2, d1")),
    R("multiplies", "Multiplies instead of adding",
      "The student uses the method for multiplying fractions.",
      "Compare sizes: is the answer bigger than both fractions you started with? When adding, it should be.",
      F("n1 * n2, d1 * d2")),
    R("scales-first-only", "Scales only the first fraction",
      "The student finds a common denominator and rewrites the first top, but not the second.",
      "Have the student write both new fractions in full before adding: __/6 + __/6.",
      F("n1 * d2 + n2, d1 * d2")),
    R("scales-own-bottom", "Multiplies each top by its own bottom",
      "The student knows the tops must be scaled, but uses each fraction’s own denominator instead of the other one.",
      "Ask: “What did you multiply the bottom by?” The top must be multiplied by the same number.",
      F("n1 * d1 + n2 * d2, d1 * d2")),
    R("cross-then-add-bottoms", "Cross-multiplies, then adds the bottoms",
      "The tops are worked out correctly, but the denominators are added instead of multiplied.",
      "Estimate first. 1/2 + 1/3 is less than 1, but this rule gives 5/5. Then revisit what the bottom number means.",
      F("n1 * d2 + n2 * d1, d1 + d2")),
    R("scales-by-adding", "Scales by adding instead of multiplying",
      "To go from halves to sixths the student adds 4 to the bottom, so adds 4 to the top as well.",
      "Draw 1/2 and 5/6. Are they the same amount? Equal fractions come from multiplying, not adding.",
      F("n1 + m - d1 + n2 + m - d2, m", "m = lcm(d1, d2)")),
]