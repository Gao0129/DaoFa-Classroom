# DaoFa-Classroom · 道法课堂

Windows 教师课堂工具，支持随机点名、抽题、积分记录和悬浮倒计时。面向教师的本地单机应用，采用 MIT 许可证。

**2.2.0-dev 源码预览**。这是重新实现后台的开发版，尚未签名，也没有提供经过审核的 Windows 发行包。请先用虚构名单测试，不要覆盖原有教学目录。与早期桌面版本的数据迁移尚未验证。

## 浏览器快速试用

直接在浏览器中以文件方式打开 index.html。在「名单与设置」中添加班级和虚拟学生，然后体验抽人、积分和页面倒计时。浏览器模式使用本地存储，无法调用桌面悬浮窗或本机 Excel 接口。

## Windows 源码运行

建议使用 Windows 10/11、64 位 Python 3.12（含 Tk）和独立虚拟环境。解压到可写、路径较短的空文件夹。在项目目录使用 PowerShell 运行下列命令。

~~~powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe make_bell.py
.\.venv\Scripts\python.exe main.py
~~~

程序在本机 127.0.0.1:8741 提供页面，默认用 Edge 或系统浏览器打开。运行时只开一个窗口。启动后显示当前时间，点数字设置倒计时，计时页可试听。点击「退出程序」结束后台。关闭页面后约 6 秒退出。若浏览器异常退出导致后台没有收到关闭通知，可重新打开本机页面后点退出。

## 名单、题库和数据

将工作簿放在 main.py 或生成的程序旁边。使用第一个工作表，文件名及表头如下。

| 文件 | 首行 | 示例 |
|---|---|---|
| 学生名单.xlsx | 班级、姓名、积分（可选） | A班、示例甲、0 |
| 题库.xlsx | 题目、答案、所属课 | 示例问题、示例答案、第1课 |

也支持学生名单子目录下的 xlsx 文件。每个文件应有姓名列，缺班级列时以文件名推断。按班级和姓名识别，同班同名会合并，请提前区分。自动同步只增加学生，不因缺行删除原有学生或覆盖已有积分。变更前保留最近五份名单同步备份。退出前确认待保存归零并备份 data 目录。

## 测试与构建

在装好依赖的环境中执行下列命令。网页测试需要 Node.js 22。最后一项仅在 Windows 下执行，使用临时目录和虚构名单，会短暂打开时钟窗口。

~~~powershell
python -m unittest -v
node test.cjs
python build.py
python -c "from test_classroom import desktop_smoke; desktop_smoke()"
~~~

构建脚本从本仓库源码生成铃声和 dist/DaoFaClassroom 目录，无需早期程序。使用时保留整个输出目录。主要依赖为 Python、Tk、openpyxl、et_xmlfile、PyInstaller。发布二进制前需复核实际打包依赖及许可证，完成学校环境的功能与隐私测试。

## Code signing policy

本项目尚未获公益签名批准，没有已签名发行版。计划申请 [SignPath Foundation](https://signpath.org/terms) 的开源项目服务。仅在获批后适用以下声明：

Free code signing provided by [SignPath.io](https://signpath.io/), certificate by [SignPath Foundation](https://signpath.org/).

- 维护、代码审查及拟任发布审批人：[Gao0129](https://github.com/Gao0129)。外部贡献须经维护者审查。
- 签名限本项目可追溯的自动构建产物。签名前必须完成多因素认证、来源校验和人工发布审批。
- [隐私与安全说明](SECURITY.md)。本项目不提供其他软件的签名服务。
