"""Native Windows entry point. All database work is performed outside the UI thread."""
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import pymysql
from academic import PEOPLE, Problem, run

# 单文件程序刚解包时，Windows 可能短暂占用 Qt 的 DLL。
# CPython 的 DLL 导入错误有时只包含系统错误文本，不带 winerror。
for attempt in range(9):
    try:
        from PySide6.QtCore import QEventLoop,QSettings,QSize,Qt,QTimer
        from PySide6.QtGui import QIcon
        from PySide6.QtWidgets import QApplication,QCheckBox,QLineEdit,QMainWindow,QToolButton
        from native_ui import (ASSETS,BAD,GOOD,GREY,INK,LINE,PAGE,PURPLE,SIDE,WAIT,Campus,box,button,dress,icon,label,logo,motto,
                               panel,password_box,title)
        from dialogs import Busy,EntryForm,Notice,details
        from motion import Reveal,shoot
        break
    except (ImportError, OSError) as exc:
        if sys.platform != "win32" or attempt == 8:
            raise
        import ctypes
        if getattr(exc, "winerror", None) != 32 and ctypes.FormatError(32).strip() not in str(exc):
            raise
        time.sleep(min(0.15 * 2**attempt, 1.0))

from workspace import Workspace

TITLE="学业过程管理系统"
ERRORS={
    1045:"MySQL 用户名或密码错误，请重新设置数据库连接。",
    1049:"没有找到 academic_process_v2，请核对连接端口。",
    1044:"当前 MySQL 账号无权访问此数据库。",
    1062:"记录重复，请检查编号、用户名或是否已经提交。",
    1146:"缺少数据表或视图，请确认使用本系统的数据库。",
    1054:"数据库结构与程序版本不符，请先执行 docs 中的「升级-教学班改用班级编号.sql」。",
    1451:"记录仍被其他数据引用，无法删除。",
    1452:"关联记录不存在，请核对所选编号。",
    1406:"内容过长，请缩短后重试。",
    1264:"数值超出允许范围。",
    1292:"日期或数字格式不正确。",
    3819:"不符合数据库约束，请检查日期顺序、数值范围和关联状态。",
    1205:"记录正被其他操作占用，请稍后重试。",
    1213:"更新冲突，请刷新后重试。",
    2003:"连接不到本机 MySQL，请检查服务和端口。",
    2013:"数据库连接中断，请检查服务后重试。"
}
SETUP={1044,1045,1049,1054,1146,2003,2013}   # 需要到数据库设置中处理的错误


def inspect_database(config):
    with pymysql.connect(**config,connect_timeout=5,read_timeout=8) as db:
        with db.cursor() as c:
            for table in ["用户账号","行政班人数视图","选课详情视图","成绩修改详情视图"]:
                c.execute(f"SELECT * FROM {table} LIMIT 0")
            c.execute("SELECT 班级编号 FROM 教学班 LIMIT 0")


def tint_caption(window):
    """系统标题栏用导航栏的浅色。Windows 10 不支持时保持默认颜色。"""
    if sys.platform!="win32" or sys.getwindowsversion().build<22000:
        return
    import ctypes
    handle=ctypes.c_void_p(int(window.winId()))
    for attribute,color in ((35,SIDE),(36,INK),(34,LINE)):   # 背景、文字、边框，颜色按蓝绿红排列
        value=ctypes.c_int(int(color[5:7]+color[3:5]+color[1:3],16))
        ctypes.windll.dwmapi.DwmSetWindowAttribute(handle,attribute,ctypes.byref(value),4)


class Desktop(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(TITLE)
        self.setWindowIcon(QIcon(str(ASSETS/"school.ico")))
        self.setMinimumSize(900,600)
        available=self.screen().availableGeometry()
        self.resize(min(1240,available.width()-30),min(820,available.height()-50))
        self.pool=ThreadPoolExecutor(max_workers=1)
        self.settings=QSettings("TiangongLab","AcademicDesktop")
        self.config=self.auth=None
        self.busy=False
        self.role="学生"
        self.notice=None    # 顶部提醒条
        self.opened=False
        if "DB_PASSWORD" in os.environ:
            self.config=dict(host="127.0.0.1",port=int(os.getenv("DB_PORT","3306")),
                             user=os.getenv("DB_USER","root"),password=os.environ["DB_PASSWORD"],
                             charset="utf8mb4",database="academic_process_v2")
        tint_caption(self)
        self.show_login()

    def showEvent(self,event):
        super().showEvent(event)
        if not self.opened:
            self.opened=True
            self.arrive()

    def closeEvent(self,event):
        if self.busy:
            event.ignore()
        else:
            event.accept()

    def shutdown(self):
        self.pool.shutdown(wait=True)

    def wait(self,fn,caption="正在读取数据…",quiet=False):
        """在后台线程执行 fn 并等待结果，期间界面照常刷新。quiet 时不显示加载遮罩。"""
        if self.busy:
            raise Problem("上一项操作正在处理中")
        self.busy=True
        progress=None if quiet else Busy(QApplication.activeModalWidget() or self,caption)
        loop=QEventLoop()
        timer=QTimer(self)
        job=self.pool.submit(fn)
        timer.timeout.connect(lambda:loop.quit() if job.done() else None)
        timer.start(20)
        try:
            loop.exec()
            return job.result()
        except pymysql.Error as exc:
            code=exc.args[0]
            problem=Problem(exc.args[1] if code==1644 else ERRORS.get(code,f"数据库操作失败（{code}）"))
            problem.setup=code in SETUP
            raise problem from exc
        except (OSError,RuntimeError) as exc:
            raise Problem(str(exc)) from exc
        finally:
            self.busy=False
            timer.stop()
            timer.deleteLater()
            if progress:
                progress.end()

    def db(self,action,body=None,quiet=False):
        cfg,auth=self.config,self.auth
        try:
            return self.wait(lambda:run(cfg,action,body or {},auth),
                             "正在保存…" if action not in ("data","login") else "正在加载…",quiet)
        except Problem as e:
            if e.status==401 and auth:
                QTimer.singleShot(0,lambda:self.show_login("登录已失效，请重新登录"))
            raise

    # ---- 登录页 ----
    def show_login(self,text="",tone=WAIT):
        """打开登录页。text 为随后在顶部显示的提醒。"""
        old=shoot(self) if self.isVisible() else None
        Notice.clear(self,False)
        self.auth=None
        self.setWindowTitle(TITLE)
        bg=self.campus=Campus()
        layout=box(bg,pad=(38,20,38,16),gap=8)
        header=box(horizontal=True,gap=18)
        layout.addLayout(header)
        header.addWidget(logo())
        header.addWidget(title(TITLE,20,"white"))
        header.addStretch()
        header.addWidget(button("数据库设置",self.configure,"glass","db"))
        header.addWidget(button("登录帮助",self.help,"glass","help"))
        layout.addStretch(2)
        card=bg.card=panel("card")
        card.under=bg.shadow
        card.setProperty("edge",60)
        card.setFixedWidth(440)
        layout.addWidget(card,0,Qt.AlignHCenter)
        compact=self.height()<725
        body=box(card,pad=(38,22 if compact else 34,38,24 if compact else 36),gap=10 if compact else 14)
        head=title("欢迎登录",28)
        head.setAlignment(Qt.AlignCenter)
        body.addWidget(head)
        body.addSpacing(2 if compact else 8)
        roles=box(horizontal=True,gap=10)
        body.addLayout(roles)
        self.tiles={}
        for r in PEOPLE:
            tile=QToolButton()
            tile.setObjectName("tile")
            tile.setText(r)
            tile.setCheckable(True)
            tile.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            tile.setIconSize(QSize(26,26))
            tile.setFixedSize(83,70 if compact else 78)
            tile.setCursor(Qt.PointingHandCursor)
            tile.clicked.connect(lambda checked=False,role=r:self.choose(role))
            roles.addWidget(tile)
            self.tiles[r]=tile
        self.username=QLineEdit()
        self.username.setMaxLength(50)
        self.secret=password_box()
        self.secret.setPlaceholderText("请输入密码")
        for field,name in [(self.username,"user"),(self.secret,"lock")]:
            field.setFixedHeight(46)
            field.addAction(icon(name),QLineEdit.LeadingPosition)
            field.textEdited.connect(self.calm)
            body.addWidget(field)
        self.username.returnPressed.connect(self.secret.setFocus)
        self.secret.returnPressed.connect(self.login)
        line=box(horizontal=True)
        body.addLayout(line)
        self.remember=QCheckBox("记住账号")
        line.addWidget(self.remember)
        line.addStretch()
        self.apply_button=button("申请注册",self.register,"link")
        keep=self.apply_button.sizePolicy()
        keep.setRetainSizeWhenHidden(True)   # 管理员不能注册，隐藏时仍占位，四种身份的卡片一样大
        self.apply_button.setSizePolicy(keep)
        line.addWidget(self.apply_button)
        self.submit=button("登录",self.login,"big")
        body.addWidget(self.submit)
        layout.addStretch(3)
        layout.addWidget(motto(18))
        layout.addWidget(label("天津工业大学（始于 1912）",12,"#e6dfe8",False,True))
        self.setCentralWidget(bg)
        self.choose(self.role)
        self.greet=(text,tone) if text else None
        if self.isVisible():
            self.arrive(old)

    def arrive(self,old=None):
        """登录页入场。背景先完整显示，画到屏幕后卡片和文字再依次浮现。"""
        bg=self.campus
        bg.setGeometry(self.rect())
        bg.layout().activate()
        photo=bg.scene()
        cover=Reveal(self,old or photo)
        def ready():
            if self.centralWidget() is not bg:
                return
            if self.greet:
                self.tell(*self.greet)
            elif not self.config:
                self.need_setup()
        def begin():
            if self.centralWidget() is bg:
                bg.setGeometry(self.rect())
                cover.begin(bg,PAGE,ready,base=photo)
            else:
                cover.finish()
        if old:
            begin()
        else:   # 首次打开时，等系统的窗口动画基本结束再开始
            cover.wake=lambda:QTimer.singleShot(110,cover,begin)
            QTimer.singleShot(900,cover,lambda:cover.new is None and begin())   # 窗口被遮住而没有绘制时也要继续

    def tell(self,text,tone=BAD,action=None):
        Notice(self,text,tone,action)

    def need_setup(self):
        self.tell("还没有连接数据库",WAIT,("去设置",self.configure))

    def mark(self,*fields):
        """标出有问题的输入框，并把光标放到第一个。"""
        for w in (self.username,self.secret):
            bad=w in fields
            if bool(w.property("bad"))!=bad:
                w.setProperty("bad",bad)
                w.style().unpolish(w)
                w.style().polish(w)
        if fields:
            fields[0].setFocus()
            fields[0].selectAll()

    def calm(self):
        """重新输入后收起错误提醒。"""
        if self.username.property("bad") or self.secret.property("bad"):
            self.mark()
            Notice.clear(self)

    def choose(self,role):
        self.role=role
        for name,tile in self.tiles.items():
            tile.setChecked(name==role)
            tile.setIcon(icon(name,PURPLE if role==name else GREY,26))
        self.apply_button.setVisible(role!="管理员")
        self.secret.clear()
        saved=self.settings.value("account/"+role,"")
        self.remember.setChecked(bool(saved))
        self.username.setText(saved)
        self.username.setPlaceholderText("请输入"+("学号" if role=="学生" else "工号")+"或用户名")
        self.mark()
        self.username.setFocus()

    def configure(self):
        dialog=EntryForm(self,"数据库设置","","测试并连接")
        dialog.add("端口",self.settings.value("port","3306"))
        dialog.add("数据库用户",self.settings.value("dbuser","root"))
        dialog.add("数据库密码",optional=True)
        def connect(vals):
            port=vals["端口"].strip()
            if not port.isascii() or not port.isdecimal() or len(port)>5 or not 0<int(port)<65536:
                raise Problem("端口必须在 1 至 65535 之间")
            cfg=dict(host="127.0.0.1",port=int(port),user=vals["数据库用户"].strip(),
                     password=vals["数据库密码"],database="academic_process_v2",charset="utf8mb4")
            self.wait(lambda:inspect_database(cfg),"正在测试数据库连接…")
            self.settings.setValue("port",port)
            self.settings.setValue("dbuser",cfg["user"])
            self.config=cfg
        if not dialog.run(connect):
            return False
        self.tell("数据库已连接",GOOD)
        return True

    def help(self):
        details(self,"帮助","登录帮助",[],[("首次使用",["点击右上角「数据库设置」，填写本机 MySQL 的端口、用户和密码。"]),
            ("新用户",["点击「申请注册」。管理员审核通过后才能登录。"]),("忘记密码",["请联系管理员重置。"])])

    def login(self):
        if self.busy:
            return
        if not self.config:
            self.need_setup()
            return
        empty=[w for w in (self.username,self.secret) if not w.text().strip()]
        if empty:
            self.mark(*empty)
            self.tell("请填写"+("账号和密码" if len(empty)==2 else "账号" if empty[0] is self.username else "密码"))
            return
        slow=QTimer(self)
        slow.setSingleShot(True)
        slow.timeout.connect(lambda:self.submit.setText("登录中…"))
        slow.start(120)
        try:
            self.auth=self.db("login",{"角色":self.role,"用户名":self.username.text(),"密码":self.secret.text()},True)
            data=self.db("data",quiet=True)
        except Problem as e:
            self.auth=None
            slow.stop()
            self.submit.setText("登录")
            if getattr(e,"setup",False):
                self.mark()
                self.tell(str(e),BAD,("去设置",self.configure))
            else:
                self.mark(self.username if e.status==403 else self.secret)
                self.tell(str(e))
            return
        slow.stop()
        self.settings.setValue("account/"+self.role,self.username.text() if self.remember.isChecked() else "")
        old=shoot(self)
        Notice.clear(self,False)
        self.secret.clear()
        self.setWindowTitle(f"{TITLE}（{self.role}）")
        work=Workspace(self,data)
        self.setCentralWidget(work)
        cover=Reveal(self,old)
        work.setGeometry(self.rect())
        work.settle()
        cover.begin(work,PAGE)

    def log_out(self):
        self.show_login()

    def register(self):
        if not self.config:
            self.need_setup()
            return
        dlg=EntryForm(self,f"申请注册（{self.role}）","提交后需等待管理员审核。","提交申请")
        dlg.add("用户名",self.username.text())
        dlg.add("密码")
        dlg.add("确认密码")
        if dlg.run(lambda d:self.db("register",dict(d,角色=self.role))):
            self.tell("申请已提交，请等待管理员审核",GOOD)


def main():
    app=QApplication(sys.argv)
    dress(app)
    sys.setswitchinterval(.001)   # 后台读取数据时，让界面更快拿回执行权
    app.setApplicationName(TITLE)
    window=Desktop()
    try:
        window.show()
        return app.exec()
    finally:
        window.shutdown()


if __name__=="__main__":
    sys.exit(main())
