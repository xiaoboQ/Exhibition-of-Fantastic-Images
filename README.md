# Exhibition of Fantastic Images

Exhibition of Fantastic Images 是一个面向 Windows 的本地像素画与拼豆图案编辑器。它不是单个算法演示脚本，而是一套可继续扩展的 PySide6 桌面项目，当前版本完成了从色盘获取、图片转换、人工编辑、项目保存到导出的基本闭环。

## 当前已实现

- 24×24 默认画布，可调整到 512×512；
- 类似“左侧导航器—中央画布—右侧工具与色盘”的三栏编辑布局；
- 画笔、橡皮擦、区域填充、吸管；
- 基于 `QUndoStack` 的撤销与重做；
- 参考图片导入、透明度叠加、按原比例移动/缩放取样区域；
- 默认查看/拖动画布，画笔、橡皮擦和填充需要用户显式选择后才会修改像素；
- 图片按当前色盘生成像素画；
- 最近邻、区域平均、区域主色三种采样；
- CIE Lab 最近颜色匹配；
- Floyd–Steinberg 抖动和孤立像素清理；
- OpenCV K-Means 从任意图片反推候选色盘；
- 从截图框选网格并按行列提取色块；
- 直接读取 Windows 剪贴板中的截图；
- JSON、`.beadpalette` 和 CSV 色盘导入导出；
- 色盘新建、重命名、颜色新增、颜色修改、启用/禁用、删除，以及从剪贴板纯色图片新增颜色；
- `.beadproj` 项目保存，项目内嵌色盘、图案和参考图；
- PNG、PDF 图纸和颜色用量 CSV 导出；
- 默认内置 MARD 拼豆 291 色，同时保留基础 32 色作为通用像素画色盘。

MARD 色盘中的 HEX 值用于屏幕显示和近似颜色匹配，真实拼豆材料颜色仍可能受批次、光照和显示器影响。

## 目录结构

```text
Exhibition of Fantastic Images/
├── src/beadpixel/
│   ├── algorithms/          # 颜色转换、图片转图案、K-Means 与网格取色
│   ├── resources/           # 内置色盘与图标
│   ├── ui/                  # PySide6 界面
│   ├── exporters.py         # PNG / PDF / CSV 导出
│   ├── models.py            # Palette、Pattern、Project
│   ├── palette_io.py        # 色盘格式
│   └── project_io.py        # .beadproj ZIP 工程格式
├── tests/                   # 不依赖 GUI 的自动化测试
├── docs/                    # 架构和文件格式说明
├── build_exe.ps1            # Windows EXE 构建脚本
├── BeadPixelStudio.spec     # PyInstaller 配置
└── pyproject.toml
```

## Windows 开发环境运行

建议使用 64 位 Python 3.11 或 3.12。项目依赖中包含 PySide6、NumPy、Pillow 和 OpenCV，因此不建议使用 Microsoft Store 的受限 Python 环境。

在 PowerShell 中进入项目目录：

```powershell
cd D:\path\to\BeadPixelStudio
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e .
python -m beadpixel
```

也可以双击 `run.bat`。它会在当前目录创建 `.venv`、安装依赖并启动程序。首次安装需要联网下载依赖。

如果 PowerShell 禁止激活脚本，可只对当前窗口执行：

```powershell
Set-ExecutionPolicy -Scope Process Bypass
```

## 基本使用流程

### 使用现有色盘把图片转成像素画

1. 启动程序；
2. 选择“文件 → 导入参考图片”；
3. 软件会按原图比例把图片放到画布下方，不会强制拉伸成画板形状；
4. 选择“调整参考图”工具，左键拖动图片，或用 `Ctrl + 鼠标滚轮` 缩放取样区域；
5. 选择“文件 → 生成像素画”；
6. 设置画布大小、采样方式和抖动等参数；
7. 使用画笔、橡皮擦和填充进行修正；
8. 保存为 `.beadproj` 或导出 PNG/PDF。

### 从图片反推 K-Means 色盘

1. 先导入参考图片；
2. 选择“色盘 → K-Means 从参考图提取”；
3. 设置 K，例如 16、24 或 32；
4. 查看候选颜色；
5. 确认替换当前色盘；
6. 再执行“生成像素画”。

K-Means 只能恢复输入图片中出现的主要颜色，不能证明得到官方完整色盘，也不能恢复未在图片中出现的颜色。

### 从游戏色盘截图提取颜色

1. 在游戏中截图或复制截图；
2. 选择“色盘 → 从剪贴板提取色盘”；
3. 鼠标框选色块区域；
4. 输入可见的行数和列数，例如 6 行、4 列；
5. 点击“按框选区域提取”；
6. 确认后保存为 `.beadpalette`。

对于需要滚动的长色盘，目前应分别提取多份文件，再人工合并。自动重叠合并属于后续功能。

### 管理和编辑色盘

1. 进入右侧“色盘”页签；
2. 使用“新建空白色盘”创建完全自定义的色盘；
3. 使用“重命名色盘”修改当前色盘名称；
4. 使用“添加颜色”打开颜色选择器新增颜色；
5. 复制一张接近纯色的图片或色块后，点击“从剪贴板纯色图添加”，软件会读取图片中位色并新增颜色；
6. 如果剪贴板图片颜色过于杂乱，软件会拒绝取色；
7. 选中一个颜色后，可以修改颜色值、编辑名称、启用/禁用或删除颜色；
8. 删除颜色会同步处理画布索引：正在使用该颜色的格子会被清空，后续颜色索引会前移。

## 运行测试

```powershell
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
pytest
```

测试覆盖：

- CIE Lab 颜色匹配；
- 图片转换结果只能引用当前色盘；
- K-Means 可重复性；
- 网格色盘行列顺序；
- `.beadproj` 保存后再读取的一致性；
- JSON 与 CSV 色盘往返；
- 空白色盘和剪贴板纯色图片取色。

## 打包为 Windows EXE

打包必须在 Windows 上执行。推荐先生成 `onedir` 目录，而不是直接生成单文件 EXE，因为 Qt、OpenCV 和图像插件的缺失问题在目录模式下更容易定位。

### 自动打包

右键 PowerShell 打开项目目录后执行：

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\build_exe.ps1
```

脚本将：

1. 创建或复用 `.venv`；
2. 安装运行依赖和 PyInstaller；
3. 运行测试；
4. 执行 `BeadPixelStudio.spec`；
5. 在 `dist\BeadPixelStudio\` 生成可分发目录。

启动文件：

```text
dist\BeadPixelStudio\BeadPixelStudio.exe
```

将整个 `dist\BeadPixelStudio` 目录压缩后即可发给其他 Windows 用户，对方不需要安装 Python。

### 手工打包

```powershell
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
pytest
pyinstaller --noconfirm --clean BeadPixelStudio.spec
```

### 生成安装程序

当前项目没有绑定某个安装器。验证 `dist` 版本稳定后，可以使用 Inno Setup 或 WiX 把整个 `dist\BeadPixelStudio` 目录制作成 `BeadPixelStudio-Setup-x64.exe`。安装器应注册 `.beadproj` 和 `.beadpalette` 文件关联，并创建开始菜单快捷方式。

## 已知限制

- 这是可运行的 MVP，不是已经完成全部商业化细节的最终产品；
- 当前截图取色依赖用户给出行列数，不包含复杂的自动矩形检测；
- 多张滚动截图自动拼接尚未实现；
- K-Means 在 RGB 空间聚类，最终图片映射使用 Lab；
- PDF 目前把作品和材料统计输出到单页 A4 横向页面，大型作品还没有自动分页；
- 更换色盘时会清空现有图案，以避免旧颜色索引错误映射；
- 尚未实现多图层、选区移动、库存约束、云分享和多人协作；
- 正式分发前需要处理代码签名、崩溃日志、自动升级和依赖许可证声明。

## 后续推荐开发顺序

1. 截图色块的自动矩形检测；
2. 多张滚动截图重叠合并；
3. 色盘编辑器中的拖放排序、合并和别名；
4. 活动色盘到 MARD 色盘的显式映射表；
5. 选区、复制粘贴、旋转和镜像；
6. 多底板分区和制作进度；
7. 大图案 PDF 分页；
8. 安装器、自动更新和 Windows 代码签名。

## 许可证说明

项目自身采用 MIT License。PySide6、Qt、NumPy、Pillow、OpenCV 和 PyInstaller 具有各自许可证。若用于闭源商业发布，需要单独核对并履行 Qt/PySide6 等依赖的许可证义务。
