# 硬件监控工具

## 文件说明
- `HardwareMonitor.exe` - 可执行文件，双击运行即可
- `hardware_monitor_gui.py` - 源代码（可选）

## 功能
- CPU：负载、频率、温度（需OpenHardwareMonitor）
- NVIDIA GPU：温度、功耗、风扇、负载、显存
- 内存：使用量、使用率

## 使用方法

### 直接运行exe
双击 `HardwareMonitor.exe` 即可启动

### 获取CPU温度
需要以管理员身份运行 OpenHardwareMonitor：
1. 下载：https://openhardwaremonitor.org/downloads/
2. 以管理员身份运行 OpenHardwareMonitor.exe
3. 保持 OpenHardwareMonitor 运行，再启动本工具

### 不依赖OpenHardwareMonitor
即使没有OpenHardwareMonitor，程序也能正常显示GPU和内存信息

## 注意事项
- NVIDIA GPU信息需要安装显卡驱动
- CPU温度需要OpenHardwareMonitor支持
- 程序每2秒自动刷新数据

## 重新打包（可选）
如需修改后重新打包：
```bash
pip install pyinstaller
pyinstaller --onefile --windowed --name="HardwareMonitor" hardware_monitor_gui.py
```
生成的exe在 `dist` 文件夹中
