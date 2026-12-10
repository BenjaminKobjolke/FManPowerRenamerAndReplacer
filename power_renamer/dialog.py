"""One dialog for Power Rename and Power Replace: inputs on top, live old > new preview below."""
import re

from fman.impl.util.qt.thread import run_in_main_thread
from PyQt5.QtWidgets import (
	QCheckBox, QComboBox, QDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
	QListWidget, QPushButton, QSpinBox, QToolButton, QVBoxLayout,
)

from .naming import CASES, EXT_CASES
from .placeholder_dialog import ask_placeholder

MODE_RENAME = 'rename'
MODE_REPLACE = 'replace'
TITLES = {MODE_RENAME: 'Power Rename', MODE_REPLACE: 'Power Replace'}
PATTERN_HINT = 'e.g. {name}_## or photo_{date:%Y%m%d}_###.jpg'
WARNING_PREFIX = '⚠ '


class _RenameDialog(QDialog):
	def __init__(self, mode, compute, initial_search='', sample=None):
		super().__init__()
		self.setWindowTitle(TITLES[mode])
		self.setMinimumWidth(700)
		self._mode = mode
		self._sample = sample
		self._compute = compute
		self._build(initial_search)
		self._refresh()

	def _build(self, initial_search):
		form = QFormLayout()
		if self._mode == MODE_RENAME:
			self.pattern = QLineEdit()
			self.pattern.setPlaceholderText(PATTERN_HINT)
			self.start = QSpinBox()
			self.start.setRange(0, 999999999)
			self.start.setValue(1)
			self.step = QSpinBox()
			self.step.setRange(1, 999999999)
			self.step.setValue(1)
			insert_button = QToolButton()
			insert_button.setText('+')
			insert_button.setToolTip('Insert a placeholder')
			insert_button.clicked.connect(self._insert_placeholder)
			pattern_row = QHBoxLayout()
			pattern_row.addWidget(self.pattern)
			pattern_row.addWidget(insert_button)
			form.addRow('Pattern', pattern_row)
			form.addRow('Counter start', self.start)
			form.addRow('Counter step', self.step)
			self.pattern.textChanged.connect(self._refresh)
			self.start.valueChanged.connect(self._refresh)
			self.step.valueChanged.connect(self._refresh)
		else:
			self.search = QLineEdit(initial_search)
			self.replace = QLineEdit()
			self.regex = QCheckBox('Regular expression')
			self.ignore_case = QCheckBox('Ignore case')
			form.addRow('Search', self.search)
			form.addRow('Replace with', self.replace)
			form.addRow('', self.regex)
			form.addRow('', self.ignore_case)
			self.search.textChanged.connect(self._refresh)
			self.replace.textChanged.connect(self._refresh)
			self.regex.toggled.connect(self._refresh)
			self.ignore_case.toggled.connect(self._refresh)
		self.name_case = QComboBox()
		self.name_case.addItems(CASES)
		self.ext_case = QComboBox()
		self.ext_case.addItems(EXT_CASES)
		form.addRow('Name case', self.name_case)
		form.addRow('Extension case', self.ext_case)
		self.name_case.currentTextChanged.connect(self._refresh)
		self.ext_case.currentTextChanged.connect(self._refresh)

		self.preview = QListWidget()
		self.status = QLabel()
		self.rename_button = QPushButton('Rename')
		self.rename_button.setDefault(True)
		self.rename_button.clicked.connect(self.accept)
		cancel_button = QPushButton('Cancel')
		cancel_button.clicked.connect(self.reject)
		buttons = QHBoxLayout()
		buttons.addStretch()
		buttons.addWidget(self.rename_button)
		buttons.addWidget(cancel_button)

		layout = QVBoxLayout(self)
		layout.addLayout(form)
		layout.addWidget(self.preview)
		layout.addWidget(self.status)
		layout.addLayout(buttons)

	def _insert_placeholder(self):
		token = ask_placeholder(self, self._sample)
		if token:
			self.pattern.insert(token)
		self.pattern.setFocus()

	def inputs(self):
		values = {
			'name_case': self.name_case.currentText(),
			'ext_case': self.ext_case.currentText(),
		}
		if self._mode == MODE_RENAME:
			values.update(pattern=self.pattern.text(), start=self.start.value(), step=self.step.value())
		else:
			values.update(
				search=self.search.text(), replace=self.replace.text(),
				regex=self.regex.isChecked(), ignore_case=self.ignore_case.isChecked())
		return values

	def _refresh(self, *_):
		self.preview.clear()
		try:
			rows = self._compute(self.inputs())
		except re.error as error:
			self.status.setText('Invalid regular expression: %s' % error)
			self.rename_button.setEnabled(False)
			return
		for old, new, reason in rows:
			line = '%s > %s' % (old, new)
			self.preview.addItem(WARNING_PREFIX + line + '  (' + reason + ')' if reason else line)
		movable = sum(1 for _, _, reason in rows if not reason)
		skipped = len(rows) - movable
		self.status.setText(
			'%d to rename, %d skipped' % (movable, skipped) if rows else 'No name changes')
		self.rename_button.setEnabled(movable > 0)


@run_in_main_thread
def show_rename_dialog(mode, compute, initial_search='', sample=None):
	"""Show the dialog; return the chosen inputs, or None when cancelled.

	compute(inputs) returns preview rows (old, new, reason_or_None) and may raise re.error.
	sample (a PlaceholderSample) feeds the example in the placeholder popup.
	"""
	dialog = _RenameDialog(mode, compute, initial_search, sample)
	if dialog.exec_() != QDialog.Accepted:
		return None
	return dialog.inputs()
