from PySide6.QtCore import QDir, QEvent, QProcess, Qt
from PySide6.QtGui import QKeyEvent, QTextCursor
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QVBoxLayout,
    QWidget,
)


# Runs a simple PowerShell shell and shows its text output.
class TerminalWidget(QWidget):
    _MAX_LINES = 2000
    _INPUT_PLACEHOLDER = "Type a command and press Enter"
    _STOPPED_PLACEHOLDER = "Shell stopped. Press Enter to start a new shell"
    _ENCODING_COMMAND = (
        "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; "
        "$OutputEncoding = [System.Text.Encoding]::UTF8"
    )

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("terminalWidget")
        self._pending_output = ""
        self._history: list[str] = []
        self._history_index = 0
        self._queued_commands: list[str] = []
        self._closing = False

        self._process = QProcess(self)
        self._process.setProgram("powershell.exe")
        self._process.setArguments(
            [
                "-NoLogo",
                "-NoProfile",
                "-WindowStyle",
                "Hidden",
                "-Command",
                "-",
            ]
        )
        self._process.setProcessChannelMode(
            QProcess.ProcessChannelMode.MergedChannels
        )
        self._process.setWorkingDirectory(QDir.homePath())
        self._process.started.connect(self._on_started)
        self._process.finished.connect(self._on_finished)
        self._process.errorOccurred.connect(self._on_error)
        self._process.readyReadStandardOutput.connect(self._read_output)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        self._output = QPlainTextEdit(self)
        self._output.setObjectName("terminalOutput")
        self._output.setReadOnly(True)
        self._output.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self._output.setMaximumBlockCount(self._MAX_LINES)
        self._output.setAccessibleName("Terminal output")
        self._output.setMinimumHeight(120)
        layout.addWidget(self._output, 1)

        input_row = QHBoxLayout()
        input_row.setContentsMargins(0, 0, 0, 0)
        input_row.setSpacing(8)

        prompt = QLabel("PS>", self)
        prompt.setObjectName("terminalPrompt")
        input_row.addWidget(prompt)

        self._input = QLineEdit(self)
        self._input.setObjectName("terminalInput")
        self._input.setPlaceholderText(self._INPUT_PLACEHOLDER)
        self._input.setAccessibleName("PowerShell command")
        self._input.setToolTip(
            "Type a command and press Enter. Use Up and Down for history."
        )
        self._input.setEnabled(False)
        self._input.returnPressed.connect(self._submit)
        self._input.installEventFilter(self)
        input_row.addWidget(self._input, 1)
        layout.addLayout(input_row)

        application = QApplication.instance()
        if application is not None:
            application.aboutToQuit.connect(self.stop)

    def start(self) -> None:
        if self._process.state() != QProcess.ProcessState.NotRunning:
            return
        self._closing = False
        self._process.start()

    def focus_input(self) -> None:
        self._input.setFocus(Qt.FocusReason.OtherFocusReason)

    def stop(self) -> None:
        self._closing = True
        if self._process.state() == QProcess.ProcessState.NotRunning:
            return
        self._process.kill()
        self._process.waitForFinished(500)

    def eventFilter(self, watched: object, event: QEvent) -> bool:
        if (
            watched is self._input
            and isinstance(event, QKeyEvent)
            and event.type() == QEvent.Type.KeyPress
        ):
            if event.key() == Qt.Key.Key_Up:
                self._recall_history(-1)
                return True
            if event.key() == Qt.Key.Key_Down:
                self._recall_history(1)
                return True
        return super().eventFilter(watched, event)

    def _submit(self) -> None:
        text = self._input.text().strip()
        self._input.clear()
        if not text:
            if self._process.state() == QProcess.ProcessState.NotRunning:
                self.start()
            return

        self._history.append(text)
        self._history_index = len(self._history)
        self._append_line(f"PS> {text}")
        if self._process.state() == QProcess.ProcessState.NotRunning:
            self._queued_commands.append(text)
            self.start()
        else:
            self._write_command(text)

    def _write_command(self, command: str) -> None:
        self._process.write((command + "\n").encode("utf-8"))

    def _on_started(self) -> None:
        self._input.setEnabled(True)
        self._input.setPlaceholderText(self._INPUT_PLACEHOLDER)
        self._write_command(self._ENCODING_COMMAND)
        self._append_line("PowerShell ready.")
        while self._queued_commands:
            self._write_command(self._queued_commands.pop(0))
        self.focus_input()

    def _on_finished(self, _exit_code: int, _exit_status: object) -> None:
        self._flush_pending_output()
        if self._closing:
            return
        self._input.setPlaceholderText(self._STOPPED_PLACEHOLDER)
        self._append_line("[PowerShell stopped]")

    def _on_error(self, _error: object) -> None:
        if self._closing:
            return
        self._append_line(
            f"[PowerShell error: {self._process.errorString()}]"
        )
        if self._process.state() == QProcess.ProcessState.NotRunning:
            self._input.setEnabled(True)
            self._input.setPlaceholderText(self._STOPPED_PLACEHOLDER)

    def _read_output(self) -> None:
        data = bytes(self._process.readAllStandardOutput())
        text = data.decode("utf-8", errors="replace")
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        self._pending_output += text
        lines = self._pending_output.split("\n")
        self._pending_output = lines.pop()
        for line in lines:
            self._append_line(line)

    def _flush_pending_output(self) -> None:
        if self._pending_output:
            self._append_line(self._pending_output)
            self._pending_output = ""

    def _append_line(self, line: str) -> None:
        self._output.appendPlainText(line)
        self._output.moveCursor(QTextCursor.MoveOperation.End)
        self._output.ensureCursorVisible()

    def _recall_history(self, step: int) -> None:
        if not self._history:
            return
        index = max(
            0,
            min(len(self._history), self._history_index + step),
        )
        self._history_index = index
        if index == len(self._history):
            self._input.clear()
        else:
            self._input.setText(self._history[index])
