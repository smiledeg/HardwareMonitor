import json
import threading
import time
import socket
from http.server import HTTPServer, BaseHTTPRequestHandler
import sys

# 导入硬件监控相关
from hardware_monitor_gui import HardwareMonitor, is_admin, run_as_admin, HardwareGUI
import tkinter as tk
from tkinter import messagebox

class HardwareDataHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == '/data':
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            monitor = self.server.monitor
            cpu_info = monitor.get_cpu_info()
            gpu_info = monitor.get_gpu_info()
            mem_info = monitor.get_memory_info()
            net_info = monitor.get_network_info()
            data = {
                'cpu': cpu_info,
                'gpu': gpu_info,
                'memory': mem_info,
                'network': net_info,
                'time': time.strftime('%H:%M:%S')
            }
            self.wfile.write(json.dumps(data).encode())
            # 更新连接状态
            client_ip = self.client_address[0]
            self.server.last_client_ip = client_ip
            self.server.last_connect_time = time.strftime('%H:%M:%S')
            self.server.client_connected = True
        elif self.path == '/':
            self.send_response(200)
            self.send_header('Content-type', 'text/html')
            self.end_headers()
            html = """
            <html>
            <head>
                <title>硬件监控</title>
                <meta name="viewport" content="width=device-width, initial-scale=1">
                <meta http-equiv="refresh" content="3">
                <style>
                    body{font-family:Arial;background:#2b2b2b;color:white;padding:10px;margin:0;font-size:14px;}
                    h1{font-size:20px;margin:10px 0;}
                    .section{background:#3c3c3c;padding:15px;margin:10px 0;border-radius:8px;}
                    h3{margin:0 0 10px 0;color:#00aaff;}
                    .row{display:flex;justify-content:space-between;padding:5px 0;border-bottom:1px solid #555;}
                    .label{color:#888;}
                    .value{font-weight:bold;color:#00ff00;}
                    .warn{color:#ff6600;}
                    .up{color:#ff6666;}
                    .down{color:#6666ff;}
                </style>
            </head>
            <body>
                <h1>硬件监控</h1>
                <div id="data">加载中...</div>
                <script>
                    function updateData() {
                        fetch('/data')
                            .then(r => r.json())
                            .then(d => {
                                let html = '';
                                html += '<div class="section"><h3>CPU</h3>';
                                if(d.cpu.temp) html += '<div class="row"><span class="label">温度</span><span class="value">' + d.cpu.temp.toFixed(1) + '°C</span></div>';
                                if(d.cpu.load) html += '<div class="row"><span class="label">负载</span><span class="value">' + d.cpu.load.toFixed(1) + '%</span></div>';
                                if(d.cpu.freq) html += '<div class="row"><span class="label">频率</span><span class="value">' + d.cpu.freq.toFixed(0) + ' MHz</span></div>';
                                
                                if(d.gpu && d.gpu.length > 0) {
                                    html += '<div class="section"><h3>GPU: ' + d.gpu[0].name + '</h3>';
                                    if(d.gpu[0].temp) html += '<div class="row"><span class="label">温度</span><span class="value">' + d.gpu[0].temp.toFixed(1) + '°C</span></div>';
                                    if(d.gpu[0].power) html += '<div class="row"><span class="label">功耗</span><span class="value">' + d.gpu[0].power.toFixed(1) + ' W</span></div>';
                                    if(d.gpu[0].fan) html += '<div class="row"><span class="label">风扇</span><span class="value">' + d.gpu[0].fan + '%</span></div>';
                                    if(d.gpu[0].load) html += '<div class="row"><span class="label">负载</span><span class="value">' + d.gpu[0].load.toFixed(1) + '%</span></div>';
                                    if(d.gpu[0].pcie_tx) html += '<div class="row"><span class="label">PCIE Tx</span><span class="value">' + d.gpu[0].pcie_tx.toFixed(2) + ' MB/s</span></div>';
                                    if(d.gpu[0].pcie_rx) html += '<div class="row"><span class="label">PCIE Rx</span><span class="value">' + d.gpu[0].pcie_rx.toFixed(2) + ' MB/s</span></div>';
                                }
                                
                                html += '<div class="section"><h3>内存</h3>';
                                html += '<div class="row"><span class="label">使用</span><span class="value">' + d.memory.used.toFixed(1) + ' / ' + d.memory.total.toFixed(1) + ' GB (' + d.memory.percent.toFixed(1) + '%)</span></div>';
                                
                                if(d.network && d.network.length > 0) {
                                    html += '<div class="section"><h3>网络</h3>';
                                    d.network.forEach(nic => {
                                        html += '<h4>' + nic.name + '</h4>';
                                        html += '<div class="row"><span class="up">↑ 上传</span><span class="value">' + (nic.upload < 1024 ? nic.upload.toFixed(1) + ' KB/s' : (nic.upload/1024).toFixed(1) + ' MB/s') + '</span></div>';
                                        html += '<div class="row"><span class="down">↓ 下载</span><span class="value">' + (nic.download < 1024 ? nic.download.toFixed(1) + ' KB/s' : (nic.download/1024).toFixed(1) + ' MB/s') + '</span></div>';
                                    });
                                }
                                
                                html += '<p style="color:#666;font-size:12px;text-align:center;">更新时间: ' + d.time + '</p>';
                                document.getElementById('data').innerHTML = html;
                            })
                            .catch(e => {
                                document.getElementById('data').innerHTML = '<p class="warn">连接错误，请刷新</p>';
                            });
                    }
                    updateData();
                    setInterval(updateData, 3000);
                </script>
            </body>
            </html>
            """
            self.wfile.write(html.encode())
        else:
            self.send_error(404)
    
    def log_message(self, format, *args):
        pass

class HardwareServer(threading.Thread):
    def __init__(self, monitor, port=8000):
        super().__init__(daemon=True)
        self.monitor = monitor
        self.port = port
        self.server = None
        self.last_client_ip = None
        self.last_connect_time = None
        self.client_connected = False
        
    def run(self):
        try:
            self.server = HTTPServer(('0.0.0.0', self.port), HardwareDataHandler)
            self.server.monitor = self.monitor
            print(f"HTTP服务器启动在端口 {self.port}")
            self.server.serve_forever()
        except Exception as e:
            print(f"HTTP服务器错误: {e}")
    
    def stop(self):
        if self.server:
            self.server.shutdown()

class UDPBroadcaster(threading.Thread):
    def __init__(self, port=8000, interval=5):
        super().__init__(daemon=True)
        self.port = port
        self.interval = interval
        self.running = True
        
    def run(self):
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        while self.running:
            try:
                message = f"HARDWARE_MONITOR:{self.port}"
                sock.sendto(message.encode(), ('255.255.255.255', 9000))
                print(f"UDP广播: {message}")
            except Exception as e:
                print(f"广播错误: {e}")
            time.sleep(self.interval)
        sock.close()
    
    def stop(self):
        self.running = False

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
    monitor = app.monitor
    
    server = HardwareServer(monitor, 8000)
    app.server = server  # 传递server给GUI
    server.start()
    
    broadcaster = UDPBroadcaster(8000)
    broadcaster.start()
    
    # 定期检查连接状态
    def check_connection_status():
        if hasattr(app, 'server') and app.server.client_connected:
            status = f"已连接: {app.server.last_client_ip} @ {app.server.last_connect_time}"
            app.connection_status.config(text=status, fg='#00ff00')
        else:
            app.connection_status.config(text="等待连接...", fg='#888888')
        root.after(2000, check_connection_status)
    
    root.after(0, check_connection_status)
    
    print("服务器已启动，Android客户端可通过UDP广播自动发现")
    print(f"本机IP地址请查看网络设置，HTTP端口: 8000")
    
    root.protocol("WM_DELETE_WINDOW", lambda: (broadcaster.stop(), server.stop(), app.on_closing()))
    root.mainloop()
    
    broadcaster.stop()
    server.stop()
    
    if hasattr(monitor, 'nvml_initialized') and monitor.nvml_initialized:
        try:
            import nvidia_ml_py as nvml
            nvml.nvmlShutdown()
        except:
            pass

if __name__ == "__main__":
    main()
