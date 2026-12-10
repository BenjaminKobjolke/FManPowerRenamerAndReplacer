"""Focused tests for the pure name-building logic of Power Rename / Replace.

Run: tools\run_tests.bat (or python test_naming.py -v)
"""
import faulthandler
import os
import re
import sys
import unittest
from datetime import datetime

# Import naming directly so the fman-dependent package __init__ is not loaded.
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'power_renamer'))
import naming  # noqa: E402


# Shorter than the watcher's 540 s command limit, so a hung test fails fast with a traceback.
TEST_TIMEOUT_SECONDS = 30


class TimedTestCase(unittest.TestCase):
	def setUp(self):
		faulthandler.dump_traceback_later(TEST_TIMEOUT_SECONDS, exit=True)
		self.addCleanup(faulthandler.cancel_dump_traceback_later)


def never_taken(name):
	return False


class PatternTest(TimedTestCase):
	def test_counter_anywhere_keeps_rest(self):
		self.assertEqual(
			naming.build_pattern_names(['x.jpg', 'y.jpg'], 'a_##_b'),
			['a_01_b.jpg', 'a_02_b.jpg'])

	def test_dot_in_pattern_is_not_an_extension(self):
		self.assertEqual(
			naming.build_pattern_names(['x.jpg'], 'v1.2_##'), ['v1.2_01.jpg'])
		self.assertEqual(naming.split_pattern_extension('v1.2'), ('v1.2', None))

	def test_real_extension_in_pattern(self):
		self.assertEqual(naming.split_pattern_extension('x_##.PNG'), ('x_##', '.PNG'))
		self.assertEqual(naming.split_pattern_extension('x.7z'), ('x', '.7z'))
		self.assertEqual(naming.split_pattern_extension('{name}.{ext}'), ('{name}', '.{ext}'))
		self.assertEqual(
			naming.build_pattern_names(['a.png', 'b.png'], 'x_##.PNG'),
			['x_01.PNG', 'x_02.PNG'])

	def test_different_extension_detection_and_keep(self):
		self.assertEqual(
			naming.different_extension(['a.png', 'b.jpg'], 'x_#.png'), ('.jpg', '.png'))
		self.assertIsNone(naming.different_extension(['a.PNG'], 'x_#.png'))
		self.assertIsNone(naming.different_extension(['a.PNG'], 'v1.2_#'))
		# NO on the confirmation: differing extensions stay, matching ones take the pattern case
		self.assertEqual(
			naming.build_pattern_names(['a.PNG', 'b.jpg'], 'x_#.png', change_extension=False),
			['x_1.png', 'x_2.jpg'])

	def test_start_and_step(self):
		self.assertEqual(
			naming.build_pattern_names(['a.txt', 'b.txt', 'c.txt'], '#', start=10, step=10),
			['10.txt', '20.txt', '30.txt'])

	def test_number_wider_than_run_is_not_cut(self):
		self.assertEqual(naming.build_pattern_names(['a'], 'n#', start=123), ['n123'])

	def test_placeholders(self):
		modified = [datetime(2026, 12, 10, 8, 30)]
		self.assertEqual(
			naming.build_pattern_names(
				['photo.jpg'], '{folder}_{name}_{ext}_{date}_{date:%Y%m%d}_{foo}',
				modified=modified, folder='trip'),
			['trip_photo_jpg_2026-12-10_20261210_{foo}.jpg'])

	def test_date_missing_is_empty(self):
		self.assertEqual(naming.build_pattern_names(['a.txt'], 'x{date}'), ['x.txt'])

	def test_hash_inside_original_name_is_not_a_counter(self):
		self.assertEqual(naming.build_pattern_names(['a#b.txt'], '{name}_#'), ['a#b_1.txt'])

	def test_ext_placeholder_extension_without_original_extension(self):
		self.assertEqual(naming.build_pattern_names(['README'], '{name}_#.{ext}'), ['README_1'])

	def test_empty_pattern_keeps_names(self):
		self.assertEqual(naming.build_pattern_names(['a.txt'], ''), ['a.txt'])
		self.assertEqual(naming.build_pattern_names(['a.txt'], '$'), ['a.txt'])

	def test_preview_prefix(self):
		self.assertEqual(naming.strip_preview_prefix(''), '')
		self.assertEqual(naming.strip_preview_prefix('$a_##'), 'a_##')
		self.assertEqual(naming.build_pattern_names(['a.txt'], '$x_#'), ['x_1.txt'])


class ReplaceTest(TimedTestCase):
	def test_plain_with_regex_metacharacters(self):
		self.assertEqual(
			naming.build_replace_names(['a.(1)+.txt'], '.(1)+', '\\1'), ['a\\1.txt'])

	def test_regex_groups(self):
		self.assertEqual(
			naming.build_replace_names(['12-abc.txt'], r'(\d+)-(\w+)', r'\2-\1', use_regex=True),
			['abc-12.txt'])

	def test_ignore_case(self):
		self.assertEqual(
			naming.build_replace_names(['IMG_1.jpg'], 'img', 'pic', ignore_case=True), ['pic_1.jpg'])
		self.assertEqual(naming.build_replace_names(['IMG_1.jpg'], 'img', 'pic'), ['IMG_1.jpg'])

	def test_empty_search_keeps_names(self):
		self.assertEqual(naming.build_replace_names(['a.txt'], '', 'x'), ['a.txt'])

	def test_bad_regex_raises(self):
		with self.assertRaises(re.error):
			naming.build_replace_names(['a'], '(', 'x', use_regex=True)

	def test_plain_strips_preview_prefix(self):
		self.assertEqual(naming.build_replace_names(['ab.txt'], '$a', 'x'), ['xb.txt'])


class CaseTest(TimedTestCase):
	def test_name_and_extension_case(self):
		self.assertEqual(naming.apply_case('My File.JPG', 'lower', 'keep'), 'my file.JPG')
		self.assertEqual(naming.apply_case('my file.jpg', 'upper', 'upper'), 'MY FILE.JPG')
		self.assertEqual(naming.apply_case('my file.JPG', 'title', 'lower'), 'My File.jpg')
		self.assertEqual(naming.apply_case('a.b', 'keep', 'keep'), 'a.b')

	def test_empty_search_plus_upper(self):
		names = naming.build_replace_names(['a.txt'], '', '')
		self.assertEqual([naming.apply_case(n, 'upper') for n in names], ['A.txt'])


def replay(start_names, moves):
	"""Apply moves to a case-insensitive fake folder; fail on a missing source or taken target."""
	folder = {n.casefold(): n for n in start_names}
	for src, dst in moves:
		assert src.casefold() in folder, 'missing source %r' % src
		assert dst.casefold() not in folder, 'target taken %r' % dst
		del folder[src.casefold()]
		folder[dst.casefold()] = dst
	return sorted(folder.values())


class PlanMovesTest(TimedTestCase):
	def check_roundtrip(self, old, new, others=()):
		taken = {n.casefold() for n in list(old) + list(others)}
		moves, skipped = naming.plan_moves(old, new, lambda n: n.casefold() in taken)
		after = replay(list(old) + list(others), moves)
		self.assertEqual(replay(after, [(d, s) for s, d in reversed(moves)]), sorted(list(old) + list(others)))
		return moves, skipped, after

	def test_shift(self):
		old = ['1.txt', '2.txt', '3.txt']
		new = ['2.txt', '3.txt', '4.txt']
		moves, skipped, after = self.check_roundtrip(old, new)
		self.assertEqual(skipped, [])
		self.assertEqual(after, ['2.txt', '3.txt', '4.txt'])

	def test_swap(self):
		moves, skipped, after = self.check_roundtrip(['a', 'b'], ['b', 'a'])
		self.assertEqual(skipped, [])
		self.assertEqual(after, ['a', 'b'])
		self.assertEqual(len(moves), 4)

	def test_unselected_existing_target_is_skipped(self):
		moves, skipped, after = self.check_roundtrip(['1.txt', '2.txt'], ['5.txt', '6.txt'], others=['5.txt'])
		self.assertEqual(skipped, [('1.txt', '5.txt', naming.REASON_EXISTS)])
		self.assertEqual(after, ['1.txt', '5.txt', '6.txt'])

	def test_duplicate_target_second_skipped(self):
		moves, skipped, after = self.check_roundtrip(['a', 'b'], ['x', 'X'])
		self.assertEqual(skipped, [('b', 'X', naming.REASON_DUPLICATE)])
		self.assertEqual(after, ['b', 'x'])

	def test_case_only_rename(self):
		moves, skipped, after = self.check_roundtrip(['foo.txt'], ['Foo.txt'])
		self.assertEqual(after, ['Foo.txt'])
		self.assertEqual(len(moves), 2)

	def test_unchanged_produces_nothing(self):
		self.assertEqual(naming.plan_moves(['a'], ['a'], never_taken), ([], []))

	def test_target_kept_by_unmoved_selected_file(self):
		moves, skipped, after = self.check_roundtrip(['a', 'b'], ['b', 'b'])
		self.assertEqual(skipped, [('a', 'b', naming.REASON_KEPT)])
		self.assertEqual(moves, [])

	def test_invalid_names_skipped(self):
		moves, skipped = naming.plan_moves(['a', 'b', 'c'], ['', 'x/y', '..'], never_taken)
		self.assertEqual(moves, [])
		self.assertEqual([s[2] for s in skipped], [naming.REASON_INVALID] * 3)

	def test_preview_rows(self):
		old = ['a', 'b', 'c']
		new = ['x', 'b', 'x']
		moves, skipped = naming.plan_moves(old, new, never_taken)
		self.assertEqual(
			naming.preview_rows(old, new, skipped),
			[('a', 'x', None), ('c', 'x', naming.REASON_DUPLICATE)])


class PlaceholderTest(TimedTestCase):
	def test_date_format_joins_parts(self):
		self.assertEqual(naming.date_format('%Y', '%m', '%d', '', '-'), '%Y-%m-%d')
		self.assertEqual(naming.date_format('%y', '%m', '%d', '', ''), '%y%m%d')
		self.assertEqual(naming.date_format('%Y', '%B', '', '', '_'), '%Y_%B')
		self.assertEqual(naming.date_format('%Y', '%m', '%d', '%H%M', '-'), '%Y-%m-%d-%H%M')

	def test_date_format_without_parts_is_empty(self):
		self.assertEqual(naming.date_format('', '', '', '', '-'), '')

	def test_date_token(self):
		self.assertEqual(naming.date_token(naming.DEFAULT_DATE_FORMAT), '{date}')
		self.assertEqual(naming.date_token('%y'), '{date:%y}')

	def test_counter_token(self):
		self.assertEqual(naming.counter_token(3), '###')

	def test_built_tokens_round_trip(self):
		pattern = naming.date_token(naming.date_format('%y', '%m', '', '', '_')) + '_' + naming.counter_token(2)
		self.assertEqual(
			naming.build_pattern_names(['a.jpg'], pattern, modified=[datetime(2026, 12, 10)]),
			['26_12_01.jpg'])


if __name__ == '__main__':
	unittest.main()
