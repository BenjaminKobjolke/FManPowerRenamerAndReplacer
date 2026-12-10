"""Pure name-building logic for Power Rename and Power Replace (no fman or Qt imports)."""
import collections
import os.path
import re

DEFAULT_DATE_FORMAT = '%Y-%m-%d'
EXT_PLACEHOLDER = '.{ext}'
TEMP_SUFFIX = '.powerrename-tmp'

REASON_EXISTS = 'a file with this name exists and is not selected'
REASON_DUPLICATE = 'another selected file gets the same name'
REASON_KEPT = 'a selected file that is not renamed keeps this name'
REASON_INVALID = 'not a valid file name'

# A real extension: a dot plus 1-10 letters/digits with at least one letter (.png, .mp3, .7z).
_EXT_RE = re.compile(r'\.(?=[A-Za-z0-9]*[A-Za-z])[A-Za-z0-9]{1,10}$')
# One pass over the pattern, so text from {name} is never read as a counter.
_TOKEN_RE = re.compile(r'\{(name|ext|folder)\}|\{date(?::([^}]*))?\}|(#+)')

CASES = ('keep', 'lower', 'upper', 'title')
EXT_CASES = ('keep', 'lower', 'upper')

# Placeholder helper choices as (label, code); the first entry of each is the default.
SIMPLE_TOKENS = (('Original name', '{name}'), ('Extension', '{ext}'), ('Folder name', '{folder}'))
DATE_YEARS = (('4 digits', '%Y'), ('2 digits', '%y'), ('none', ''))
DATE_MONTHS = (('number', '%m'), ('name', '%B'), ('short name', '%b'), ('none', ''))
DATE_DAYS = (('number', '%d'), ('none', ''))
DATE_TIMES = (('none', ''), ('hours+minutes', '%H%M'), ('hours+minutes+seconds', '%H%M%S'))
DATE_SEPARATORS = (('-', '-'), ('_', '_'), ('.', '.'), ('none', ''))

PlaceholderSample = collections.namedtuple('PlaceholderSample', 'name modified folder')


def date_format(year, month, day, time, separator):
	return separator.join(code for code in (year, month, day, time) if code)


def date_token(fmt):
	return '{date}' if fmt == DEFAULT_DATE_FORMAT else '{date:' + fmt + '}'


def counter_token(digits):
	return '#' * digits


def strip_preview_prefix(text):
	return text[1:] if text.startswith('$') else text


def split_pattern_extension(pattern):
	if pattern.endswith(EXT_PLACEHOLDER):
		return pattern[:-len(EXT_PLACEHOLDER)], EXT_PLACEHOLDER
	match = _EXT_RE.search(pattern)
	if match:
		return pattern[:match.start()], match.group()
	return pattern, None


def different_extension(names, pattern):
	"""Return (old_ext, new_ext) for the first name whose extension the pattern changes, else None."""
	_, pattern_ext = split_pattern_extension(strip_preview_prefix(pattern))
	if pattern_ext is None or pattern_ext == EXT_PLACEHOLDER:
		return None
	for name in names:
		ext = os.path.splitext(name)[1]
		if ext.lower() != pattern_ext.lower():
			return ext, pattern_ext
	return None


def _format_date(value, fmt):
	if value is None:
		return ''
	try:
		return value.strftime(fmt or DEFAULT_DATE_FORMAT)
	except ValueError:
		return ''


def build_pattern_names(names, pattern, start=1, step=1, modified=None, folder='', change_extension=True):
	pattern = strip_preview_prefix(pattern)
	if not pattern:
		return list(names)
	stem_pattern, pattern_ext = split_pattern_extension(pattern)
	result = []
	for index, old in enumerate(names):
		stem, ext = os.path.splitext(old)
		number = start + index * step
		date = modified[index] if modified else None
		values = {'name': stem, 'ext': ext[1:], 'folder': folder}

		def substitute(match):
			if match.group(1):
				return values[match.group(1)]
			if match.group(3):
				return str(number).zfill(len(match.group(3)))
			return _format_date(date, match.group(2))

		new_ext = ext
		if pattern_ext is not None and pattern_ext != EXT_PLACEHOLDER:
			if change_extension or pattern_ext.lower() == ext.lower():
				new_ext = pattern_ext
		result.append(_TOKEN_RE.sub(substitute, stem_pattern) + new_ext)
	return result


def build_replace_names(names, search, replacement, use_regex=False, ignore_case=False):
	"""Replace in the full name. Raises re.error for a bad regular expression."""
	flags = re.IGNORECASE if ignore_case else 0
	if use_regex:
		if not search:
			return list(names)
		regex = re.compile(search, flags)
		return [regex.sub(replacement, name) for name in names]
	search = strip_preview_prefix(search)
	if not search:
		return list(names)
	regex = re.compile(re.escape(search), flags)
	return [regex.sub(lambda match: replacement, name) for name in names]


def _change_case(text, case):
	if case in ('lower', 'upper', 'title'):
		return getattr(text, case)()
	return text


def apply_case(name, name_case='keep', ext_case='keep'):
	stem, ext = os.path.splitext(name)
	return _change_case(stem, name_case) + _change_case(ext, ext_case)


def _is_valid_name(name):
	return name not in ('', '.', '..') and '/' not in name and '\\' not in name


def plan_moves(old_names, new_names, is_taken):
	"""Turn old->new names into an ordered move list (with temp hops) and the skipped renames.

	moves: [(from_name, to_name)]; skipped: [(old, new, reason)].
	"""
	selected = {name.casefold() for name in old_names}
	skipped = []
	pending = []
	claimed = set()
	for old, new in zip(old_names, new_names):
		if new == old:
			continue
		key = new.casefold()
		if not _is_valid_name(new):
			skipped.append((old, new, REASON_INVALID))
		elif key in claimed:
			skipped.append((old, new, REASON_DUPLICATE))
		elif key not in selected and is_taken(new):
			skipped.append((old, new, REASON_EXISTS))
		else:
			claimed.add(key)
			pending.append((old, new))

	# A selected file that does not move keeps its name; skipping a rename can block another one.
	staying = selected - {old.casefold() for old, _ in pending}
	changed = True
	while changed:
		changed = False
		for old, new in list(pending):
			if new.casefold() in staying and new.casefold() != old.casefold():
				pending.remove((old, new))
				skipped.append((old, new, REASON_KEPT))
				staying.add(old.casefold())
				changed = True

	# Pass 1 frees every name another selected file wants (case-only renames included).
	targets = {new.casefold() for _, new in pending}
	used = selected | targets
	hops = []
	sources = []
	for old, new in pending:
		source = old
		if old.casefold() in targets:
			source = _temp_name(old, used, is_taken)
			used.add(source.casefold())
			hops.append((old, source))
		sources.append((source, new))
	return hops + sources, skipped


def _temp_name(old, used, is_taken):
	index = 0
	while True:
		candidate = old + TEMP_SUFFIX + (str(index) if index else '')
		if candidate.casefold() not in used and not is_taken(candidate):
			return candidate
		index += 1


def preview_rows(old_names, new_names, skipped):
	"""Rows (old, new, reason_or_None) for every name that changes."""
	reasons = {old: reason for old, _, reason in skipped}
	return [
		(old, new, reasons.get(old))
		for old, new in zip(old_names, new_names) if new != old
	]
