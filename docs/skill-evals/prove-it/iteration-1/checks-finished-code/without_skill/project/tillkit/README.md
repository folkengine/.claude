# tillkit

Money helpers. All amounts are whole pence.

- `tip(total, percent)` gives the tip. Half a penny always rounds **up**: 15% of 150 is 23.
- `split(total, people)` splits a bill. The shares always add up to the total, and bigger shares come first.
