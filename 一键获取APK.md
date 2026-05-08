# 一键上传到GitHub并获取APK

## 前提条件
1. 有GitHub账号
2. 创建新仓库（不要初始化README）

## 步骤

### 1. 初始化Git并上传
在 `D:\Users\Noyuha\Desktop\555` 文件夹中：
```bash
git init
git add .
git commit -m "初始提交：硬件监控PC端和Android客户端"
git remote add origin https://github.com/你的用户名/仓库名.git
git push -u origin main
```

### 2. 等待编译
- 进入你的GitHub仓库
- 点击 **Actions** 标签页
- 等待工作流完成（绿色对勾）
- 点击完成的任务 → 下载 **Artifacts**

### 3. 获取APK
下载的zip文件解压后，得到 `app-debug.apk`

## 如果Git未安装
1. 下载Git：https://git-scm.com/download/win
2. 安装后重新打开PowerShell
3. 执行上述Git命令
