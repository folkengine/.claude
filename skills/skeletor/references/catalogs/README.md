# Catalogs: supplements from books

Each file here takes one book's patterns and says how they show up in bones.
Read a catalog only when the app in hand looks like it uses it. The short list
in [../pattern-names.md](../pattern-names.md) covers most apps.

| Catalog | Book | What it adds |
|---|---|---|
| [poeaa.md](poeaa.md) | *Patterns of Enterprise Application Architecture*, Martin Fowler | 51 pattern names for parts, ports, and types, and the rules behind the ones that have a shape |
| [eip.md](eip.md) | *Enterprise Integration Patterns*, Gregor Hohpe and Bobby Woolf | 65 pattern names for apps joined by messages, and the rules behind eleven of them |
| [distributed-systems.md](distributed-systems.md) | *Designing Distributed Systems*, Brendan Burns | 21 pattern names for how programs are deployed and share work, and the rules behind seven of them |
| [communication-patterns.md](communication-patterns.md) | *Communication Patterns*, Jacqui Read | How a bone map, its diagram, and a whiteboard sketch should read |

A catalog is a pointer into the book, not a copy of it. Each entry gives the
pattern's name as the book spells it, where to find it, and one line written
for skeletor: how to recognize it in code, or what skeletor does about it.
For what the pattern is, when to use it, and the examples, open the book.

## Two kinds

**A pattern catalog** names things an app is built from. Its names can be
written after a part, port, or type (`part mappers:DataMapper`), and
`bones.py check` accepts a name only if some catalog lists it.

**A communication catalog** is about the map, not the app. It changes how
skeletor draws and writes, and gives nothing to put in a block.

## To add a book

1. **Read it, then sort its patterns** by what they are in bones:

   | The pattern is about | It becomes |
   |---|---|
   | What one part, port, or type is | A name, in a table |
   | Who may call whom | A name, and `rule` lines in a sketch |
   | A whole app's shape | A recipe in `../patterns/`, with its rules |
   | Something inside one part | A name that can go in a `left` line, and nothing else |
   | How to draw, write, or explain | A row in a communication catalog |
   | None of these | Left out. Say which chapters, so nobody looks for them |

2. **Write the tables.** In a pattern catalog the heading row starts with
   `Pattern`, and the first cell of each row is the name and nothing else:
   the script reads names from there. Then the page or chapter, what it shows
   up as, and the test in one line.
3. **Write the test yourself.** One line, from the code's side: what you would
   see in the files. Don't quote the book and don't retell it. If the line
   could stand in for reading the pattern, it is too long.
4. **Write the rules as sketches,** with plain part names, and run
   `bones.py check --sketch` on each. Then break each rule once on purpose.
   A rule that can't fail, or can't be written with the five forms, doesn't
   go in. Note what the notation couldn't say under "What bones can't say yet".
5. **Add the row** to the table above.
