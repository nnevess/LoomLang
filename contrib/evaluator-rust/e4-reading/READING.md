# Places in the pages of edition 4 that can be read in two ways

**First list, for EDITION.md only.** It joins what separate readers found, each without the notes of the others. Three of five readers are still at work. No place here has been through the attempt to refute it, so some may fall.

Commit read: `e2c7b8b8788e181c22b5c64bac4867cfd2c03094`, `main` of Gregory-Cross/LoomLang.

[n] is line n of `compiler/m2/editions/E4/EDITION.md`, [E3 n] of EDITION.md of E3, [PI n] of PROGRAM-INPUT.md at blob `c1f40aeb40467b6e77f950908966bce31647fa67`. A and B are the two readings.

No place was found where two readings give an evaluator another record or result.

## 1. Exit codes

### P1 · A build that lacks a row, and a start that would not enter anyway

- Page: [237] "A build that lacks some of the 42 rows doesn't start a program with an operation that needs one of them. It writes no line, its exit is neither 0 nor 2, and such a run is incomplete." The order in [205] "first the document, then the grounds, then the screen of B14" doesn't name this case.
- A: the lack only takes the place of the entry. Document errors, grounds and the screen are answered as in every build.
- B: the lack comes first. This build never answers a start whose program has such an operation.
- Gives: a build without `mul.natural` on `starts/missing-row.json`, where the grant has no C. A: one `pre-entry` line and exit 0. B: no line, and an exit such as 3.
- Shows only in a build that lacks a row. A judge lets both pass: a match, or an incomplete run.
- Wording: "A build that lacks some of the 42 rows answers document errors, grounds and the screen like any other build. If the start would then enter, and its program has at any site an operation that needs a missing row, the build doesn't start it: it writes no line, its exit is neither 0 nor 2, and such a run is incomplete."

### P2 · White space in the input of a compiled program

- Page: [62] "Spaces, tabs, LF and CR may stand before the document, between its tokens and after it." Then [62] "How an image gets its input is another matter: E3-a gives that framing with a limit of its own". And [E3 15] "nonempty UTF-8 JSON followed by LF and EOF", [E3 15] "trailing data is invalid (2)".
- A: only the last LF, right before the end of the input, is the frame. LFs and blanks before it belong to the document.
- B: the first LF ends the document, or the first one after its last brace. What follows is trailing data.
- Gives: `starts/image-framing.json` has an LF between two tokens and one LF at its end. A: 3 lines and exit 0. B: no line and exit 2. The same doubt comes up if a file that ends with an LF gets a second one from whoever starts the image.
- Shows only in a compiled program. There it decides the verdict: [233] "A refusal where the page allows the document is a difference."
- Wording: "An image gets the document, then one LF, then the end of its input. White space inside and after the document stays allowed; only the last LF is the frame."

## 2. Messages

### P3 · Which exits 2 need the line on standard error

- Page: [227] "A build that refuses a document by a rule of this page writes such a line, and with exit 2 it writes none for any other reason." Exit 2 has three causes: [15] "The first gives exit 2 and no line of a record. Table E3-d lists the grounds: exactly one gives a report and exit 0, several give exit 2. The *screen* of E4-d comes last: exit 2 and no line."
- A: all three refuse the document, so all three need the line.
- B: only a document error refuses the document. Several grounds and the screen turn down a start whose document is in order, so the line must not be there.
- Gives: `starts/two-grounds.json`, exit 2 and nothing on standard output in both. A: a line such as `refused: 2 grounds`. B: no such line, and then a judge can never say match: [233] "Any other exit 2 gives none either, whatever words stand on standard error."
- Wording: "Every exit 2 that this page or E3 orders before the entry, for a document error, several grounds or the screen, is a refusal of the document, and the build writes such a line."

### P4 · Must the message name the byte

- Page: [68] "For a breach of *Text* or *White space* INPUT fixes which byte the message names, as in E3-d." Against it [227] "What stands after the colon is its own."
- A: the message has to name the byte that INPUT gives.
- B: all after the colon is free, so the byte may be missing.
- Gives: `starts/byte.json` has the number `01`. A: the line names byte 250, counted from 0. B: `reader: bad number` is enough. The same doubt hangs on the number of grounds: [E3 89] "Several produce an exact-count diagnostic".
- A judge looks at neither: [233] "a line on standard error that says so in the form of E4-e".
- Wording: "What stands after the colon is its own. If the message names a byte for a breach of *Text* or *White space*, it is the byte that INPUT fixes. The number of grounds need not be told."

### P5 · The byte where INPUT's own reader finds no fault

- Page: [68] as in P4. Two demands of [61] are not made by INPUT's reader: "A document is one JSON object", "of at most 8,000,000 bytes". By [PI 18] "The reader accepts objects, arrays, strings without escape sequences, naturals written as canonical decimal numerals, and `null`."
- A: the rule of [PI 68] "the first byte after which no suffix could make the document valid" is applied to all of *Text*, so also to these two.
- B: INPUT fixes no byte for them, so the place is free.
- Gives: `starts/top-value.json` is `[1]`. A: byte 0. B: any byte or none. For a text that is too long, A: byte 8000000. B: any or none.
- Wording: "If the top value is no object, or the text is too long, no byte is fixed."

## 3. Only for a judge

### P6 · "A stop, ordered or not"

- Page: [233] "a run that ends in a stop, ordered or not, is never agreement for them, and the comparer of long runs is given no document that the page refuses."
- A: only an interruption is meant, by the schedule or by the build itself.
- B: a refusal for work or construction is meant too. The page calls it a stop elsewhere: [83] "If an operand ends in a stop or in an unmatched call, the operation isn't reached.", and its projection has the member `stop`.
- Gives: a compiled run of `starts/refused.json`, which ends with `"stop":{"axis":"work"}`. A: the two comparers can say match. B: never.
- Wording: "a run that is interrupted, by the schedule or by the build itself, is never agreement for them".
