# Catalog: Communication Patterns

Jacqui Read. O'Reilly, 2024. The book has no fixed page numbers in its
electronic form, so entries point at chapters.

This book is about getting an architecture across to people, so it supplements
the **map**, not the app: how the diagram is drawn, how the notation is
explained, how the prose is written, and how to sketch on a whiteboard. It
gives no names to put in a block.

Each row names a pattern or an antipattern from the book and says what
skeletor does about it. Most are done by `bones.py render`. The rows marked
**you** are done by whoever writes the map.

## The diagram (chapters 1 to 6)

| In the book | Ch. | Kind | What skeletor does about it |
|---|---|---|---|
| Know Your Audience | 1 | pattern | The map has two readers and serves each in its own place: the diagram and tables for a person meeting the app, the block for skeletor on another machine. **You:** no marks in the prose, no prose in the block |
| Mixing Levels of Abstraction | 1 | antipattern | The diagram shows one level: parts, or modules when there are more than twelve parts. Endpoints, types, and settings stay in the tables |
| Representational Consistency | 1 | pattern | A name is spelled the same in the diagram, the tables, the block, and the code. An endpoint keeps its `E-nn` in every table. When the diagram shows modules, the Parts table lists their insides under the same names |
| Color Overload | 2 | antipattern | No color in the diagram |
| Boxes in Boxes in Boxes | 2 | antipattern | No box is drawn round other boxes. Grouping is said by names (`catalog/web`) and by drawing the modules instead of their insides |
| Relationship Spiderweb | 2 | antipattern | One arrow for each pair of boxes. Past twelve parts the diagram draws modules. **You:** if it is still a web, say so in Shape. The tangle is a fact about the app, not a drawing problem |
| Balance Text | 2 | pattern | A label is a name and nothing more. What a part does is in the Parts table, and why a rule exists is in the Rules table |
| Relying on Color to Communicate | 3 | antipattern | Meaning is carried by shape and by line: rounded, box, slanted, cylinder; plain, dotted, thick, and a line with no head for two processes on one machine |
| Include a Legend | 3 | pattern | One line under the diagram names each shape and line that appears in it, and one line above the block names the marks. They sit with what they explain, so they can't be lost |
| Appropriate Labels | 3 | pattern | An entry point is labelled with its command, a part and a port with their names, an outside system with what it is. The thick arrow carries the words "breaks a rule" |
| The Big Picture Comes First | 4 | pattern | The map runs from the whole to the detail: one sentence, Shape, the diagram, the tables, and the block last |
| Match Diagram Flow to Expectations | 4 | pattern | Left to right: what starts the app, its parts, its ports, the outside |
| Clear Relationships | 4 | pattern | Every arrow points one way: from the caller to what it calls, or the way a message goes. A dotted arrow leaves the process. There are no two-headed arrows; two parts that call each other get two arrows |
| Using Icons to Convey Meaning | 5 | antipattern | No product icons. An outside system is named in words |
| Using UML for UML's Sake | 5 | antipattern | The diagram is a plain flowchart, and bones is kept small: a handful of record kinds and five rule forms. **You:** don't add a formal notation on top because the subject is architecture |
| Mixing Behavior and Structure | 5 | antipattern | The diagram is structure only. How one request travels is an endpoint's path line and the sentences in Shape. **You:** no numbered steps on the diagram |
| Going Against Expectations | 5 | antipattern | The caller points at what it calls. Callers are on the left and the outside is on the right, in every map |
| Illegible Diagrams | 6 | antipattern | The diagram is text that the reader's own viewer lays out and scales. Drawing modules past twelve parts keeps the count readable |
| Style Communicates | 6 | pattern | Every bone map looks the same, so someone who has read one can read the next. **You:** don't restyle one |
| Misleading Composition | 6 | antipattern | The diagram is drawn from the block, and the block is checked against the files. A call that breaks a rule is drawn thick, not left out or tidied away |
| Create a Visual Balance | 6 | pattern | Left to the layout engine. **You:** don't hand-place |

Chapter 3's sections on contrast and on tools for color vision deficiency ask
for nothing here, because nothing in the diagram is colored.

## The words (chapter 7)

These are for the sentence at the top, Shape, each `job`, `why`, `odd`, and
`left`, and the report at the end. All of them are **you**.

| In the book | Kind | What to do |
|---|---|---|
| Simple Language | pattern | Plain words. "Calls", not "invokes"; "holds the SQL", not "encapsulates persistence" |
| Acronym Hell | antipattern | Spell out anything the project didn't coin. A pattern name is written in full, never as initials |
| The Curse of Knowledge | antipattern | The reader hasn't seen the code. An `odd` line states the whole fact and where it is, so it can be read on its own |
| Structured Writing | pattern | The point first, then what supports it. The report opens with where the map is and whether it checks |
| Syntax of Technical Writing | pattern | Short sentences and strong verbs. One word for one thing throughout: part, port, endpoint, guard, rule. Never "component" in one line and "module" in the next for the same bone |

## Keeping it (chapters 10 to 12)

| In the book | Ch. | Kind | What skeletor does about it |
|---|---|---|---|
| Abstractions over Text | 10 | pattern | The map is a diagram, tables, and a block. Prose is capped at one sentence and five more |
| Perspective-Driven Documentation | 10 | pattern | One block, several ways to look at it: two spellings, three levels, and each table is one concern. See "What this asks of bones next" |
| Get Feedback Early and Often | 11 | pattern | Plain `/skeletor` is the cheap first look. **You:** for a big app, show the map before you exossate |
| Nonproprietary Formats | 11 | pattern | Markdown, a Mermaid diagram as text, and the block as plain text. Nothing needs a tool to open |
| ADRs | 12 | pattern | **You:** if the project keeps decision records, a rule's `why` cites the one that made the rule, and an `odd` line cites the one that allowed the break |
| All Documentation as Code | 12 | pattern | The map lives in the repository, is written from the block by a script, and is checked against the files by the same script |

## On a whiteboard

The same patterns, for a sketch drawn by hand.

1. **One level.** Draw parts. If the board fills up, draw modules.
2. **Top left to bottom right.** What starts the app goes top left, the
   outside goes at the right or the bottom.
3. **One kind of arrow, one direction.** An arrow means "calls", or for a
   queue, the way the message goes: into the flag from the sender, out of it
   to the receiver. Don't put two heads on it.
4. **Say the rule in its own mark.** An arrow with a stroke through it is "never
   calls". Write "only" beside an arrow that is the one way in. Write `layers`
   beside a column of boxes.
5. **A flag for the outside.** A port is a small flag on the edge of the box
   that touches it, named in words. No product logos.
6. **A legend in the corner,** four lines: box, arrow, crossed arrow, flag.
7. **No color that carries meaning.** Use a second marker for emphasis only.

What is on the board then types straight in as a sketch:
`part web > services`, `rule web /> repositories`, `part worker > !<Orders`.

## What the book covers that isn't used

Chapters 8 and 9 are about speaking and persuading, and chapters 13 to 15
about working remotely. They are about people in a room or on a call, and a
skill that writes a file has nothing to do about them.

## What this asks of bones next

**Perspectives.** The book's idea is a set of artifacts chosen for one
reader's concern. The block already holds enough to render such sets: the
endpoints beside their guards for a security review, the ports beside their
settings for whoever runs it, the rules and their breaks for an architect.
`render` writes every table every time. A way to ask for one perspective is
not built.
