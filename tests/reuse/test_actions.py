"""Checks the wiring of every reuse-enabled action.yml, parsed as text to avoid dependencies.

Run with: python3 -m unittest discover -s tests/reuse
"""

import re
import unittest

from fixtures import ACTIONS

# Action name and the default of its 'reuse-results' input.
DEFAULTS = {
  'check-go': 'true', 'check-python': 'true', 'check-dart': 'true', 'check-rust': 'true',
  'check-cpp': 'false', 'check-kotlin': 'false', 'check-swift': 'false',
}


def result_files(text, command):
  """Returns the RESULT_FILES lines of the step that runs 'reuse.py <command>'."""
  steps = [step for step in re.split(r'\n    - name: ', text) if f'reuse.py" {command}' in step]
  assert len(steps) == 1, f'expected one {command} step, found {len(steps)}'
  block = re.search(r'\n        RESULT_FILES: \|\n((?:          .*\n)+)', steps[0])
  return [line.strip() for line in block.group(1).splitlines()]


def default_of(text, name):
  """Returns the default of an input, or None when the input does not exist."""
  block = re.search(rf'\n  {name}:\n((?:    .*\n)+)', text)
  match = block and re.search(r"    default: '([^']*)'", block.group(1))
  return match.group(1) if match else None


class ActionsTest(unittest.TestCase):
  """Reads each action.yml."""

  def test_every_reuse_enabled_action_is_listed(self):
    enabled = {path.parent.name for path in ACTIONS.glob('*/action.yml') if 'shared/reuse.py' in path.read_text()}
    self.assertEqual(enabled, set(DEFAULTS))

  def test_lookup_and_pack_agree_on_the_result_files(self):
    for action in DEFAULTS:
      with self.subTest(action):
        text = (ACTIONS / action / 'action.yml').read_text()
        self.assertEqual(result_files(text, 'lookup'), result_files(text, 'pack'))

  def test_reuse_inputs_and_defaults(self):
    for action, expected in DEFAULTS.items():
      with self.subTest(action):
        text = (ACTIONS / action / 'action.yml').read_text()
        self.assertEqual(default_of(text, 'reuse-results'), expected)
        self.assertEqual(default_of(text, 'reuse-retention-days'), '14')


if __name__ == '__main__':
  unittest.main()
