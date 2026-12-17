import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PyQt6.QtCore import QTimer, Qt
from PyQt6.QtGui import QColor, QPalette
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QLabel, QMessageBox, QPushButton, QWidget, QVBoxLayout, QFormLayout

from src.ui.screens.config_screen import ConfigScreen


class ConfigScreenTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(['config-tests'])

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(dir='tmp')
        self.addCleanup(self.directory.cleanup)
        self.path_patch = patch('src.core.paths.get_base_dir', return_value=self.directory.name)
        self.path_patch.start()
        self.addCleanup(self.path_patch.stop)
        self.palette = self.app.palette()
        self.addCleanup(self.app.setPalette, self.palette)
        self.screen = ConfigScreen()
        self.addCleanup(self.screen.close)

    def test_warning_readable_with_dark_windows_palette(self):
        dark = QPalette()
        for role in (QPalette.ColorRole.WindowText, QPalette.ColorRole.Text, QPalette.ColorRole.ButtonText):
            dark.setColor(role, QColor('white'))
        for role in (QPalette.ColorRole.Window, QPalette.ColorRole.Base, QPalette.ColorRole.Button):
            dark.setColor(role, QColor('#202020'))
        self.app.setPalette(dark)
        colors = []

        def inspect_dialog():
            dialog = self.app.activeModalWidget()
            if isinstance(dialog, QMessageBox):
                label = next(label for label in dialog.findChildren(QLabel) if label.text())
                colors.append(label.palette().color(label.foregroundRole()).name())
                dialog.accept()

        QTimer.singleShot(20, inspect_dialog)
        self.screen.add_consultor()
        self.assertEqual(colors, ['#1e293b'])

    def test_store_and_consultant_persist_through_real_buttons(self):
        with patch('src.ui.screens.config_screen.QMessageBox.warning') as warning:
            self.screen.in_loja_nome.setText('Loja de teste')
            self.screen.in_loja_cnpj.setText('0012345')
            self.screen.in_loja_meta_tsi.setText('95')
            next(b for b in self.screen.findChildren(QPushButton) if 'Adicionar Loja' in b.text()).click()
            self.screen.in_cons_nome.setText('Consultor de teste')
            self.screen.in_cons_cpf.setText('001.234.567-89')
            next(b for b in self.screen.findChildren(QPushButton) if 'Adicionar Consultor' in b.text()).click()
            warning.assert_not_called()
        saved = json.loads(Path(self.screen.config_path).read_text(encoding='utf-8'))
        self.assertEqual(saved['lojas'][0]['cnpj'], '0012345')
        self.assertEqual(saved['consultores'][0]['cpf'], '00123456789')
        self.assertEqual(self.screen.lista_lojas.count(), 1)
        self.assertEqual(self.screen.lista_cons.count(), 1)
        reloaded = ConfigScreen()
        self.addCleanup(reloaded.close)
        self.assertEqual(reloaded.config_data, saved)

    def test_missing_fields_name_the_required_field(self):
        cases = (
            (self.screen.in_cons_nome, self.screen.in_cons_cpf, self.screen.add_consultor, 'Informe o nome do consultor.'),
            (self.screen.in_cons_cpf, self.screen.in_cons_nome, self.screen.add_consultor, 'Informe o CPF do consultor.'),
            (self.screen.in_loja_nome, self.screen.in_loja_cnpj, self.screen.add_loja, 'Informe o nome da loja.'),
            (self.screen.in_loja_cnpj, self.screen.in_loja_nome, self.screen.add_loja, 'Informe o código da concessionária no myHonda.'),
        )
        for empty, filled, action, expected in cases:
            with self.subTest(expected=expected), patch('src.ui.screens.config_screen.QMessageBox.warning') as warning:
                empty.setText('   ')
                filled.setText('123')
                action()
                self.assertEqual(warning.call_args.args[2], expected)
        self.assertEqual(self.screen.config_data, {'lojas': [], 'consultores': []})

    def test_dark_theme_fields_labels_lists_and_editing_with_main_window_background(self):
        dark = QPalette()
        for role in (QPalette.ColorRole.WindowText, QPalette.ColorRole.Text, QPalette.ColorRole.ButtonText):
            dark.setColor(role, QColor('white'))
        for role in (QPalette.ColorRole.Window, QPalette.ColorRole.Base, QPalette.ColorRole.Button):
            dark.setColor(role, QColor('#202020'))
        self.app.setPalette(dark)
        parent = QWidget()
        self.parent = parent
        self.addCleanup(parent.close)
        parent.setStyleSheet('background-color: #F8FAFC;')
        layout = QVBoxLayout(parent)
        layout.addWidget(self.screen)
        parent.resize(1300, 800)
        parent.show()
        self.app.processEvents()

        fields = (
            (self.screen.in_loja_nome, 'Loja de teste'),
            (self.screen.in_loja_cnpj, '0012345'),
            (self.screen.in_loja_meta_tsi, '95'),
            (self.screen.in_cons_nome, 'Consultor de teste'),
            (self.screen.in_cons_cpf, '00123456789'),
        )
        for field, value in fields:
            QTest.mouseClick(field, Qt.MouseButton.LeftButton)
            QTest.keyClicks(field, value)
            self.assertEqual(field.text(), value)
            self.assertEqual(field.palette().color(QPalette.ColorRole.Text).name(), '#0f172a')

        for form in self.screen.findChildren(QFormLayout):
            for row in range(form.rowCount()):
                label = form.itemAt(row, QFormLayout.ItemRole.LabelRole).widget()
                self.assertTrue(label.text())
                self.assertEqual(label.palette().color(label.foregroundRole()).name(), '#1e293b')

        with patch('src.ui.screens.config_screen.QMessageBox.warning') as warning:
            for text in ('Adicionar Loja', 'Adicionar Consultor'):
                button = next(b for b in self.screen.findChildren(QPushButton) if text in b.text())
                QTest.mouseClick(button, Qt.MouseButton.LeftButton)
            warning.assert_not_called()

        for listing, field, expected in (
            (self.screen.lista_lojas, self.screen.in_loja_nome, 'Loja de teste'),
            (self.screen.lista_cons, self.screen.in_cons_nome, 'Consultor de teste'),
        ):
            self.assertEqual(listing.count(), 1)
            self.assertIn(expected, listing.item(0).text())
            self.assertEqual(listing.palette().color(QPalette.ColorRole.Text).name(), '#0f172a')
            self.assertEqual(listing.palette().color(QPalette.ColorRole.HighlightedText).name(), '#ffffff')
            QTest.mouseClick(listing.viewport(), Qt.MouseButton.LeftButton, pos=listing.visualItemRect(listing.item(0)).center())
            self.assertEqual(field.text(), expected)

        self.screen.in_loja_nome.setText('Loja editada')
        self.screen.in_cons_nome.setText('Consultor editado')
        with patch('src.ui.screens.config_screen.QMessageBox.information'):
            self.screen.edit_loja()
            self.screen.lista_cons.setCurrentRow(0)
            self.screen.edit_consultor()
        reloaded = ConfigScreen()
        self.addCleanup(reloaded.close)
        self.assertEqual(reloaded.config_data['lojas'][0]['nome'], 'Loja editada')
        self.assertEqual(reloaded.config_data['consultores'][0]['nome'], 'Consultor editado')
