import sys
import signal
import serial
import serial.tools.list_ports
from PyQt5 import QtWidgets, QtCore
import pyqtgraph as pg

class SerialBarGraph(QtWidgets.QWidget):
    def __init__(self, baudrate=115200):
        super().__init__()
        self.setWindowTitle("Serial Bar Graph")
        self.resize(600, 500)
        self.setWindowFlags(self.windowFlags() | QtCore.Qt.WindowStaysOnTopHint)

        self._setup_bargraph_ui()

        # Serial setup
        port_name = self._get_saved_port()
        self.ser = None
        if port_name:
            try:
                self.ser = serial.Serial(port_name, baudrate, timeout=1)
            except serial.SerialException:
                self.ser, port_name = self._prompt_and_connect_port(baudrate)
                if self.ser and port_name:
                    self._save_port(port_name)
        else:
            self.ser, port_name = self._prompt_and_connect_port(baudrate)
            if self.ser and port_name:
                self._save_port(port_name)
        if self.ser is None:
            QtWidgets.QMessageBox.warning(self, "No Serial Port", "No serial port was selected. The application will now close.")
            QtCore.QTimer.singleShot(100, QtWidgets.qApp.quit)
            return

    def _setup_bargraph_ui(self):
        # PyQtGraph setup - Dark theme
        self.plot_widget = pg.PlotWidget()
        self.plot_widget.setBackground('#121212')
        self.plot_widget.showGrid(x=True, y=True, alpha=0.3)
        self.plot_widget.getAxis('left').setPen(pg.mkPen('w'))
        self.plot_widget.getAxis('bottom').setPen(pg.mkPen('w'))
        self.plot_widget.getAxis('left').setTextPen(pg.mkPen('w'))
        self.plot_widget.getAxis('bottom').setTextPen(pg.mkPen('w'))
        # Set x-axis ticks to show bar labels
        ax = self.plot_widget.getAxis('bottom')
        ax.setTicks([[ (0, 'LEFT'), (1, 'BACK'), (2, 'RIGHT') ]])
        self.plot_widget.setYRange(0, 100)

        # Create individual BarGraphItems for each bar with its own color
        self.left_bar = pg.BarGraphItem(x=[0], height=[0], width=0.7, brush=pg.mkBrush('#ff5555'))
        self.back_bar = pg.BarGraphItem(x=[1], height=[0], width=0.7, brush=pg.mkBrush('#55ff55'))
        self.right_bar = pg.BarGraphItem(x=[2], height=[0], width=0.7, brush=pg.mkBrush('#5555ff'))
        self.plot_widget.addItem(self.left_bar)
        self.plot_widget.addItem(self.back_bar)
        self.plot_widget.addItem(self.right_bar)

        # Numeric labels above bars
        self.left_label = pg.TextItem(html='<div style="text-align: center; font-family: Arial; font-weight: bold;"><span style="color: #ff5555; font-size: 18pt;">0</span></div>', anchor=(0.5, 0))
        self.back_label = pg.TextItem(html='<div style="text-align: center; font-family: Arial; font-weight: bold;"><span style="color: #55ff55; font-size: 18pt;">0</span></div>', anchor=(0.5, 0))
        self.right_label = pg.TextItem(html='<div style="text-align: center; font-family: Arial; font-weight: bold;"><span style="color: #5555ff; font-size: 18pt;">0</span></div>', anchor=(0.5, 0))
        self.plot_widget.addItem(self.left_label)
        self.plot_widget.addItem(self.back_label)
        self.plot_widget.addItem(self.right_label)
        self.left_label.setPos(0, 5)
        self.back_label.setPos(1, 5)
        self.right_label.setPos(2, 5)

        layout = QtWidgets.QVBoxLayout()
        layout.addWidget(self.plot_widget)

        # --- Improved Motor Control Buttons ---
        self.command_timers = {}  # For per-button timers
        motor_grid = QtWidgets.QGridLayout()
        motor_labels = ['A', 'B', 'C']
        motor_cmds = {'A': ('A+', 'A-'), 'B': ('B+', 'B-'), 'C': ('C+', 'C-')}
        for col, m in enumerate(motor_labels):
            up_btn = QtWidgets.QPushButton("▲")
            up_btn.setFixedHeight(80)
            down_btn = QtWidgets.QPushButton("▼")
            down_btn.setFixedHeight(80)
            # Helper to create handler for command
            def make_start_cmd(cmd):
                def start():
                    # If timer exists, stop it first
                    if cmd in self.command_timers:
                        self.command_timers[cmd].stop()
                    timer = QtCore.QTimer(self)
                    timer.setInterval(100)
                    timer.timeout.connect(lambda: self._send_command(cmd))
                    timer.start()
                    self.command_timers[cmd] = timer
                    self._send_command(cmd)  # Immediate send
                return start
            def make_stop_cmd(cmd):
                def stop():
                    t = self.command_timers.pop(cmd, None)
                    if t:
                        t.stop()
                return stop
            up_cmd, down_cmd = motor_cmds[m]
            up_btn.pressed.connect(make_start_cmd(up_cmd))
            up_btn.released.connect(make_stop_cmd(up_cmd))
            down_btn.pressed.connect(make_start_cmd(down_cmd))
            down_btn.released.connect(make_stop_cmd(down_cmd))
            motor_grid.addWidget(up_btn, 0, col)
            motor_grid.addWidget(down_btn, 1, col)
        layout.addLayout(motor_grid)

        # --- STOP BUTTON ---
        stop_btn = QtWidgets.QPushButton("STOP")
        stop_btn.setStyleSheet("background-color: red; color: white; font-weight: bold; font-size: 14pt;")
        stop_btn.setFixedHeight(60)
        stop_btn.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Fixed)
        stop_btn.clicked.connect(self._handle_stop_pressed)
        stop_btn_layout = QtWidgets.QHBoxLayout()
        stop_btn_layout.addStretch(1)
        stop_btn_layout.addWidget(stop_btn)
        stop_btn_layout.addStretch(1)
        layout.addLayout(stop_btn_layout)

        self.setLayout(layout)

    def _handle_stop_pressed(self):
        # Stop all timers (no more commands sent)
        for t in self.command_timers.values():
            t.stop()
        self.command_timers.clear()
        self._send_command("STOP")
    def _send_command(self, cmd):
        try:
            if self.ser and self.ser.is_open:
                self.ser.write((cmd + '\n').encode('utf-8'))
        except Exception as e:
            print(f"Failed to send command: {e}")

        # Animation state: current displayed heights for each bar
        self.left_current = 0.0
        self.back_current = 0.0
        self.right_current = 0.0
        # Target heights (start at zero)
        self.left_target = 0.0
        self.back_target = 0.0
        self.right_target = 0.0

        # Timer for updating
        self.timer = QtCore.QTimer()
        self.timer.timeout.connect(self.update_data)
        self.timer.start(10)

    # Serial management methods: copied from SerialPlotter
    def _get_saved_port(self):
        import os
        try:
            file_path = os.path.join(os.path.dirname(__file__), "last_port.txt")
            with open(file_path, "r") as f:
                port = f.read().strip()
                return port if port else None
        except Exception:
            return None

    def _save_port(self, port_name):
        import os
        try:
            file_path = os.path.join(os.path.dirname(__file__), "last_port.txt")
            with open(file_path, "w") as f:
                f.write(port_name)
        except Exception:
            pass

    def _prompt_and_connect_port(self, baudrate):
        ports = self._list_ports()
        if not ports:
            QtWidgets.QMessageBox.critical(self, "Serial Error", "No serial ports found.")
            return None, None
        port_name, ok = QtWidgets.QInputDialog.getItem(
            self,
            "Select Serial Port",
            "Select a serial port:",
            ports,
            0,
            False
        )
        if ok and port_name:
            try:
                ser = serial.Serial(port_name, baudrate, timeout=1)
                return ser, port_name
            except serial.SerialException as err:
                QtWidgets.QMessageBox.critical(self, "Serial Error", f"Failed to open selected port:\n{err}")
                return None, None
        else:
            return None, None

    def _list_ports(self):
        return [port.device for port in serial.tools.list_ports.comports()]

    def update_data(self):
        try:
            # Read serial only if any data is waiting
            if self.ser.in_waiting > 0:
                line = self.ser.readline().decode('utf-8').strip()
                if line:
                    parts = line.split('|')
                    if len(parts) == 3:
                        left, back, right = parts
                        left_val = float(left)
                        back_val = float(back)
                        right_val = float(right)
                        # Set target heights
                        self.left_target = float(left_val)
                        self.back_target = float(back_val)
                        self.right_target = float(right_val)
        except Exception as e:
            print(f"Error reading or parsing serial data: {e}")

        # Animate bar heights smoothly towards targets
        # Simple easing: move 10% of the way each tick
        self.left_current += (self.left_target - self.left_current) * 0.1
        self.back_current += (self.back_target - self.back_current) * 0.1
        self.right_current += (self.right_target - self.right_current) * 0.1

        # Update bars
        self.left_bar.setOpts(height=[self.left_current])
        self.back_bar.setOpts(height=[self.back_current])
        self.right_bar.setOpts(height=[self.right_current])

        # Update labels above bars
        self.left_label.setHtml(f'<div style="text-align: center; font-family: Arial; font-weight: bold;"><span style="color: #ff5555; font-size: 18pt;">{self.left_current:.2f}</span></div>')
        self.back_label.setHtml(f'<div style="text-align: center; font-family: Arial; font-weight: bold;"><span style="color: #55ff55; font-size: 18pt;">{self.back_current:.2f}</span></div>')
        self.right_label.setHtml(f'<div style="text-align: center; font-family: Arial; font-weight: bold;"><span style="color: #5555ff; font-size: 18pt;">{self.right_current:.2f}</span></div>')

        # Place labels just above each bar
        self.left_label.setPos(0, self.left_current + max(2, 0.04 * self.left_current))
        self.back_label.setPos(1, self.back_current + max(2, 0.04 * self.back_current))
        self.right_label.setPos(2, self.right_current + max(2, 0.04 * self.right_current))

    def closeEvent(self, event):
        self.timer.stop()
        if self.ser is not None and self.ser.is_open:
            self.ser.close()
        event.accept()

class SerialPlotter(QtWidgets.QWidget):
    def __init__(self, baudrate=115200):
        super().__init__()
        self.setWindowTitle("Serial Data Plotter")
        self.resize(800, 600)
        self.setWindowFlags(self.windowFlags() | QtCore.Qt.WindowStaysOnTopHint)

        self._setup_plot_ui()

        # Serial setup
        port_name = self._get_saved_port()
        self.ser = None
        if port_name:
            try:
                self.ser = serial.Serial(port_name, baudrate, timeout=1)
            except serial.SerialException:
                # Failed to open saved port, prompt user to select
                self.ser, port_name = self._prompt_and_connect_port(baudrate)
                if self.ser and port_name:
                    self._save_port(port_name)
        else:
            self.ser, port_name = self._prompt_and_connect_port(baudrate)
            if self.ser and port_name:
                self._save_port(port_name)
        if self.ser is None:
            QtWidgets.QMessageBox.warning(self, "No Serial Port", "No serial port was selected. The application will now close.")
            QtCore.QTimer.singleShot(100, QtWidgets.qApp.quit)
            return

    def _setup_plot_ui(self):
        # Data storage
        self.left_data = []
        self.back_data = []
        self.right_data = []
        self.max_points = 1000  # number of points to show on graph

        # PyQtGraph setup - Dark theme
        self.plot_widget = pg.PlotWidget()
        self.plot_widget.setBackground('#121212')  # Dark background
        self.plot_widget.showGrid(x=True, y=True, alpha=0.3)
        self.plot_widget.getAxis('left').setPen(pg.mkPen('w'))
        self.plot_widget.getAxis('bottom').setPen(pg.mkPen('w'))
        self.plot_widget.getAxis('left').setTextPen(pg.mkPen('w'))
        self.plot_widget.getAxis('bottom').setTextPen(pg.mkPen('w'))
        self.plot_widget.addLegend(labelTextColor='w')
        # Set fixed Y-axis range to stabilize the graph
        self.plot_widget.setYRange(0, 1000)

        self.left_curve = self.plot_widget.plot(pen=pg.mkPen('#ff5555', width=2, cosmetic=True), name='LEFT')
        self.back_curve = self.plot_widget.plot(pen=pg.mkPen('#55ff55', width=2), name='BACK')
        self.right_curve = self.plot_widget.plot(pen=pg.mkPen('#5555ff', width=2), name='RIGHT')

        # Numeric labels with larger, elegant fonts and light colors
        label_style_left = '<div style="text-align: center; font-family: Arial; font-weight: bold;"><span style="color: #ff5555; font-size: 20pt;">LEFT: 0</span></div>'
        label_style_back = '<div style="text-align: center; font-family: Arial; font-weight: bold;"><span style="color: #55ff55; font-size: 20pt;">BACK: 0</span></div>'
        label_style_right = '<div style="text-align: center; font-family: Arial; font-weight: bold;"><span style="color: #5555ff; font-size: 20pt;">RIGHT: 0</span></div>'

        self.left_label = pg.TextItem(html=label_style_left, anchor=(1, 1))
        self.back_label = pg.TextItem(html=label_style_back, anchor=(1, 1))
        self.right_label = pg.TextItem(html=label_style_right, anchor=(1, 1))

        self.plot_widget.addItem(self.left_label)
        self.plot_widget.addItem(self.back_label)
        self.plot_widget.addItem(self.right_label)

        # --- Update Interval Control ---
        interval_layout = QtWidgets.QHBoxLayout()
        interval_label = QtWidgets.QLabel("Update Interval (ms)")
        self.update_interval_spinbox = QtWidgets.QSpinBox()
        self.update_interval_spinbox.setRange(5, 1000)
        self.update_interval_spinbox.setValue(10)
        self.update_interval_spinbox.setSingleStep(1)
        interval_layout.addWidget(interval_label)
        interval_layout.addWidget(self.update_interval_spinbox)
        self.update_interval_spinbox.valueChanged.connect(self._change_update_interval)

        # Toggle buttons for showing/hiding curves
        self.left_toggle_btn = QtWidgets.QPushButton("LEFT")
        self.left_toggle_btn.setCheckable(True)
        self.left_toggle_btn.setChecked(True)
        self.left_toggle_btn.toggled.connect(self._toggle_left)
        self.back_toggle_btn = QtWidgets.QPushButton("BACK")
        self.back_toggle_btn.setCheckable(True)
        self.back_toggle_btn.setChecked(True)
        self.back_toggle_btn.toggled.connect(self._toggle_back)
        self.right_toggle_btn = QtWidgets.QPushButton("RIGHT")
        self.right_toggle_btn.setCheckable(True)
        self.right_toggle_btn.setChecked(True)
        self.right_toggle_btn.toggled.connect(self._toggle_right)
        btn_layout = QtWidgets.QHBoxLayout()
        btn_layout.addWidget(self.left_toggle_btn)
        btn_layout.addWidget(self.back_toggle_btn)
        btn_layout.addWidget(self.right_toggle_btn)

        # Layout
        layout = QtWidgets.QVBoxLayout()
        layout.addLayout(interval_layout)
        layout.addLayout(btn_layout)
        layout.addWidget(self.plot_widget)

        # --- Improved Motor Control Buttons ---
        self.command_timers = {}  # For per-button timers
        motor_grid = QtWidgets.QGridLayout()
        motor_labels = ['A', 'B', 'C']
        motor_cmds = {'A': ('A+', 'A-'), 'B': ('B+', 'B-'), 'C': ('C+', 'C-')}
        for col, m in enumerate(motor_labels):
            up_btn = QtWidgets.QPushButton("▲")
            up_btn.setFixedHeight(80)
            down_btn = QtWidgets.QPushButton("▼")
            down_btn.setFixedHeight(80)
            def make_start_cmd(cmd):
                def start():
                    if cmd in self.command_timers:
                        self.command_timers[cmd].stop()
                    timer = QtCore.QTimer(self)
                    timer.setInterval(100)
                    timer.timeout.connect(lambda: self._send_command(cmd))
                    timer.start()
                    self.command_timers[cmd] = timer
                    self._send_command(cmd)
                return start
            def make_stop_cmd(cmd):
                def stop():
                    t = self.command_timers.pop(cmd, None)
                    if t:
                        t.stop()
                return stop
            up_cmd, down_cmd = motor_cmds[m]
            up_btn.pressed.connect(make_start_cmd(up_cmd))
            up_btn.released.connect(make_stop_cmd(up_cmd))
            down_btn.pressed.connect(make_start_cmd(down_cmd))
            down_btn.released.connect(make_stop_cmd(down_cmd))
            motor_grid.addWidget(up_btn, 0, col)
            motor_grid.addWidget(down_btn, 1, col)
        layout.addLayout(motor_grid)

        # --- STOP BUTTON ---
        stop_btn = QtWidgets.QPushButton("STOP")
        stop_btn.setStyleSheet("background-color: red; color: white; font-weight: bold; font-size: 14pt;")
        stop_btn.setFixedHeight(60)
        stop_btn.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Fixed)
        stop_btn.clicked.connect(self._handle_stop_pressed)
        stop_btn_layout = QtWidgets.QHBoxLayout()
        stop_btn_layout.addStretch(1)
        stop_btn_layout.addWidget(stop_btn)
        stop_btn_layout.addStretch(1)
        layout.addLayout(stop_btn_layout)

        self.setLayout(layout)

    def _handle_stop_pressed(self):
        # Stop all timers (no more commands sent)
        for t in self.command_timers.values():
            t.stop()
        self.command_timers.clear()
        self._send_command("STOP")
    def _send_command(self, cmd):
        try:
            if self.ser and self.ser.is_open:
                self.ser.write((cmd + '\n').encode('utf-8'))
        except Exception as e:
            print(f"Failed to send command: {e}")

        # Timer for updating
        self.timer = QtCore.QTimer()
        self.timer.timeout.connect(self.update_data)
        self.timer.start(10)  # Default 10 ms

    def _change_update_interval(self, value):
        self.timer.setInterval(value)

    def _toggle_left(self, state):
        self.left_curve.setVisible(state)

    def _toggle_back(self, state):
        self.back_curve.setVisible(state)

    def _toggle_right(self, state):
        self.right_curve.setVisible(state)

    def _get_saved_port(self):
        import os
        try:
            file_path = os.path.join(os.path.dirname(__file__), "last_port.txt")
            with open(file_path, "r") as f:
                port = f.read().strip()
                return port if port else None
        except Exception:
            return None

    def _save_port(self, port_name):
        import os
        try:
            file_path = os.path.join(os.path.dirname(__file__), "last_port.txt")
            with open(file_path, "w") as f:
                f.write(port_name)
        except Exception:
            pass

    def _prompt_and_connect_port(self, baudrate):
        ports = self._list_ports()
        if not ports:
            QtWidgets.QMessageBox.critical(self, "Serial Error", "No serial ports found.")
            return None, None
        port_name, ok = QtWidgets.QInputDialog.getItem(
            self,
            "Select Serial Port",
            "Select a serial port:",
            ports,
            0,
            False
        )
        if ok and port_name:
            try:
                ser = serial.Serial(port_name, baudrate, timeout=1)
                return ser, port_name
            except serial.SerialException as err:
                QtWidgets.QMessageBox.critical(self, "Serial Error", f"Failed to open selected port:\n{err}")
                return None, None
        else:
            return None, None

    def _list_ports(self):
        return [port.device for port in serial.tools.list_ports.comports()]

    def update_data(self):
        try:
            if self.ser.in_waiting == 0:
                return
            line = self.ser.readline().decode('utf-8').strip()
            if line:
                parts = line.split('|')
                if len(parts) == 3:
                    left, back, right = parts
                    left_val = float(left)
                    back_val = float(back)
                    right_val = float(right)

                    # Append data and keep length limited
                    self.left_data.append(left_val)
                    self.back_data.append(back_val)
                    self.right_data.append(right_val)

                    if len(self.left_data) > self.max_points:
                        self.left_data.pop(0)
                        self.back_data.pop(0)
                        self.right_data.pop(0)

                    # Update plots
                    x = list(range(len(self.left_data)))
                    self.left_curve.setData(x, self.left_data)
                    self.back_curve.setData(x, self.back_data)
                    self.right_curve.setData(x, self.right_data)

                    # No autorange here; Y range is fixed

                    # Update labels position and text
                    # Place labels above the latest data point
                    self.left_label.setHtml(f'<div style="text-align: center; font-family: Arial; font-weight: bold;"><span style="color: #ff5555; font-size: 20pt;">LEFT: {left_val:.2f}</span></div>')
                    self.back_label.setHtml(f'<div style="text-align: center; font-family: Arial; font-weight: bold;"><span style="color: #55ff55; font-size: 20pt;">BACK: {back_val:.2f}</span></div>')
                    self.right_label.setHtml(f'<div style="text-align: center; font-family: Arial; font-weight: bold;"><span style="color: #5555ff; font-size: 20pt;">RIGHT: {right_val:.2f}</span></div>')

                    if x:
                        self.left_label.setPos(x[-1], left_val + (max(self.left_data) - min(self.left_data))*0.05)
                        self.back_label.setPos(x[-1], back_val + (max(self.back_data) - min(self.back_data))*0.05)
                        self.right_label.setPos(x[-1], right_val + (max(self.right_data) - min(self.right_data))*0.05)
        except Exception as e:
            # Just print error and continue
            print(f"Error reading or parsing serial data: {e}")

    def closeEvent(self, event):
        self.timer.stop()
        if self.ser.is_open:
            self.ser.close()
        event.accept()

if __name__ == '__main__':
    app = QtWidgets.QApplication(sys.argv)
    # Uncomment one of the following lines to choose which window to show:
    window = SerialPlotter()
    # window = SerialBarGraph()
    window.show()
    window.setWindowFlags(window.windowFlags() | QtCore.Qt.WindowStaysOnTopHint)
    window.show()

    def signal_handler(sig, frame):
        print("Exiting on Ctrl+C")
        window.timer.stop()
        if getattr(window, 'ser', None) is not None and window.ser.is_open:
            window.ser.close()
        QtWidgets.qApp.quit()

    signal.signal(signal.SIGINT, signal_handler)

    sys.exit(app.exec_())
