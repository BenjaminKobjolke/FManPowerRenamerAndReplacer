import os.path

from fman import DirectoryPaneCommand, show_alert, YES, NO, ABORT
from fman.fs import move, exists, query
from fman.url import basename

from .dialog import MODE_RENAME, MODE_REPLACE, show_rename_dialog
from .naming import (
	PlaceholderSample, apply_case, build_pattern_names, build_replace_names,
	different_extension, plan_moves, preview_rows,
)

try:
	from core.undo_history import RenameRecord, history
except ImportError:  # original fman has no undo history
	history = None


class PowerRename(DirectoryPaneCommand):
	def __call__(self):
		dir_url = self.pane.get_path()
		paths = self.pane.get_selected_files()

		if len(paths) < 1:
			choice = show_alert(
				'No files selected.\nDo you want to rename all files in this folder?',
				buttons=YES | ABORT,
				default_button=YES
			)
			if choice == ABORT:
				return

			self.pane.select_all()
			paths = self.pane.get_selected_files()

		names = [basename(path) for path in paths]
		modified = [_modified(path) for path in paths]
		folder = basename(dir_url)

		def new_names(inputs, change_extension=True):
			built = build_pattern_names(
				names, inputs['pattern'], inputs['start'], inputs['step'],
				modified, folder, change_extension)
			return [apply_case(name, inputs['name_case'], inputs['ext_case']) for name in built]

		# An empty folder leaves names empty, so the popup falls back to its own example file.
		sample = PlaceholderSample(names[0], modified[0], folder) if names else None
		inputs = show_rename_dialog(MODE_RENAME, _previewer(dir_url, names, new_names), sample=sample)
		if inputs is None:
			return

		change_extension = True
		extensions = different_extension(names, inputs['pattern'])
		if extensions is not None:
			choice = show_alert(
				'You are trying to change the extension from %s to %s.\nDo you want to proceed for all files?' % extensions,
				buttons=YES | NO,
				default_button=NO
			)
			change_extension = choice != NO

		_execute(dir_url, names, new_names(inputs, change_extension))
		self.pane.clear_selection()


class PowerReplace(DirectoryPaneCommand):
	def __call__(self):
		dir_url = self.pane.get_path()
		paths = self.pane.get_selected_files()

		if len(paths) < 1:
			show_alert("Please select at least 1 file.")
			return

		names = [basename(path) for path in paths]

		def new_names(inputs):
			built = build_replace_names(
				names, inputs['search'], inputs['replace'], inputs['regex'], inputs['ignore_case'])
			return [apply_case(name, inputs['name_case'], inputs['ext_case']) for name in built]

		first_stem = os.path.splitext(names[0])[0]
		inputs = show_rename_dialog(MODE_REPLACE, _previewer(dir_url, names, new_names), first_stem)
		if inputs is None:
			return

		_execute(dir_url, names, new_names(inputs))
		self.pane.clear_selection()


def _modified(url):
	try:
		return query(url, 'modified_datetime')
	except (OSError, NotImplementedError):
		return None


def _is_taken(dir_url):
	return lambda name: exists(dir_url + '/' + name)


def _previewer(dir_url, names, new_names):
	def compute(inputs):
		targets = new_names(inputs)
		_, skipped = plan_moves(names, targets, _is_taken(dir_url))
		return preview_rows(names, targets, skipped)
	return compute


def _execute(dir_url, old_names, new_names):
	moves, skipped = plan_moves(old_names, new_names, _is_taken(dir_url))
	temp_names = {dst for dst, _ in moves} & {src for src, _ in moves}
	executed = []
	error = None
	for src, dst in moves:
		try:
			move(dir_url + '/' + src, dir_url + '/' + dst)
		except OSError as e:
			error = e
			break
		executed.append((src, dst))

	if history is not None and executed:
		# Undo walks the pairs in order, so the reversed list restores the batch, temp hops included.
		history.record(RenameRecord(tuple(
			(dir_url + '/' + src, dir_url + '/' + dst) for src, dst in reversed(executed))))

	messages = []
	if error is not None:
		moved_on = {src for src, _ in executed}
		left = [dst for _, dst in executed if dst in temp_names and dst not in moved_on]
		messages.append('Renaming stopped: %s' % error)
		if left:
			messages.append('Left on a temporary name:\n' + '\n'.join(left))
	if skipped:
		messages.append('Skipped:\n' + '\n'.join(
			'%s > %s (%s)' % (old, new, reason) for old, new, reason in skipped))
	if messages:
		show_alert('\n\n'.join(messages))
