import tkinter as tk
from tkinter import ttk, font, messagebox
import psutil
import time
import threading
import wmi
import sys
import ctypes
import pythoncom

def is_admin():
    try:
        return ctypes.windll.shell32.IsUserAnAdmin()
    except:
        return False

def run_as_admin():
    if sys.argv[-1] != 'asadmin':
        script = sys.executable if getattr(sys, 'frozen', False) else sys.argv[0]
        params = ' '.join(sys.argv[1:]) + ' asadmin'
        ctypes.windll.shell32.ShellExecuteW(None, 'runas', sys.executable, f'"{script}" {params}', None, 1)
        return True
    return False

try:
    import pynvml as nvml
    nvml_available = True
except:
    try:
        import nvidia_ml_py as nvml
        nvml_available = True
    except:
        nvml_available = False

class HardwareMonitor:
    def __init__(self):
        self.nvml_initialized = False
        self.last_net_io = None
        self.last_net_time = None
        self.init_nvml()

    def init_nvml(self):
        if not nvml_available:
            return
        try:
            nvml.nvmlInit()
            self.nvml_initialized = True
        except:
            self.nvml_initialized = False

    def get_cpu_info(self):
        info = {'temp': None, 'load': None, 'freq': None, 'error': None}
        try:
            wmi_conn = wmi.WMI(namespace='root\\OpenHardwareMonitor')
            for sensor in wmi_conn.Sensor():
                if sensor.SensorType == 'Temperature' and 'CPU' in sensor.Name:
                    info['temp'] = sensor.Value
                    break
            if info['temp'] is None:
                info['error'] = "未找到CPU温度传感器"
        except Exception as e:
            info['error'] = f"WMI错误: {str(e)}"
        info['load'] = psutil.cpu_percent(interval=0.1)
        freq = psutil.cpu_freq()
        if freq:
            info['freq'] = freq.current
        return info

    def get_gpu_info(self):
        gpus = []
        pcie_tx = None
        pcie_rx = None
        try:
            wmi_conn = wmi.WMI(namespace='root\\OpenHardwareMonitor')
            for sensor in wmi_conn.Sensor():
                if 'GPU PCIE Tx' in sensor.Name and sensor.SensorType == 'Throughput':
                    pcie_tx = sensor.Value
                elif 'GPU PCIE Rx' in sensor.Name and sensor.SensorType == 'Throughput':
                    pcie_rx = sensor.Value
        except:
            pass
        if self.nvml_initialized:
            try:
                device_count = nvml.nvmlDeviceGetCount()
                for i in range(device_count):
                    handle = nvml.nvmlDeviceGetHandleByIndex(i)
                    try:
                        name = nvml.nvmlDeviceGetName(handle)
                        if isinstance(name, bytes):
                            name = name.decode('utf-8')
                    except:
                        name = "NVIDIA GPU"
                    gpu = {'name': name}
                    try:
                        gpu['temp'] = nvml.nvmlDeviceGetTemperature(handle, nvml.NVML_TEMPERATURE_GPU)
                    except:
                        gpu['temp'] = None
                    try:
                        gpu['power'] = nvml.nvmlDeviceGetPowerUsage(handle) / 1000.0
                    except:
                        gpu['power'] = None
                    try:
                        gpu['fan'] = nvml.nvmlDeviceGetFanSpeed(handle)
                    except:
                        gpu['fan'] = None
                    try:
                        util = nvml.nvmlDeviceGetUtilizationRates(handle)
                        gpu['load'] = util.gpu
                    except:
                        gpu['load'] = None
                    try:
                        mem = nvml.nvmlDeviceGetMemoryInfo(handle)
                        gpu['mem_used'] = mem.used / 1024**2
                        gpu['mem_total'] = mem.total / 1024**2
                    except:
                        gpu['mem_used'] = None
                        gpu['mem_total'] = None
                    gpu['pcie_tx'] = pcie_tx
                    gpu['pcie_rx'] = pcie_rx
                    gpus.append(gpu)
            except:
                pass
        return gpus

    def get_memory_info(self):
        mem = psutil.virtual_memory()
        return {
            'total': mem.total / (1024**3),
            'used': mem.used / (1024**3),
            'percent': mem.percent
        }

    def get_network_info(self):
        current_net = psutil.net_io_counters(pernic=True)
        current_time = time.time()
        active_nics = []
        if self.last_net_io is not None and self.last_net_time is not None:
            time_diff = current_time - self.last_net_time
            for nic, stats in current_net.items():
                if 'loopback' in nic.lower() or 'lo' in nic.lower():
                    continue
                if nic in self.last_net_io:
                    last_stats = self.last_net_io[nic]
                    upload = (stats.bytes_sent - last_stats.bytes_sent) / time_diff / 1024
                    download = (stats.bytes_recv - last_stats.bytes_recv) / time_diff / 1024
                    active_nics.append({
                        'name': nic,
                        'upload': upload,
                        'download': download
                    })
        else:
            for nic, stats in current_net.items():
                if 'loopback' in nic.lower() or 'lo' in nic.lower():
                    continue
                active_nics.append({
                    'name': nic,
                    'upload': 0,
                    'download': 0
                })
        self.last_net_io = current_net
        self.last_net_time = current_time
        return active_nics

class HardwareGUI:
    def __init__(self, root):
        self.root = root
        self.monitor = HardwareMonitor()
        self.running = True
        self.setup_ui()
        self.net_widgets = {}
        self.cpu_thread = threading.Thread(target=self.update_loop, daemon=True)
        self.gpu_thread = threading.Thread(target=self.update_loop_gpu, daemon=True)
        self.mem_thread = threading.Thread(target=self.update_loop_mem, daemon=True)
        self.net_thread = threading.Thread(target=self.update_loop_net, daemon=True)
        self.cpu_thread.start()
        self.gpu_thread.start()
        self.mem_thread.start()
        self.net_thread.start()

    def setup_ui(self):
        self.root.title("硬件监控工具")
        self.root.configure(bg='#2b2b2b')
        title_font = font.Font(family="Arial", size=16, weight="bold")
        label_font = font.Font(family="Arial", size=10)
        bold_font = font.Font(family="Arial", size=10, weight="bold")
        title = tk.Label(self.root, text="硬件监控面板", font=title_font, bg='#2b2b2b', fg='#ffffff')
        title.pack(pady=10)
        self.admin_warning = tk.Label(self.root, text="⚠ 请以管理员身份运行以获取完整数据", font=("Arial", 9), bg='#2b2b2b', fg='#ff6600')
        if not is_admin():
            self.admin_warning.pack(pady=5)
        main_frame = tk.Frame(self.root, bg='#2b2b2b')
        main_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=10)
        cpu_frame = tk.LabelFrame(main_frame, text="CPU", font=bold_font, bg='#3c3c3c', fg='#ffffff', labelanchor='n')
        cpu_frame.pack(fill=tk.X, pady=5)
        self.cpu_temp = tk.Label(cpu_frame, font=label_font, bg='#3c3c3c', fg='#00ff00', anchor='w')
        self.cpu_temp.pack(fill=tk.X, padx=10, pady=2)
        self.cpu_load = tk.Label(cpu_frame, font=label_font, bg='#3c3c3c', fg='#00ff00', anchor='w')
        self.cpu_load.pack(fill=tk.X, padx=10, pady=2)
        self.cpu_freq = tk.Label(cpu_frame, font=label_font, bg='#3c3c3c', fg='#00ff00', anchor='w')
        self.cpu_freq.pack(fill=tk.X, padx=10, pady=2)
        self.cpu_error = tk.Label(cpu_frame, font=("Arial", 8), bg='#3c3c3c', fg='#ff6600', anchor='w')
        self.cpu_error.pack(fill=tk.X, padx=10, pady=2)
        gpu_frame = tk.LabelFrame(main_frame, text="GPU", font=bold_font, bg='#3c3c3c', fg='#ffffff', labelanchor='n')
        gpu_frame.pack(fill=tk.X, pady=5)
        self.gpu_frame = gpu_frame
        self.gpu_labels = []
        frame = tk.Frame(gpu_frame, bg='#3c3c3c')
        frame.pack(fill=tk.X, padx=10, pady=2)
        labels = {
            'name': tk.Label(frame, font=bold_font, bg='#3c3c3c', fg='#00aaff', anchor='w'),
            'temp': tk.Label(frame, font=label_font, bg='#3c3c3c', fg='#00ff00', anchor='w'),
            'power': tk.Label(frame, font=label_font, bg='#3c3c3c', fg='#ffff00', anchor='w'),
            'fan': tk.Label(frame, font=label_font, bg='#3c3c3c', fg='#00ffff', anchor='w'),
            'load': tk.Label(frame, font=label_font, bg='#3c3c3c', fg='#ff8800', anchor='w'),
            'mem': tk.Label(frame, font=label_font, bg='#3c3c3c', fg='#ff00ff', anchor='w'),
            'pcie_tx': tk.Label(frame, font=label_font, bg='#3c3c3c', fg='#00ccff', anchor='w'),
            'pcie_rx': tk.Label(frame, font=label_font, bg='#3c3c3c', fg='#00ccff', anchor='w')
        }
        for lbl in labels.values():
            lbl.pack(fill=tk.X)
        self.gpu_labels.append(labels)
        mem_frame = tk.LabelFrame(main_frame, text="内存", font=bold_font, bg='#3c3c3c', fg='#ffffff', labelanchor='n')
        mem_frame.pack(fill=tk.X, pady=5)
        self.mem_label = tk.Label(mem_frame, font=label_font, bg='#3c3c3c', fg='#ffff00', anchor='w')
        self.mem_label.pack(fill=tk.X, padx=10, pady=2)
        self.mem_bar = ttk.Progressbar(mem_frame, length=100, mode='determinate')
        self.mem_bar.pack(fill=tk.X, padx=10, pady=5)
        net_frame = tk.LabelFrame(main_frame, text="网络", font=bold_font, bg='#3c3c3c', fg='#ffffff', labelanchor='n')
        net_frame.pack(fill=tk.X, pady=5)
        self.net_frame = net_frame
        status_frame = tk.Frame(main_frame, bg='#2b2b2b')
        status_frame.pack(fill=tk.X, pady=5)
        self.status = tk.Label(status_frame, font=label_font, bg='#2b2b2b', fg='#00ff00')
        self.status.pack(side=tk.LEFT)
        self.connection_status = tk.Label(status_frame, font=label_font, bg='#2b2b2b', fg='#888888', anchor='w')
        self.connection_status.pack(side=tk.LEFT, padx=10)
        self.connection_status.config(text="等待连接...")
        self.time_label = tk.Label(status_frame, font=label_font, bg='#2b2b2b', fg='#ffffff')
        self.time_label.pack(side=tk.RIGHT)

    def update_loop(self):
        pythoncom.CoInitialize()
        while self.running:
            try:
                cpu_info = self.monitor.get_cpu_info()
                self.root.after(0, self.update_cpu_ui, cpu_info)
                time.sleep(2)
            except Exception as e:
                print(f"CPU更新错误: {e}")
                time.sleep(2)
        pythoncom.CoUninitialize()

    def update_loop_gpu(self):
        pythoncom.CoInitialize()
        while self.running:
            try:
                gpu_info = self.monitor.get_gpu_info()
                self.root.after(0, self.update_gpu_ui, gpu_info)
                time.sleep(2)
            except Exception as e:
                print(f"GPU更新错误: {e}")
                time.sleep(2)
        pythoncom.CoUninitialize()

    def update_loop_mem(self):
        while self.running:
            try:
                mem_info = self.monitor.get_memory_info()
                self.root.after(0, self.update_mem_ui, mem_info)
                time.sleep(2)
            except Exception as e:
                print(f"内存更新错误: {e}")
                time.sleep(2)

    def update_loop_net(self):
        while self.running:
            try:
                net_info = self.monitor.get_network_info()
                self.root.after(0, self.update_net_ui, net_info)
                time.sleep(2)
            except Exception as e:
                print(f"网络更新错误: {e}")
                time.sleep(2)

    def update_cpu_ui(self, cpu_info):
        if cpu_info['temp'] is not None:
            self.cpu_temp.config(text=f"温度: {cpu_info['temp']:.1f}°C", fg='#00ff00')
            self.cpu_error.config(text="")
        else:
            self.cpu_temp.config(text="温度: 未检测到", fg='#888888')
            if cpu_info.get('error'):
                self.cpu_error.config(text=f"提示: {cpu_info['error']}")
            else:
                self.cpu_error.config(text="提示: 请确认OpenHardwareMonitor正在运行")
        if cpu_info['load'] is not None:
            self.cpu_load.config(text=f"负载: {cpu_info['load']:.1f}%")
        if cpu_info['freq'] is not None:
            self.cpu_freq.config(text=f"频率: {cpu_info['freq']:.0f} MHz")
        self.status.config(text="状态: 运行中")
        self.time_label.config(text=time.strftime('%H:%M:%S'))

    def update_gpu_ui(self, gpu_info):
        labels = self.gpu_labels[0]
        if gpu_info:
            gpu = gpu_info[0]
            labels['name'].config(text=f"GPU: {gpu['name']}")
            if gpu.get('temp') is not None:
                labels['temp'].config(text=f"温度: {gpu['temp']:.1f}°C")
            else:
                labels['temp'].config(text="温度: N/A")
            if gpu.get('power') is not None:
                labels['power'].config(text=f"功耗: {gpu['power']:.1f} W")
            else:
                labels['power'].config(text="功耗: N/A")
            if gpu.get('fan') is not None:
                labels['fan'].config(text=f"风扇: {gpu['fan']}%")
            else:
                labels['fan'].config(text="风扇: N/A")
            if gpu.get('load') is not None:
                labels['load'].config(text=f"负载: {gpu['load']:.1f}%")
            else:
                labels['load'].config(text="负载: N/A")
            if gpu.get('mem_total') is not None:
                labels['mem'].config(text=f"显存: {gpu['mem_used']:.0f} / {gpu['mem_total']:.0f} MB")
            else:
                labels['mem'].config(text="显存: N/A")
            if gpu.get('pcie_tx') is not None:
                labels['pcie_tx'].config(text=f"PCIE Tx: {gpu['pcie_tx']:.2f} MB/s")
            else:
                labels['pcie_tx'].config(text="PCIE Tx: N/A")
            if gpu.get('pcie_rx') is not None:
                labels['pcie_rx'].config(text=f"PCIE Rx: {gpu['pcie_rx']:.2f} MB/s")
            else:
                labels['pcie_rx'].config(text="PCIE Rx: N/A")
        else:
            labels['name'].config(text="GPU: 未检测到")
            for key in ['temp', 'power', 'fan', 'load', 'mem', 'pcie_tx', 'pcie_rx']:
                labels[key].config(text=f"{key}: --")

    def update_mem_ui(self, mem_info):
        self.mem_label.config(text=f"内存: {mem_info['used']:.1f} / {mem_info['total']:.1f} GB ({mem_info['percent']:.1f}%)")
        self.mem_bar['value'] = mem_info['percent']

    def update_net_ui(self, net_info):
        current_nic_names = [nic['name'] for nic in net_info]
        if set(current_nic_names) != set(self.net_widgets.keys()):
            for widget in self.net_frame.winfo_children():
                widget.destroy()
            self.net_widgets.clear()
            if net_info:
                for nic in net_info:
                    nic_frame = tk.Frame(self.net_frame, bg='#3c3c3c')
                    nic_frame.pack(fill=tk.X, pady=2)
                    name_label = tk.Label(nic_frame, text=f"{nic['name']}:", font=("Arial", 10, "bold"), bg='#3c3c3c', fg='#00aaff', anchor='w')
                    name_label.pack(side=tk.LEFT)
                    upload = nic['upload']
                    download = nic['download']
                    upload_str = f"{upload:.1f} KB/s" if upload < 1024 else f"{upload/1024:.1f} MB/s"
                    download_str = f"{download:.1f} KB/s" if download < 1024 else f"{download/1024:.1f} MB/s"
                    upload_label = tk.Label(nic_frame, text=f"↑ {upload_str}", bg='#3c3c3c', fg='#ff6666', anchor='w')
                    upload_label.pack(side=tk.LEFT, padx=10)
                    download_label = tk.Label(nic_frame, text=f"↓ {download_str}", bg='#3c3c3c', fg='#6666ff', anchor='w')
                    download_label.pack(side=tk.LEFT, padx=10)
                    self.net_widgets[nic['name']] = {
                        'upload': upload_label,
                        'download': download_label
                    }
            else:
                no_net = tk.Label(self.net_frame, text="未检测到活动网络", bg='#3c3c3c', fg='#888888', anchor='w')
                no_net.pack(fill=tk.X, pady=2)
        else:
            for nic in net_info:
                widgets = self.net_widgets.get(nic['name'])
                if widgets:
                    upload = nic['upload']
                    download = nic['download']
                    upload_str = f"{upload:.1f} KB/s" if upload < 1024 else f"{upload/1024:.1f} MB/s"
                    download_str = f"{download:.1f} KB/s" if download < 1024 else f"{download/1024:.1f} MB/s"
                    widgets['upload'].config(text=f"↑ {upload_str}")
                    widgets['download'].config(text=f"↓ {download_str}")

    def on_closing(self):
        self.running = False
        self.root.destroy()

def main():
    if not is_admin():
        result = messagebox.askyesno("需要管理员权限", 
            "建议以管理员身份运行以获取完整的硬件信息（如CPU温度）。\n\n是否现在以管理员身份重新运行？",
            icon='warning')
        if result:
            if run_as_admin():
                sys.exit(0)
    root = tk.Tk()
    app = HardwareGUI(root)
    root.protocol("WM_DELETE_WINDOW", app.on_closing)
    root.mainloop()
    if hasattr(app.monitor, 'nvml_initialized') and app.monitor.nvml_initialized:
        try:
            nvml.nvmlShutdown()
        except:
            pass

if __name__ == "__main__":
    main()
