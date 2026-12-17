# Serafin Studio: core rules (sample)

Three small, pure modules from Serafin Studio, the agent pipeline EZACT uses to turn a
product brief into an advertising film. The full studio is private.

- `serafin_core/timebase.py`: exact frame arithmetic. Rates are fractions, floats are
  refused, and frames are converted only on absolute boundaries so no error builds up.
  Used to retime a 24 fps edit to 25 fps without drift.
- `serafin_core/dims.py`: reads product sizes written by people
  ("1 m x 40 cm x 250 mm") and never guesses a missing unit.
- `serafin_core/economics.py`: cost per accepted deliverable from payment receipts.
  Estimates are not costs, duplicates count once, and an unknown charge makes the
  result unknown instead of a guess.

## Run the tests
Python 3.10 or newer, no dependencies:

    python -m unittest discover -s tests -t .

Case study: https://ezactstudio.com/agents/serafin-studio/
