"""系统内的弹窗、提醒条和加载遮罩，代替 Windows 原生窗口。"""
from pathlib import Path
import re

from PySide6.QtCore import QDate,QDateTime,QEvent,QLocale,QPoint,QRectF,QStandardPaths,Qt,QTimer
from PySide6.QtGui import QColor,QPainter,QPen
from PySide6.QtWidgets import (QComboBox,QDateEdit,QDateTimeEdit,QDialog,QFileDialog,QFrame,QGridLayout,QLineEdit,
                               QScrollArea,QSizePolicy,QTextEdit,QWidget)

from academic import OPTIONAL,Problem
from motion import run,shoot
from native_ui import (BAD,GOOD,GREY,INK,PURPLE,SOFT,TEXT,WAIT,Badge,Elided,Press,box,button,cast,combo,icon,label,
                       password_box,panel,title)


class Fitted(QScrollArea):
    """高度跟随内容，放不下时才滚动。"""
    def __init__(self,content):
        super().__init__()
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Preferred)
        self.setMinimumHeight(70)
        self.setWidget(content)
        content.setAutoFillBackground(False)

    def wanted(self,width):
        layout=self.widget().layout()
        return layout.heightForWidth(width) if layout.hasHeightForWidth() else self.widget().sizeHint().height()


class Veil(QWidget):
    """弹窗后面的暗色遮罩。盖在主窗口上，只画一张截图，变暗时不必重画下面的页面。"""
    def __init__(self,host):
        super().__init__(host)
        self.setAttribute(Qt.WA_NoSystemBackground)
        self.inside=isinstance(host,Sheet)   # 弹窗上再开弹窗时，只压暗下面那张卡片
        self.view=None if self.inside else shoot(host)
        self.setAttribute(Qt.WA_OpaquePaintEvent,not self.inside)
        self.setGeometry(host.card.geometry() if self.inside else host.rect())
        self.depth=0.0
        self.show()
        self.raise_()

    def sink(self,depth):
        self.depth=depth
        self.update()

    def paintEvent(self,event):
        p=QPainter(self)
        shade=QColor(28,20,32,round(104*self.depth))
        if self.view:
            if self.view.deviceIndependentSize().toSize()!=self.size():   # 主窗口大小变了，截图作废
                p.fillRect(self.rect(),QColor("#e9e8ec"))
            else:
                p.drawPixmap(0,0,self.view)
            p.fillRect(self.rect(),shade)
        else:
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(Qt.NoPen)
            p.setBrush(shade)
            p.drawRoundedRect(QRectF(self.rect()),18,18)


class Sheet(QDialog):
    """居中的卡片弹窗，主窗口随之变暗。仍是模态对话框，exec()、Esc 和回车照常可用。
    窗口只有卡片大小，动画时不必刷新整个屏幕。"""
    EDGE=44   # 卡片四周留给阴影的宽度

    def __init__(self,parent,width=490):
        host=parent.window()
        super().__init__(host,Qt.Dialog|Qt.FramelessWindowHint|Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.host,self.wide=host,width
        self.closing=False
        self.scroll=self.veil=None
        self.spot=QPoint()
        self.card=panel("sheet")
        self.card.setParent(self)
        self.inner=box(self.card,pad=(28,26,28,24),gap=14)
        host.installEventFilter(self)

    def act(self,text,fn,kind="",default=False):
        w=button(text,fn,kind)
        w.setAutoDefault(False)
        w.setDefault(default)
        return w

    def eventFilter(self,watched,event):
        if watched is self.host and self.isVisible() and event.type() in (QEvent.Move,QEvent.Resize):
            if self.veil and not self.veil.inside:
                self.veil.setGeometry(self.host.rect())
            self.fit()
        return False

    def measure(self,width):
        self.inner.activate()
        return self.inner.totalHeightForWidth(width) if self.inner.hasHeightForWidth() else self.inner.totalSizeHint().height()

    def fit(self):
        """在主窗口上居中。内容太高时只压缩可滚动的部分。"""
        root=self.host
        while isinstance(root,Sheet):
            root=root.host
        room=root.geometry()
        width=min(self.wide,room.width()-40)
        if self.scroll:
            margins=self.inner.contentsMargins()
            full=max(70,self.scroll.wanted(width-margins.left()-margins.right()))
            self.scroll.setFixedHeight(full)
        tall=self.measure(width)
        if self.scroll and tall>room.height()-40:
            self.scroll.setFixedHeight(max(70,full-(tall-room.height()+40)))
            tall=self.measure(width)
        edge=self.EDGE
        self.card.setGeometry(edge,edge,width,tall)
        self.resize(width+2*edge,tall+2*edge)
        self.spot=QPoint(room.x()+(room.width()-width)//2-edge,room.y()+max(20,(room.height()-tall)//2)-edge)
        self.move(self.spot)
        self.update()

    def showEvent(self,event):
        self.veil=Veil(self.host)
        self.fit()
        self.setWindowOpacity(0)
        super().showEvent(event)
        run(self,210,self.appear)

    def appear(self,t):
        if not self.closing:
            self.setWindowOpacity(t)
            self.move(self.spot+QPoint(0,round(18*(1-t))))
            self.veil.sink(t)

    def lift_veil(self):
        if self.veil:
            self.veil.hide()
            self.veil.deleteLater()
            self.veil=None

    def done(self,result):
        if self.closing:
            return
        self.closing=True
        self.host.removeEventFilter(self)
        def fade(t):
            self.setWindowOpacity(t)
            if self.veil:
                self.veil.sink(t)
        def close():
            self.lift_veil()
            QDialog.done(self,result)
        run(self,120,fade,close,start=self.windowOpacity(),end=0)

    def ask(self):
        """打开并等待关闭，返回是否确认。"""
        result=self.exec()==QDialog.Accepted
        self.deleteLater()
        return result

    def paintEvent(self,event):
        cast(QPainter(self),self.card.geometry(),0,34,.30,8)


def notice(parent,heading,detail,actions,default,symbol="help",tone=PURPLE):
    """图标、标题、说明和一排按钮。actions 为 (文字, 是否确认, 样式)，default 是回车对应的按钮序号。"""
    sheet=Sheet(parent,430)
    line=box(horizontal=True,gap=16)
    mark=Badge("",14,tone,"#fce9ec" if tone==BAD else SOFT,22)
    mark.setFixedSize(44,44)
    mark.setPixmap(icon(symbol,tone,24).pixmap(24,24))
    line.addWidget(mark,0,Qt.AlignTop)
    words=box(gap=8)
    head=title(heading,19)
    head.setWordWrap(True)
    words.addWidget(head)
    text=label(detail,14,TEXT)
    text.setWordWrap(True)
    words.addWidget(text)
    line.addLayout(words,1)
    sheet.inner.addLayout(line)
    bar=box(horizontal=True,pad=(0,6,0,0))
    bar.addStretch()
    for i,(name,yes,kind) in enumerate(actions):
        bar.addWidget(sheet.act(name,sheet.accept if yes else sheet.reject,kind,i==default))
    sheet.inner.addLayout(bar)
    return sheet.ask()


def confirm(parent,heading,detail,word="确认",danger=False):
    """询问是否继续。危险操作用红色按钮，并把回车留给取消。"""
    actions=[("取消",False,""),(word,True,"warn" if danger else "primary")]
    return notice(parent,heading,detail,actions,0 if danger else 1,"close" if danger else "help",BAD if danger else PURPLE)


class Notice(QFrame):
    """窗口顶部滑下的提醒条。错误为红色，提醒为橙色，成功为绿色。同一时间只有一条。"""
    TONES={BAD:("#fdeef0","#f2bcc6","#8f1d33","alert"),WAIT:("#fff5e3","#efd3a0","#7a4a06","alert"),GOOD:("#e9f7f3","#b4dfd4","#0a5d50","check")}

    def __init__(self,parent,text,tone=BAD,action=None,stay=None):
        """action 为 (按钮文字, 函数)。错误和提醒默认一直保留，成功几秒后消失。"""
        host=parent.window()
        super().__init__(host)
        Notice.clear(host,False)
        host.notice=self
        self.back,self.line,ink,symbol=self.TONES[tone]
        self.setAttribute(Qt.WA_NoSystemBackground)
        self.setAccessibleName(text)
        edge=20   # 四周留给阴影
        stack=box(self,True,pad=(edge+16,edge+10,edge+10,edge+10),gap=12)
        mark=label("")
        mark.setPixmap(icon(symbol,ink,20).pixmap(20,20))
        stack.addWidget(mark)
        words=label(text,15,ink,500)
        words.setMaximumWidth(max(240,host.width()-330))
        words.setWordWrap(words.sizeHint().width()>words.maximumWidth())
        stack.addWidget(words)
        if action:
            stack.addSpacing(4)
            go=Press(action[0],"primary" if tone==WAIT else "warn" if tone==BAD else "soft")
            go.clicked.connect(lambda checked=False:(self.leave(),action[1]()))
            stack.addWidget(go)
        close=Press("","quiet","close")
        close.setAccessibleName("关闭提醒")
        close.clicked.connect(lambda checked=False:self.leave())
        stack.addWidget(close)
        self.adjustSize()
        self.edge,self.leaving=edge,False
        self.hold()
        self.show()
        self.raise_()
        host.installEventFilter(self)
        run(self,280,self.slide)
        if stay is None and tone==GOOD:
            stay=2800
        if stay:
            QTimer.singleShot(stay,self,self.leave)

    @staticmethod
    def clear(host,animate=True):
        """收起现有的提醒条。"""
        old=getattr(host,"notice",None)
        host.notice=None
        if old is not None:
            old.leave(animate)

    def hold(self,t=0.0):
        self.t=t
        rest=14-self.edge
        self.move((self.parentWidget().width()-self.width())//2,round(rest-(self.height()+rest)*(1-t)))

    def slide(self,t):
        self.hold(t)

    def eventFilter(self,watched,event):
        if event.type()==QEvent.Resize:
            self.hold(self.t)
        return False

    def leave(self,animate=True):
        if self.leaving:
            return
        self.leaving=True
        host=self.parentWidget()
        if getattr(host,"notice",None) is self:
            host.notice=None
        if animate:
            run(self,180,lambda t:self.hold(1-t),self.deleteLater,start=1-self.t)
        else:
            self.hide()
            self.deleteLater()

    def paintEvent(self,event):
        p=QPainter(self)
        body=self.rect().adjusted(self.edge,self.edge,-self.edge,-self.edge)
        cast(p,body,0,18,.13,4)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(self.line),1))
        p.setBrush(QColor(self.back))
        p.drawRoundedRect(QRectF(body).adjusted(.5,.5,-.5,-.5),12,12)


class Spinner(QWidget):
    """两段相对旋转的弧线。"""
    def __init__(self):
        super().__init__()
        self.setFixedSize(46,46)
        self.angle=0
        clock=QTimer(self)
        clock.timeout.connect(self.turn)
        clock.start(16)

    def turn(self):
        self.angle=(self.angle+5)%360
        self.update()

    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        for inset,color,way in ((4,PURPLE,-1),(12,"#dcc6d8",1)):
            p.setPen(QPen(QColor(color),3.4,Qt.SolidLine,Qt.RoundCap))
            p.drawArc(QRectF(inset,inset,46-2*inset,46-2*inset),way*self.angle*16,220*16)


class Busy(Sheet):
    """数据库操作期间的遮罩。0.25 秒内完成时不出现，不能手动关闭。"""
    def __init__(self,parent,caption):
        super().__init__(parent,220)
        self.setModal(True)
        self.inner.addWidget(Spinner(),0,Qt.AlignHCenter)
        self.inner.addWidget(label(caption,14,INK,False,True))
        self.delay=QTimer(self)
        self.delay.setSingleShot(True)
        self.delay.timeout.connect(self.show)
        self.delay.start(250)

    def reject(self):
        """忽略 Esc 和关闭请求。"""

    def closeEvent(self,event):
        event.ignore()

    def end(self):
        self.closing=True
        self.delay.stop()
        self.host.removeEventFilter(self)
        self.lift_veil()
        self.hide()
        self.deleteLater()


class EntryForm(Sheet):
    """录入表单。数据库拒绝时保留已填内容并显示原因。"""
    LONG=("课程简介","修改原因","评价内容","角色说明")

    def __init__(self,parent,heading,info="",save="保存"):
        super().__init__(parent)
        self.inputs={}
        self.rows=[]
        self.inner.addWidget(title(heading,21))
        if info:
            hint=label(info,13,GREY)
            hint.setWordWrap(True)
            self.inner.addWidget(hint)
        self.fields=QWidget()
        self.grid=QGridLayout(self.fields)
        self.grid.setContentsMargins(0,2,10,2)
        self.grid.setHorizontalSpacing(18)
        self.grid.setVerticalSpacing(14)
        self.scroll=Fitted(self.fields)
        self.inner.addWidget(self.scroll)
        self.error=label("",13,BAD)
        self.error.setWordWrap(True)
        self.error.hide()
        self.inner.addWidget(self.error)
        bar=box(horizontal=True)
        bar.addStretch()
        bar.addWidget(self.act("取消",self.reject))
        self.submit=self.act(save,self.commit,"primary",True)
        bar.addWidget(self.submit)
        self.inner.addLayout(bar)

    def add(self,k,v=None,choices=None,locked=False,optional=False,caption=None):
        if choices is not None:
            w=combo([(None,"请选择"),*choices],v)
            w.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            w.setMinimumContentsLength(8)
        elif "密码" in k:
            w=password_box()
            if k in ("新密码","确认密码","密码"):
                w.setPlaceholderText("至少 8 位")
        elif k.endswith("时间") or k=="出生日期":
            if k=="出生日期":
                w=QDateEdit(QDate(v) if v else QDate.currentDate().addYears(-18))
                w.setDisplayFormat("yyyy-MM-dd")
            else:
                w=QDateTimeEdit(QDateTime(v) if v else QDateTime.currentDateTime())
                w.setDisplayFormat("yyyy-MM-dd HH:mm:ss")
            w.setCalendarPopup(True)
            w.calendarWidget().setLocale(QLocale(QLocale.Chinese,QLocale.China))
        elif k in self.LONG:
            w=QTextEdit()
            w.setPlainText(str(v or ""))
            w.setFixedHeight(84)
            w.setTabChangesFocus(True)
        else:
            w=QLineEdit("" if v is None else str(v))
        w.setObjectName(k)
        w.setEnabled(not locked)
        optional=optional or k in OPTIONAL
        if optional and isinstance(w,QLineEdit):
            w.setPlaceholderText("选填")
        self.inputs[k]=(w,optional)
        self.rows.append((caption or k,w))
        return w

    def arrange(self):
        """字段多于五个时分两栏，长文本独占一行。"""
        columns=2 if len(self.rows)>5 else 1
        self.wide=640 if columns==2 else 470
        row=column=0
        for name,w in self.rows:
            whole=isinstance(w,QTextEdit) or columns==1
            if whole and column:
                row,column=row+1,0
            cell=QWidget()
            part=box(cell,gap=6)
            part.addWidget(label(name,13,TEXT))
            part.addWidget(w)
            self.grid.addWidget(cell,row,column,1,columns if whole else 1,Qt.AlignTop)
            column+=columns if whole else 1
            if column>=columns:
                row,column=row+1,0
        for i in range(columns):
            self.grid.setColumnStretch(i,1)

    def values(self):
        values={}
        for k,(w,optional) in self.inputs.items():
            if isinstance(w,QComboBox):
                v=w.currentData()
            elif isinstance(w,QDateEdit):
                v=w.date().toString("yyyy-MM-dd")
            elif isinstance(w,QDateTimeEdit):
                v=w.dateTime().toString("yyyy-MM-dd HH:mm:ss")
            elif isinstance(w,QTextEdit):
                v=w.toPlainText()
            else:
                v=w.text()
            if not optional and (v is None or not str(v).strip()):
                w.setFocus()
                raise Problem("请填写"+k)
            values[k]=v
        if "确认密码" in values and values.pop("确认密码")!=values.get("新密码",values.get("密码")):
            raise Problem("两次输入的密码不一致")
        return values

    def complain(self,text):
        self.error.setText(text)
        self.error.setVisible(bool(text))
        self.fit()

    def commit(self):
        if self.closing or not self.submit.isEnabled():
            return
        self.submit.setEnabled(False)
        try:
            self.handler(self.values())
            self.accept()
        except Problem as e:
            self.complain(str(e))
        finally:
            self.submit.setEnabled(True)

    def run(self,handler):
        self.handler=handler
        self.arrange()
        first=next((w for w,_ in self.inputs.values() if w.isEnabled()),None)
        if first:
            first.setFocus()
        return self.ask()


def details(parent,kind,heading,pairs,sections=()):
    """记录详情。pairs 为 (名称, 内容)，两栏排列，过长的独占一行。sections 为 (标题, [文字])。"""
    sheet=Sheet(parent,620)
    head=box(gap=4)
    head.addWidget(label(kind,13,PURPLE,True))
    name=title(heading,23)
    name.setWordWrap(True)
    head.addWidget(name)
    sheet.inner.addLayout(head)
    content=QWidget()
    stack=box(content,pad=(0,2,10,2),gap=16)
    def text(words,size=14,color=INK):
        w=label(words,size,color)
        w.setWordWrap(True)
        w.setTextInteractionFlags(Qt.TextSelectableByMouse)
        return w
    if pairs:
        block=panel("inset")
        grid=QGridLayout(block)
        grid.setContentsMargins(18,16,18,16)
        grid.setHorizontalSpacing(24)
        grid.setVerticalSpacing(14)
        grid.setColumnStretch(0,1)
        grid.setColumnStretch(1,1)
        row=column=0
        for k,v in pairs:
            whole=len(v)>24
            if whole and column:
                row,column=row+1,0
            cell=box(gap=2)
            cell.addWidget(label(k,12,GREY))
            cell.addWidget(text(v))
            grid.addLayout(cell,row,column,1,2 if whole else 1,Qt.AlignTop)
            column+=2 if whole else 1
            if column>1:
                row,column=row+1,0
        stack.addWidget(block)
    for caption,lines in sections:
        part=box(gap=6)
        if caption:
            part.addWidget(title(caption,16))
        for words in lines:
            part.addWidget(text(words))
        stack.addLayout(part)
    stack.addStretch()
    sheet.scroll=Fitted(content)
    sheet.inner.addWidget(sheet.scroll)
    sheet.inner.addWidget(sheet.act("关闭",sheet.accept,"primary",True),0,Qt.AlignRight)
    sheet.ask()


class ExportSheet(Sheet):
    """选择导出文件名和位置。同名文件先确认再覆盖。"""
    folder=None   # 本次运行中上次使用的位置

    def __init__(self,parent,name,count,write):
        """write(路径) 写入文件，失败时抛出 OSError。"""
        super().__init__(parent,500)
        self.write=write
        if ExportSheet.folder is None:
            ExportSheet.folder=Path(QStandardPaths.writableLocation(QStandardPaths.DownloadLocation) or Path.home())
        self.inner.addWidget(title("导出表格",21))
        self.inner.addWidget(label(f"共 {count} 条记录，CSV 格式",13,GREY))
        self.inner.addWidget(label("文件名",13,TEXT))
        self.name=QLineEdit(re.sub(r'[\\/:*?"<>|]',"-",name))
        self.name.selectAll()
        self.inner.addWidget(self.name)
        self.inner.addWidget(label("保存位置",13,TEXT))
        line=box(horizontal=True)
        self.where=Elided(str(ExportSheet.folder),14,INK)
        line.addWidget(self.where,1)
        line.addWidget(self.act("更改位置",self.browse,"soft"))
        self.inner.addLayout(line)
        self.error=label("",13,BAD)
        self.error.setWordWrap(True)
        self.error.hide()
        self.inner.addWidget(self.error)
        bar=box(horizontal=True)
        bar.addStretch()
        bar.addWidget(self.act("取消",self.reject))
        bar.addWidget(self.act("导出",self.commit,"primary",True))
        self.inner.addLayout(bar)

    def browse(self):
        path=QFileDialog.getExistingDirectory(self,"选择保存位置",str(ExportSheet.folder))
        if path:
            ExportSheet.folder=Path(path)
            self.where.setText(path)
            self.where.setToolTip(path)

    def complain(self,text):
        self.error.setText(text)
        self.error.show()
        self.fit()

    def commit(self):
        if self.closing:
            return
        name=self.name.text().strip()
        name=name[:-4] if name.lower().endswith(".csv") else name
        if not name or re.search(r'[\\/:*?"<>|]',name) or name.endswith("."):
            return self.complain('请填写文件名，不能包含 \\ / : * ? " < > |')
        path=ExportSheet.folder/(name+".csv")
        if path.exists() and not confirm(self,"文件已存在",f"{path.name} 已在所选位置，要覆盖它吗？","覆盖",True):
            return
        try:
            self.write(path)
        except PermissionError:
            return self.complain("无法写入。文件可能正被其他程序打开，或所选位置没有写入权限。")
        except FileNotFoundError:
            return self.complain("保存位置不存在，请更改位置。")
        except OSError as e:
            return self.complain(f"无法写入：{e}")
        self.accept()
