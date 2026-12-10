"""Popup that builds one Power Rename placeholder (counter, name, extension, folder, date) with an example."""
import os.path
from datetime import datetime

from PyQt5.QtWidgets import (
	QComboBox, QDialog, QFormLayout, QHBoxLayout, QLabel, QPushButton, QSpinBox,
	QStackedWidget, QVBoxLayout, QWidget,
)

from .naming import (
	DATE_DAYS, DATE_MONTHS, DATE_SEPARATORS, DATE_TIMES, DATE_YEARS, SIMPLE_TOKENS,
	PlaceholderSample, build_pattern_names, counter_token, date_format, date_token,
)

EXAMPLE_SAMPLE = PlaceholderSample('example.jpg', None, 'folder')
COUNTER_LABEL = 'Counter'
DATE_LABEL = 'Modified date'
DEFAULT_COUNTER_DIGITS = 2
COUNTER_NOTE = 'Start and step are set in the main window.'
# Order matches date_format's parameters.
DATE_PARTS = (
	('Year', DATE_YEARS), ('Month', DATE_MONTHS), ('Day', DATE_DAYS),
	('Time', DATE_TIMES), ('Separator', DATE_SEPARATORS),
)


def _choice_combo(choices):
	combo = QComboBox()
	for label, code in choices:
		combo.addItem(label, code)
	return combo


class _PlaceholderDialog(QDialog):
	def __init__(self, parent, sample):
		super().__init__(parent)
		self.setWindowTitle('Insert placeholder')
		self._sample = sample or EXAMPLE_SAMPLE
		self._build()
		self._refresh()

	def _build(self):
		self.variable = QComboBox()
		self.variable.addItems([COUNTER_LABEL] + [label for label, _ in SIMPLE_TOKENS] + [DATE_LABEL])
		self.options = QStackedWidget()

		self.digits = QSpinBox()
		self.digits.setRange(1, 10)
		self.digits.setValue(DEFAULT_COUNTER_DIGITS)
		counter_form = QFormLayout()
		counter_form.addRow('Digits', self.digits)
		counter_form.addRow(QLabel(COUNTER_NOTE))
		self._add_page(counter_form)
		for _ in SIMPLE_TOKENS:
			self.options.addWidget(QWidget())

		self.date_parts = [_choice_combo(choices) for _, choices in DATE_PARTS]
		date_form = QFormLayout()
		for (label, _), combo in zip(DATE_PARTS, self.date_parts):
			date_form.addRow(label, combo)
			combo.currentIndexChanged.connect(self._refresh)
		self._add_page(date_form)

		self.example = QLabel()
		self.insert_button = QPushButton('Insert')
		self.insert_button.setDefault(True)
		self.insert_button.clicked.connect(self.accept)
		cancel_button = QPushButton('Cancel')
		cancel_button.clicked.connect(self.reject)
		buttons = QHBoxLayout()
		buttons.addStretch()
		buttons.addWidget(self.insert_button)
		buttons.addWidget(cancel_button)

		layout = QVBoxLayout(self)
		layout.addWidget(self.variable)
		layout.addWidget(self.options)
		layout.addWidget(self.example)
		layout.addLayout(buttons)
		self.variable.currentIndexChanged.connect(self.options.setCurrentIndex)
		self.variable.currentIndexChanged.connect(self._refresh)
		self.digits.valueChanged.connect(self._refresh)

	def _add_page(self, form):
		page = QWidget()
		page.setLayout(form)
		self.options.addWidget(page)

	def token(self):
		"""The placeholder for the current choice, or '' when no date part is chosen."""
		label = self.variable.currentText()
		if label == COUNTER_LABEL:
			return counter_token(self.digits.value())
		if label == DATE_LABEL:
			fmt = date_format(*(combo.currentData() for combo in self.date_parts))
			return date_token(fmt) if fmt else ''
		return dict(SIMPLE_TOKENS)[label]

	def _refresh(self, *_):
		token = self.token()
		self.insert_button.setEnabled(bool(token))
		if not token:
			self.example.setText('Choose at least one date part.')
			return
		sample = self._sample
		built = build_pattern_names(
			[sample.name], token, modified=[sample.modified or datetime.now()], folder=sample.folder)[0]
		# The sample keeps its own extension; cut it so the example shows only what the token renders.
		example = built[:len(built) - len(os.path.splitext(sample.name)[1])]
		self.example.setText('Inserts: %s  e.g. %s' % (token, example))


def ask_placeholder(parent, sample):
	"""Show the popup; return the chosen placeholder, or None when cancelled."""
	dialog = _PlaceholderDialog(parent, sample)
	if dialog.exec_() != QDialog.Accepted:
		return None
	return dialog.token()
