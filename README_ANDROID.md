# 硬件监控 - 安卓客户端使用说明

## 文件结构
```
555/
├── HardwareMonitor.exe          # 原版硬件监控工具（仅GUI）
├── hardware_monitor_gui.py    # GUI源代码
├── hardware_server.py          # 服务器版（GUI+HTTP服务器+UDP广播）
├── android_app/               # Android客户端项目
│   ├── app/
│   │   ├── build.gradle
│   │   └── src/main/
│   │       ├── AndroidManifest.xml
│   │       ├── java/com/example/hardwaremonitor/MainActivity.java
│   │       └── res/
│   │           ├── layout/activity_main.xml
│   │           └── values/strings.xml
│   ├── build.gradle
│   └── settings.gradle
└── README_ANDROID.md          # 本文件
```

## 快速开始

### 1. 启动Python服务器（Windows端）
有两种方式：
- **方式A（推荐）**：双击运行 `HardwareServer.exe`（需先打包）
- **方式B**：命令行运行 `python hardware_server.py`

服务器将：
- 启动硬件监控GUI
- 启动HTTP服务器（端口8000）
- 启动UDP广播（端口9000），通知安卓客户端服务器地址

### 2. 打包 hardware_server.py 为 exe（可选）
如果还没有exe，可以运行：
```bash
pyinstaller --onefile --windowed --uac-admin --name="HardwareServer" ^
  --hidden-import wmi --hidden-import pynvml --hidden-import nvidia_ml_py ^
  --hidden-import tkinter --hidden-import pythoncom ^
  --hidden-import http.server --hidden-import socketserver ^
  hardware_server.py
```

### 3. 编译Android客户端APK

#### 前提条件
- 安装 [Android Studio](https://developer.android.com/studio)
- Android SDK 已安装，目标API 34

#### 步骤
1. 打开Android Studio
2. 选择 **Open** → 导航到 `D:\Users\Noyuha\Desktop\555\android_app` → 点击OK
3. 等待Gradle同步完成（可能需要下载依赖）
4. 连接Android设备（开启USB调试）或启动模拟器（API 34）
5. 点击工具栏的 **Run** 按钮（绿色三角形）安装到设备
6. 要生成APK文件：
   - 菜单选择 **Build** → **Build Bundle(s) / APK(s)** → **Build APK(s)**
   - 生成的APK位置：`android_app/app/build/outputs/apk/debug/app-debug.apk`

### 4. 使用流程
1. Windows端运行HardwareServer.exe（以管理员身份）
2. Android设备连接到同一局域网（Wi-Fi）
3. 打开Android应用“硬件监控客户端”
4. 应用会自动搜索服务器（通过UDP广播）
5. 找到服务器后，自动加载监控页面
6. 查看CPU、GPU、内存等实时数据

## 故障排除

### 服务器未找到
- 确保Windows和Android在同一局域网
- 检查Windows防火墙是否阻止Python或exe
- 尝试临时关闭防火墙测试

### UDP广播被阻止
- 确保路由器未禁用广播
- 可尝试手动输入服务器IP（需修改Android代码）

### Android应用无法加载页面
- 在浏览器中访问 `http://服务器IP:8000/` 测试
- 检查服务器是否正常运行

## 技术细节
- **服务器发现**：UDP广播（端口9000），消息格式 `HARDWARE_MONITOR:8000`
- **数据接口**：HTTP GET `http://服务器IP:8000/data` 返回JSON
- **网页界面**：HTTP GET `http://服务器IP:8000/` 返回自动刷新的HTML页面
- **兼容性**：Android API 34（Android 14）
