import sys
import serial
from PyQt5 import QtWidgets, QtCore
import pyqtgraph as pg


class SerialPlotter(QtWidgets.QWidget):
    def __init__(self, port='/dev/tty.usbserial-10', baudrate=115200):
        super().__init__()
        self.setWindowTitle("Serial Data Plotter")
        self.resize(800, 600)
        self.setWindowFlags(self.windowFlags() | QtCore.Qt.WindowStaysOnTopHint)

        # Serial setup
        try:
            self.ser = serial.Serial(port, baudrate, timeout=1)
        except serial.SerialException as e:
            QtWidgets.QMessageBox.critical(self, "Serial Error", f"Could not open serial port:\n{e}")
            sys.exit(1)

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

        # Layout
        layout = QtWidgets.QVBoxLayout()
        layout.addWidget(self.plot_widget)
        self.setLayout(layout)

        # Timer for updating
        self.timer = QtCore.QTimer()
        self.timer.timeout.connect(self.update_data)
        self.timer.start(10)  # 50 ms

    def update_data(self):
        try:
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

                    self.plot_widget.enableAutoRange(axis=pg.ViewBox.YAxis, enable=True)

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
    # Adjust port and baudrate as needed
    window = SerialPlotter()
    window.show()
    window.setWindowFlags(window.windowFlags() | QtCore.Qt.WindowStaysOnTopHint)
    window.show()
    sys.exit(app.exec_())
