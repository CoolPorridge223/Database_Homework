"""公共控件、主题和图表。控件直接绘制，不逐个套样式表，搭建页面更快。"""
from pathlib import Path
import json
import sys
from functools import lru_cache
from time import perf_counter

from PySide6.QtCore import Qt,QSize,QRect,QRectF,QPoint,QPointF,QTimer
from PySide6.QtGui import (QColor,QFont,QFontDatabase,QIcon,QImage,QLinearGradient,QPainter,QPainterPath,
                           QPalette,QPen,QPixmap)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (QComboBox,QFrame,QGridLayout,QHBoxLayout,QLabel,QLineEdit,QListView,QMenu,QPushButton,
                               QScrollArea,QSizePolicy,QStyle,QStyleOptionComboBox,QStylePainter,QToolTip,QVBoxLayout,QWidget)
from motion import Chart,clock,enabled,run

# 源码从项目根目录读取资源，单文件程序从 PyInstaller 解包目录读取。
ROOT=Path(getattr(sys,"_MEIPASS",Path(__file__).resolve().parents[1]))
ASSETS=ROOT/"assets"
PATHS=json.loads((ASSETS/"icons.json").read_text(encoding="utf8"))
# 天工紫，RGB 116,37,106，只用于选中项、主按钮、链接和关键数字。其余为中性灰白，红、绿、橙只表示状态。
PURPLE="#74256a"
DEEP="#571b50"
SOFT="#f5ebf3"
PAGE="#f7f7f9"
SIDE="#fcfcfd"
LINE="#e9e8ee"
INK="#1f1c24"
TEXT="#4b4752"
GREY="#75717d"
GOOD="#0b7a68"
BAD="#c02a45"
WAIT="#a8650a"
MOTTO="严谨  严格  求实  求是"
COLORS=[PURPLE,"#0f8a78","#6a55b8","#b8740f","#c02a45"]
# 教学班对比用的三种颜色，已检验色弱可区分。
SERIES=["#8a2f7e","#0096ad","#c07f1a"]
# 分数段从优秀到及格由深到浅，只有不及格用红色。
BAND_COLORS=[PURPLE,"#94518b","#b583ae","#d6b9d2","#c02a45"]
DAYS="一二三四五六日"
# 英文和数字用 Google Sans，中文用 OPPO Sans。字体文件缺失时用系统字体。
FAMILY=["Google Sans","OPPO Sans 4.0","Microsoft YaHei UI"]
STYLE="""
QToolTip {background:#2b2730;color:white;border:none;padding:7px 10px}
QMenu {background:white;border:1px solid @LINE;border-radius:10px;padding:6px}
QMenu::item {padding:8px 26px 8px 14px;border-radius:7px;color:@INK}
QMenu::item:selected {background:@SOFT;color:@PURPLE}
QCheckBox {spacing:8px;color:@TEXT}
QCheckBox::indicator {width:15px;height:15px;background:white;border:1px solid #cfccd6;border-radius:5px}
QCheckBox::indicator:hover {border-color:@PURPLE}
QCheckBox::indicator:checked {background:@PURPLE;border:1px solid @PURPLE;image:url("@CHECK")}
QToolButton#tile {padding:6px;border:1px solid #dddbe3;border-radius:12px;background:white;color:@TEXT}
QToolButton#tile:hover {border-color:#c9a9c4}
QToolButton#tile:checked {color:@PURPLE;border:1.5px solid @PURPLE;background:@SOFT}
QLineEdit QToolButton {padding:0;border:none;background:transparent}
QLineEdit,QComboBox,QTextEdit,QDateEdit,QDateTimeEdit,QSpinBox {background:white;border:1px solid #dddbe3;border-radius:9px;padding:6px 10px;min-height:22px;color:@INK;selection-background-color:@PURPLE;selection-color:white}
QLineEdit:hover,QComboBox:hover,QTextEdit:hover,QDateEdit:hover,QDateTimeEdit:hover,QSpinBox:hover {border-color:#c4c1cc}
QLineEdit:focus,QComboBox:focus,QTextEdit:focus,QDateEdit:focus,QDateTimeEdit:focus,QSpinBox:focus {border-color:@PURPLE}
QLineEdit[bad="true"] {border-color:@BAD;background:#fff5f6}
QLineEdit:disabled,QComboBox:disabled {color:@GREY;background:#f3f2f5}
QComboBox {padding-right:24px;combobox-popup:0}
QComboBox::drop-down {border:none;width:24px}
QComboBox::down-arrow {image:url("@DOWN");width:14px;height:14px}
QComboBox QAbstractItemView {background:white;border:1px solid @LINE;border-radius:10px;padding:5px;outline:0}
QComboBox QAbstractItemView::item {min-height:34px;padding:0 10px;border-radius:7px;color:@INK}
QComboBox QAbstractItemView::item:hover {background:#f6f5f8}
QComboBox QAbstractItemView::item:selected {background:@SOFT;color:@PURPLE}
QSpinBox {padding-right:26px}
QSpinBox::up-button,QSpinBox::down-button {border:none;background:transparent;width:22px}
QSpinBox::up-arrow {image:url("@UP");width:11px;height:11px}
QSpinBox::down-arrow {image:url("@DOWN");width:11px;height:11px}
QCalendarWidget QWidget#qt_calendar_navigationbar {background:@PURPLE}
QCalendarWidget QToolButton {color:white;background:transparent;border:none;padding:6px 10px}
QCalendarWidget QAbstractItemView {background:white;selection-background-color:@PURPLE;selection-color:white;outline:0}
QScrollArea {background:transparent;border:none}
QScrollBar:vertical {width:8px;background:transparent}
QScrollBar:horizontal {height:8px;background:transparent}
QScrollBar::handle {background:#d3d0da;border-radius:4px;min-height:28px;min-width:28px}
QScrollBar::handle:hover {background:#b9b5c3}
QScrollBar::add-line,QScrollBar::sub-line,QScrollBar::add-page,QScrollBar::sub-page {width:0;height:0;background:transparent}
"""
for _name,_value in dict(PURPLE=PURPLE,SOFT=SOFT,LINE=LINE,INK=INK,TEXT=TEXT,GREY=GREY,BAD=BAD,CHECK=(ASSETS/"check-white.svg").as_posix(),
                         DOWN=(ASSETS/"chevron.svg").as_posix(),UP=(ASSETS/"chevron-up.svg").as_posix()).items():
    STYLE=STYLE.replace("@"+_name,_value)


def dress(app):
    """给整个程序装上字体、配色和样式。"""
    for name in ("GoogleSans.ttf","OPPOSans.ttf"):
        if (ASSETS/"fonts"/name).exists():
            QFontDatabase.addApplicationFont(str(ASSETS/"fonts"/name))
    app.setStyle("Fusion")
    app.setFont(font())
    look=app.palette()
    for role,color in ((QPalette.Window,PAGE),(QPalette.Base,"white"),(QPalette.Button,"white"),(QPalette.WindowText,INK),(QPalette.Text,INK),
                       (QPalette.ButtonText,INK),(QPalette.Highlight,PURPLE),(QPalette.HighlightedText,"white"),(QPalette.PlaceholderText,"#a19ca9"),
                       (QPalette.ToolTipBase,"#2b2730"),(QPalette.ToolTipText,"white")):
        look.setColor(role,QColor(color))
    app.setPalette(look)
    app.setStyleSheet(STYLE)


@lru_cache(maxsize=64)
def font(size=14,bold=False,digits=False):
    """界面字体。bold 可为布尔值或具体字重，digits 让数字等宽，便于上下对齐。"""
    f=QFont(FAMILY)
    f.setPixelSize(size)
    weight=400 if not bold else 700 if bold is True and size>=17 else 600 if bold is True else bold
    f.setWeight(QFont.Weight(weight))
    if weight==600:   # 两款字体的半粗体名称不一致，直接指定粗细才能对齐
        f.setVariableAxis(QFont.Tag("wght"),600)
    f.setHintingPreference(QFont.PreferNoHinting)
    if digits:
        f.setFeature(QFont.Tag("tnum"),1)
    return f


def blend(a,b,t):
    """两种颜色之间的过渡色。"""
    a,b=QColor(a),QColor(b)
    if t<=0 or t>=1:
        return a if t<=0 else b
    return QColor.fromRgbF(*(x+(y-x)*t for x,y in zip(a.getRgbF(),b.getRgbF())))


def box(parent=None,horizontal=False,pad=0,gap=10):
    layout=(QHBoxLayout if horizontal else QVBoxLayout)(parent)
    layout.setContentsMargins(*((pad,)*4 if isinstance(pad,int) else pad))
    layout.setSpacing(gap)
    return layout


# 各种底面的 (底色, 边框, 圆角)
SURFACES={"panel":("#ffffff","#ebeaf0",14),"sheet":("#ffffff",None,18),"card":("#ffffff",None,20),"inset":(PAGE,None,10),
          "listhead":(PAGE,None,8),"divider":(LINE,None,0),"blank":("#fafafb",None,10),"tag":(SOFT,None,11)}


class Surface(QFrame):
    """一块圆角底面。"""
    def __init__(self,name="panel",back=None,radius=None):
        super().__init__()
        self.setObjectName(name)
        color,line,corner=SURFACES[name]
        self.back,self.line,self.corner=QColor(back or color),line,corner if radius is None else radius

    def paintEvent(self,event):
        p=QPainter(self)
        if not self.corner:
            p.fillRect(self.rect(),self.back)
            return
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(self.line),1) if self.line else Qt.NoPen)
        p.setBrush(self.back)
        p.drawRoundedRect(QRectF(self.rect()).adjusted(.5,.5,-.5,-.5) if self.line else QRectF(self.rect()),self.corner,self.corner)


def panel(name="panel"):
    return Surface(name)


@lru_cache(maxsize=64)
def tint(color):
    look=QPalette()
    look.setColor(QPalette.WindowText,QColor(color))
    return look


def label(text,size=14,color=INK,bold=False,center=False,digits=False):
    w=QLabel(str(text))
    w.setTextFormat(Qt.PlainText)
    w.setFont(font(size,bold,digits))
    w.setPalette(tint(color))
    if center:
        w.setAlignment(Qt.AlignCenter)
    return w


def title(text,size=18,color=INK):
    """标题。页面标题 26，区块标题 17，卡片标题 16。"""
    return label(text,size,color,True)


def figure(text,size=30,color=INK):
    """关键数字。"""
    return label(text,size,color,True,digits=True)


class Badge(QLabel):
    """带圆角底色的文字或图标：头像、课程首字、状态标签和图例色块都用它。"""
    def __init__(self,text="",size=14,color=INK,back=SOFT,radius=10,bold=True,pad=(0,0)):
        super().__init__(str(text))
        self.back,self.radius=QColor(back),radius
        self.setTextFormat(Qt.PlainText)
        self.setFont(font(size,bold))
        self.setPalette(tint(color))
        self.setAlignment(Qt.AlignCenter)
        self.setContentsMargins(pad[0],pad[1],pad[0],pad[1])

    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(self.back)
        p.drawRoundedRect(QRectF(self.rect()),self.radius,self.radius)
        p.end()
        super().paintEvent(event)


def dot(color,size=10):
    """图例色块。"""
    w=Badge("",12,color,color,3)
    w.setFixedSize(size,size)
    return w


def pill(text,tone=GREY):
    """状态标签，底色为同色系浅色。"""
    w=Badge(text,12,tone,{GOOD:"#e3f3ef",BAD:"#fce9ec",WAIT:"#fbf0dc",PURPLE:SOFT}.get(tone,"#f0eff3"),11,500,(10,3))
    w.setSizePolicy(QSizePolicy.Maximum,QSizePolicy.Fixed)
    return w


def join(*parts):
    """并列信息用斜杠分隔，空值跳过。补充说明请直接写在括号里。"""
    return " / ".join(str(x) for x in parts if x not in (None,""))


@lru_cache(maxsize=128)
def icon(name,color=GREY,size=20):
    raw=(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path fill="none" '
        f'stroke="{color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" '
        f'd="{PATHS[name]}"/></svg>').encode()
    pix=QPixmap(size*2,size*2)
    pix.fill(Qt.transparent)
    painter=QPainter(pix)
    QSvgRenderer(raw).render(painter)
    painter.end()
    pix.setDevicePixelRatio(2)
    return QIcon(pix)


@lru_cache(maxsize=128)
def glyph(name,color):
    """18 像素图标，供按钮直接绘制。"""
    return icon(name,color,18).pixmap(18,18)


@lru_cache(maxsize=16)
def artwork(name,height,color=""):
    """按目标高度缩放校徽图片，两倍像素保证高分屏清晰。color 给白色透明图重新着色。"""
    pix=QPixmap(str(ASSETS/name)).scaledToHeight(height*2,Qt.SmoothTransformation)
    if color:
        p=QPainter(pix)
        p.setCompositionMode(QPainter.CompositionMode_SourceIn)
        p.fillRect(pix.rect(),QColor(color))
        p.end()
    pix.setDevicePixelRatio(2)
    return pix


def logo(compact=False):
    """校徽与书法校名。compact 为导航栏用的紫色版，否则为照片背景上的白色版。"""
    pic=QLabel()
    pic.setPixmap(artwork("logo-white.png",42 if compact else 60,PURPLE if compact else ""))
    pic.setAccessibleName("天津工业大学")
    return pic


# 按钮外观：左右边距、高度、圆角、字号、字重，以及 (静止, 悬停, 按下) 底色、(静止, 悬停) 文字色和边框色。
CLEAR="#00ffffff"
LOOKS={
    "":(15,36,9,14,500,("#ffffff","#faf8fa","#f1eef2"),(TEXT,PURPLE),("#dddbe3","#cdb0c9")),
    "primary":(17,36,9,14,600,(PURPLE,"#85307a",DEEP),("#ffffff","#ffffff"),None),
    "big":(20,48,11,16,600,(PURPLE,"#85307a",DEEP),("#ffffff","#ffffff"),None),
    "warn":(17,36,9,14,600,(BAD,"#cf3a55","#a3213a"),("#ffffff","#ffffff"),None),
    "danger":(15,36,9,14,500,("#ffffff","#fff4f6","#fce4e8"),(BAD,BAD),("#f3ccd3","#e59aa7")),
    "soft":(14,34,9,14,500,(SOFT,"#eddbe9","#e3cade"),(PURPLE,DEEP),None),
    "link":(4,28,6,14,500,(CLEAR,CLEAR,CLEAR),(PURPLE,"#a0438f"),None),
    "round":(8,34,17,14,500,("#ffffff","#faf8fa","#f1eef2"),(TEXT,PURPLE),("#dddbe3","#cdb0c9")),
    "chip":(14,32,16,14,500,("#ffffff","#faf8fa","#f1eef2"),(TEXT,PURPLE),("#dddbe3","#cdb0c9")),
    "chipOn":(14,32,16,14,500,(PURPLE,PURPLE,DEEP),("#ffffff","#ffffff"),None),
    "tab":(4,42,0,15,500,(CLEAR,CLEAR,CLEAR),(GREY,INK),None),
    "activeTab":(4,42,0,15,600,(CLEAR,CLEAR,CLEAR),(PURPLE,PURPLE),None),
    "nav":(14,42,10,15,500,("#00efeef3","#efeef3","#e6e4eb"),(TEXT,INK),None),
    "glass":(15,38,10,14,500,("#66201a26","#99201a26","#b3201a26"),("#ffffff","#ffffff"),("#59ffffff","#8cffffff")),
    "quiet":(5,28,8,14,500,(CLEAR,"#14201a26","#24201a26"),(TEXT,INK),None),
    "tagRemove":(3,20,6,15,400,(CLEAR,CLEAR,CLEAR),(PURPLE,BAD),None),
}


class Press(QPushButton):
    """按钮。悬停时颜色渐变，键盘聚焦时显示外圈。"""
    def __init__(self,text,kind="",symbol=None):
        super().__init__(text)
        self.setObjectName(kind)
        self.symbol=symbol
        self.glow=0.0    # 悬停进度
        self.cover=0.0   # 导航项被选中底块盖住的比例
        self.ring=False
        self.fade=None
        self.setFont(font(LOOKS[kind][3],LOOKS[kind][4]))
        self.setCursor(Qt.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Expanding if kind in ("nav","big") else QSizePolicy.Fixed,QSizePolicy.Fixed)

    def sizeHint(self):
        pad,height=LOOKS[self.objectName()][:2]
        words=self.fontMetrics().horizontalAdvance(self.text()) if self.text() else 0
        mark=18 if self.symbol else 0
        return QSize(words+mark+(7 if words and mark else 0)+2*pad+2,height)

    minimumSizeHint=sizeHint

    def shine(self,goal):
        if self.fade:
            self.fade.stop()
        self.fade=run(self,140,self.shone,start=self.glow,end=goal)

    def shone(self,value):
        self.glow=value
        self.update()

    def enterEvent(self,event):
        if self.isEnabled():
            self.shine(1.0)
        super().enterEvent(event)

    def leaveEvent(self,event):
        self.shine(0.0)
        super().leaveEvent(event)

    def hideEvent(self,event):
        if self.fade:
            self.fade.stop()
        self.glow=0.0
        super().hideEvent(event)

    def focusInEvent(self,event):
        self.ring=event.reason() in (Qt.TabFocusReason,Qt.BacktabFocusReason)
        super().focusInEvent(event)

    def focusOutEvent(self,event):
        self.ring=False
        super().focusOutEvent(event)

    def paintEvent(self,event):
        kind=self.objectName()
        pad,_,radius,_,_,backs,inks,lines=LOOKS[kind]
        t=self.glow
        back=QColor(backs[2]) if self.isDown() else blend(backs[0],backs[1],t)
        color=blend(inks[0],inks[1],t)
        line=blend(*lines,t) if lines else None
        if kind=="nav":
            color=blend(color,"#ffffff",self.cover)
            back.setAlphaF(back.alphaF()*(1-self.cover))
        if not self.isEnabled():
            back,color,line=QColor("#f1f0f4"),QColor("#aaa6b1"),None
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        area=QRectF(self.rect())
        if back.alpha() or line:
            p.setPen(QPen(line,1) if line else Qt.NoPen)
            p.setBrush(back)
            p.drawRoundedRect(area.adjusted(.5,.5,-.5,-.5) if line else area,radius,radius)
        if kind in ("tab","activeTab"):
            mark=QColor(PURPLE) if kind=="activeTab" else blend("#00d9c3d5","#d9c3d5",t)
            p.setPen(Qt.NoPen)
            p.setBrush(mark)
            p.drawRoundedRect(QRectF(pad,self.height()-3,self.width()-2*pad,6),3,3)
        if self.ring:
            p.setPen(QPen(QColor("#b98ab2"),2))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(area.adjusted(1,1,-1,-1),max(6,radius),max(6,radius))
        words=self.fontMetrics().horizontalAdvance(self.text()) if self.text() else 0
        gap=(11 if kind=="nav" else 7) if words and self.symbol else 0
        x=pad if kind=="nav" else (self.width()-words-gap-(18 if self.symbol else 0))/2
        if self.symbol:
            y=(self.height()-18)/2
            if 0<self.cover<1:   # 选中底块经过时，图标跟着变色
                p.drawPixmap(QPointF(x,y),glyph(self.symbol,inks[0]))
                p.setOpacity(self.cover)
                p.drawPixmap(QPointF(x,y),glyph(self.symbol,"#ffffff"))
                p.setOpacity(1)
            else:
                p.drawPixmap(QPointF(x,y),glyph(self.symbol,"#ffffff" if self.cover>=1 else color.name() if t in (0.0,1.0) else inks[0]))
            x+=18+gap
        p.setFont(self.font())
        p.setPen(color)
        p.drawText(QRectF(x,0,self.width()-x,self.height()-(1 if kind in ("tab","activeTab") else 0)),Qt.AlignVCenter|Qt.AlignLeft,self.text())


def button(text,fn,kind="",symbol=None):
    w=Press(text.strip(),kind,symbol)
    w.clicked.connect(lambda checked=False:fn())
    return w


@lru_cache(maxsize=8)
def gutter(width):
    """页面两侧留白。窗口很宽时内容居中，不再继续拉长。"""
    return max(28,(width-1240)//2)


SHADE=14   # 阴影向外扩散的像素
CORNER=14


@lru_cache(maxsize=16)
def shade(spread,strength):
    """一块柔和阴影的九宫格底图。"""
    side=2*(spread+CORNER)+2
    image=QImage(side,side,QImage.Format_RGBA64_Premultiplied)
    image.fill(Qt.transparent)
    p=QPainter(image)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    for i in range(spread):
        color=QColor(32,26,40)
        color.setAlphaF(strength/spread*2.4*(i/spread)**1.4)
        p.setBrush(color)
        p.drawRoundedRect(QRectF(i,i,side-2*i,side-2*i),spread+CORNER-i,spread+CORNER-i)
    p.end()
    return QPixmap.fromImage(image)


def cast(p,rect,lift=0.0,spread=SHADE,strength=.032,drop=3):
    """在 rect 下方画阴影。lift 为 0 至 1 的浮起程度。"""
    pix=shade(spread,strength+round(4*lift)*.0125)
    c=spread+CORNER
    area=rect.adjusted(-spread,-spread,spread,spread).translated(0,round(drop+2*lift))
    xs=((area.left(),c,0,c),(area.left()+c,area.width()-2*c,c,2),(area.right()-c+1,c,c+2,c))
    ys=((area.top(),c,0,c),(area.top()+c,area.height()-2*c,c,2),(area.bottom()-c+1,c,c+2,c))
    for i,(x,w,sx,sw) in enumerate(xs):
        for j,(y,h,sy,sh) in enumerate(ys):
            if (i,j)!=(1,1) and w>0 and h>0:
                p.drawPixmap(QRect(x,y,w,h),pix,QRect(sx,sy,sw,sh))


class Ground(QWidget):
    """承托卡片的底面，统一画其中卡片的阴影。逐个加图形特效会拖慢滚动，因此集中绘制。"""
    paper=None   # 底色，留空为透明

    def shadows(self,p,area):
        for name in ("panel","choice"):
            for w in self.findChildren(QFrame,name):
                if w.isVisibleTo(self):
                    rect=QRect(w.mapTo(self,QPoint()),w.size())
                    if rect.adjusted(-SHADE,-SHADE,SHADE,SHADE+6).intersects(area):
                        cast(p,rect,getattr(w,"lift",0.0))

    def paintEvent(self,event):
        p=QPainter(self)
        if self.paper:
            p.fillRect(event.rect(),QColor(self.paper))
        self.shadows(p,event.rect())


class Canvas(Ground):
    """滚动区内的页面，两侧留白随窗口宽度变化。"""
    def __init__(self,content,top=8):
        super().__init__()
        self.top=top
        box(self).addWidget(content)

    def resizeEvent(self,event):
        area=self.parentWidget().parentWidget() if self.parentWidget() else None
        whole=area.width() if isinstance(area,QScrollArea) else self.width()
        side=gutter(whole)
        bar=min(12,max(0,whole-self.width()))   # 滚动条占去的宽度
        self.layout().setContentsMargins(side,self.top,side-bar,30)


class Side(QFrame):
    """浅色导航栏，右侧一条细线与页面分开。"""
    def paintEvent(self,event):
        p=QPainter(self)
        p.fillRect(event.rect(),QColor(SIDE))
        p.fillRect(QRect(self.width()-1,0,1,self.height()),QColor(LINE))


class NavLinks(QWidget):
    """导航按钮。紫色底块从上次位置滑到当前按钮，经过的文字和图标随之变白。"""
    def __init__(self,entries,pick):
        """entries 为 (名称, 图标)，pick(名称) 在点击时调用。"""
        super().__init__()
        self.spot=QRectF()
        self.slide=None
        self.links={}
        stack=box(self,gap=4)
        for name,symbol in entries:
            w=self.links[name]=button(name,lambda n=name:pick(n),"nav",symbol)
            stack.addWidget(w)
        stack.addStretch()
        self.chosen=None

    def choose(self,name,animate=True):
        """移动选中底块。连续点击时从当前位置继续。"""
        if name==self.chosen or name not in self.links:
            return
        self.chosen=name
        self.layout().activate()
        goal=QRectF(self.links[name].geometry())
        start=QRectF(self.spot)
        if self.slide:
            self.slide.stop()
            self.slide=None
        if start.isEmpty() or not animate:
            self.place(goal)
            return
        self.slide=run(self,230,lambda t:self.place(QRectF(goal.x(),start.y()+(goal.y()-start.y())*t,goal.width(),goal.height())))

    def place(self,rect):
        self.spot=rect
        for w in self.links.values():
            area=QRectF(w.geometry())
            both=rect.intersected(area)
            cover=both.height()/area.height() if area.height() and not both.isEmpty() else 0.0
            if cover!=w.cover:
                w.cover=cover
        self.update()

    def place_now(self):
        if self.chosen:
            self.layout().activate()
            self.place(QRectF(self.links[self.chosen].geometry()))

    def resizeEvent(self,event):
        super().resizeEvent(event)
        self.place_now()

    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(PURPLE))
        p.drawRoundedRect(self.spot,10,10)


class Header(QFrame):
    """页面标题区，下沿一条细线与内容分开。"""
    def paintEvent(self,event):
        if self.property("tabs"):
            QPainter(self).fillRect(QRect(0,self.height()-1,self.width(),1),QColor(LINE))

    def resizeEvent(self,event):
        side=gutter(self.width())
        self.layout().setContentsMargins(side,20,side,0 if self.property("tabs") else 4)


def motto(size,color="#ffffff"):
    """校训。"""
    w=label(MOTTO,size,color,500,True)
    f=QFont(w.font())
    f.setLetterSpacing(QFont.AbsoluteSpacing,2)
    w.setFont(f)
    return w


class Elided(QLabel):
    """宽度不够时用省略号截断，悬停显示全文。"""
    def __init__(self,text,size=14,color=INK,bold=False,digits=False):
        super().__init__(str(text))
        self.setTextFormat(Qt.PlainText)
        self.setFont(font(size,bold,digits))
        self.setPalette(tint(color))
        self.setToolTip(str(text))

    def minimumSizeHint(self):
        return QSize(40,super().minimumSizeHint().height())

    def paintEvent(self,event):
        p=QPainter(self)
        area=self.contentsRect()
        p.drawText(area,Qt.AlignVCenter|Qt.AlignLeft,self.fontMetrics().elidedText(self.text(),Qt.ElideRight,area.width()))


def avatar(text,size=36,radius=10):
    w=Badge(text,round(size*.4),PURPLE,SOFT,radius)
    w.setFixedSize(size,size)
    return w


def class_badge(name,height=40):
    """教学班所属的行政班，宽度随班级编号变化。"""
    w=Badge(name,14,PURPLE,SOFT,10,True,(11,0))
    w.setFixedHeight(height)
    w.setMinimumWidth(72)
    return w


def icon_tile(symbol,size=42):
    w=Badge("",14,PURPLE,SOFT,11)
    w.setFixedSize(size,size)
    w.setPixmap(icon(symbol,PURPLE,20).pixmap(20,20))
    return w


class Card(QFrame):
    """可点击的卡片或名单行，也可用键盘回车或空格打开。"""
    def __init__(self,action=None,name="choice"):
        super().__init__()
        self.setObjectName(name)
        self.action=action
        self.lift=0.0
        self.fade=None
        if action:
            self.setCursor(Qt.PointingHandCursor)
            self.setFocusPolicy(Qt.StrongFocus)

    def paintEvent(self,event):
        p=QPainter(self)
        glow=1.0 if self.hasFocus() else self.lift
        if self.objectName()=="row":
            p.fillRect(self.rect(),QColor("#f1f0f4"))
            p.fillRect(self.rect().adjusted(0,0,0,-1),blend("#ffffff","#f9f6f9",glow))
            return
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(blend("#ebeaf0","#cfaecb",glow),1))
        p.setBrush(QColor("white"))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(.5,.5,-.5,-.5),CORNER,CORNER)

    def rise(self,goal):
        """悬停时底色或阴影渐变，离开时恢复。"""
        if self.action:
            if self.fade:
                self.fade.stop()
            self.fade=run(self,150,self.raised,start=self.lift,end=goal)

    def raised(self,value):
        self.lift=value
        if self.objectName()=="row":
            self.update()
            return
        ground=self.parentWidget()
        while ground is not None and not isinstance(ground,Ground):
            ground=ground.parentWidget()
        if ground is not None:
            ground.update(QRect(self.mapTo(ground,QPoint()),self.size()).adjusted(-SHADE,-SHADE,SHADE,SHADE+6))

    def enterEvent(self,event):
        self.rise(1.0)
        super().enterEvent(event)

    def leaveEvent(self,event):
        self.rise(0.0)
        super().leaveEvent(event)

    def hideEvent(self,event):
        if self.fade:
            self.fade.stop()
        self.lift=0.0
        super().hideEvent(event)


    def mouseReleaseEvent(self,event):
        if self.action and event.button()==Qt.LeftButton and self.rect().contains(event.position().toPoint()):
            self.action()

    def keyPressEvent(self,event):
        if self.action and event.key() in (Qt.Key_Return,Qt.Key_Enter,Qt.Key_Space):
            self.action()
        else:
            super().keyPressEvent(event)


class CardGrid(QWidget):
    """等宽卡片网格，列数随可用宽度变化。"""
    def __init__(self,cards,least=270):
        super().__init__()
        self.cards,self.least,self.columns=cards,least,0
        self.grid=QGridLayout(self)
        self.grid.setContentsMargins(0,0,0,0)
        self.grid.setSpacing(16)
        self.setSizePolicy(QSizePolicy.Preferred,QSizePolicy.Maximum)
        self.arrange(2)

    def arrange(self,columns):
        if columns==self.columns:
            return
        for i in range(max(columns,self.columns)):
            self.grid.setColumnStretch(i,1 if i<columns else 0)
        self.columns=columns
        for i,card in enumerate(self.cards):
            self.grid.addWidget(card,i//columns,i%columns)

    def minimumSizeHint(self):
        return QSize(self.least,super().minimumSizeHint().height())

    def resizeEvent(self,event):
        self.arrange(max(1,(self.width()+16)//(self.least+16)))
        super().resizeEvent(event)


def chips(options,current,pick):
    """一排单选按钮，选项过多时改用下拉框。options 为 (值, 文字)。"""
    line=box(horizontal=True,gap=8)
    if len(options)>8:
        w=combo([(i,text) for i,(_,text) in enumerate(options)],[v for v,_ in options].index(current))
        w.setMinimumWidth(160)
        w.activated.connect(lambda i:pick(options[i][0]))
        line.addWidget(w)
        line.addStretch()
        return line
    for value,text in options:
        w=button(text,lambda v=value:pick(v),"chipOn" if value==current else "chip")
        w.setAccessibleName(text+("，已选中" if value==current else ""))
        line.addWidget(w)
    line.addStretch()
    return line


def tag(text,remove=None):
    """浅紫标签，给出 remove 时带移除按钮。"""
    w=panel("tag")
    line=box(w,True,pad=(11,4,6 if remove else 11,4),gap=3)
    line.addWidget(label(text,13,DEEP,500))
    if remove:
        close=button("×",remove,"tagRemove")
        close.setToolTip("移除 "+text)
        close.setAccessibleName("移除 "+text)
        line.addWidget(close)
    return w


class Flow(QWidget):
    """依次排列控件，宽度不够时换行，高度随行数变化。"""
    def __init__(self,items,gap=8):
        super().__init__()
        self.items,self.gap=items,gap
        for w in items:
            w.setParent(self)
        self.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Fixed)
        self.place(400)

    def place(self,width):
        x=y=tall=0
        for w in self.items:
            size=w.sizeHint()
            wide=min(size.width(),width)
            if x and x+wide>width:
                x,y,tall=0,y+tall+self.gap,0
            w.setGeometry(x,y,wide,size.height())
            x+=wide+self.gap
            tall=max(tall,size.height())
        self.setFixedHeight(max(1,y+tall))

    def minimumSizeHint(self):
        return QSize(80,self.height())

    def resizeEvent(self,event):
        if event.size().width()!=event.oldSize().width():
            self.place(self.width())


def more_menu(actions):
    """放不下的操作收进“更多”。actions 为 (名称, 函数, 样式)。"""
    w=button("更多",lambda:None)
    menu=QMenu(w)
    menu.setWindowFlags(menu.windowFlags()|Qt.FramelessWindowHint|Qt.NoDropShadowWindowHint)
    menu.setAttribute(Qt.WA_TranslucentBackground)
    for title,fn,_ in actions:
        menu.addAction(title).triggered.connect(lambda checked=False,f=fn:f())
    w.setMenu(menu)
    return w


def actions_row(actions,visible=2):
    """一行操作按钮，超出 visible 的收进“更多”。"""
    w=QWidget()
    line=box(w,True,gap=7)
    if len(actions)>visible+1:
        shown,rest=actions[:visible],actions[visible:]
    else:
        shown,rest=actions,[]
    for title,fn,kind in shown:
        line.addWidget(button(title,fn,"soft" if kind=="primary" else kind))
    if rest:
        line.addWidget(more_menu(rest))
    line.addStretch()
    return w


class RankBars(Chart):
    """横向条形图。rows 为 (名称, 数值)，数值标在条末。"""
    ROW=38

    def __init__(self,rows,unit=""):
        super().__init__()
        self.rows,self.unit=rows,unit
        self.setFixedHeight(self.ROW*len(rows)+4)
        self.setMinimumWidth(260)
        self.setAccessibleName("；".join(f"{name} {value}{unit}" for name,value in rows))

    def sketch(self,p,grown):
        peak=max(v for _,v in self.rows) or 1
        left=min(230,self.width()*.42)
        room=self.width()-left-70
        for i,(name,value) in enumerate(self.rows):
            y=i*self.ROW
            p.setPen(QColor(INK))
            text=self.fontMetrics().elidedText(name,Qt.ElideRight,int(left-14))
            p.drawText(QRectF(0,y,left-12,self.ROW),Qt.AlignVCenter|Qt.AlignLeft,text)
            wide=max(3,room*value/peak*grown)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(PURPLE))
            p.drawRoundedRect(QRectF(left,y+12,wide,self.ROW-24),5,5)
            p.setPen(QColor(INK))
            p.drawText(QRectF(left+wide+9,y,64,self.ROW),Qt.AlignVCenter|Qt.AlignLeft,f"{value}{self.unit}")


class Meter(Chart):
    """细进度条。"""
    def __init__(self,value,total):
        super().__init__()
        self.part=min(value,total)/max(1,total)
        self.setFixedHeight(6)
        self.setMinimumWidth(40)

    def sketch(self,p,grown):
        area=QRectF(self.rect())
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#ecebf0"))
        p.drawRoundedRect(area,3,3)
        if self.part:
            p.setBrush(QColor(PURPLE))
            p.drawRoundedRect(QRectF(0,0,max(6,area.width()*self.part*grown),6),3,3)


def meter(value,total,width=None):
    w=Meter(value,total)
    if width:
        w.setFixedWidth(width)
    return w


class Combo(QComboBox):
    """下拉框。选中的文字放不下时来回滚动：停一下，左移到末尾露出，停一下，再滑回开头。
    滚动用单独的定时器，不算作界面动画，不影响页面预建和成绩同步。"""
    START,HOLD,REST=1500,1200,3000   # 首次等待、停在末尾、回到开头后的停留，毫秒
    SPEED=38                         # 每秒移动的像素

    def __init__(self):
        super().__init__()
        self.shift=0.0
        self.stage=0   # 0 停在开头，1 左移，2 停在末尾，3 滑回
        self.mark=0.0
        self.open=False
        self.beat=QTimer(self)
        self.beat.timeout.connect(self.glide)
        self.currentTextChanged.connect(lambda _:self.restart())

    def field(self):
        """能显示文字的区域。"""
        option=QStyleOptionComboBox()
        self.initStyleOption(option)
        area=self.style().subControlRect(QStyle.CC_ComboBox,option,QStyle.SC_ComboBoxEditField,self)
        return QRect(area.left()+1,area.top(),self.width()-area.left()-31,area.height())   # 右侧留给箭头

    def extra(self):
        """放不下的宽度。"""
        return max(0,self.fontMetrics().horizontalAdvance(self.currentText())+2-self.field().width())

    def restart(self):
        self.shift,self.stage=0.0,0
        self.update()
        long=self.extra()>0
        self.setToolTip(self.currentText() if long else "")
        if long and self.isVisible() and enabled():
            self.beat.start(self.START)
        else:
            self.beat.stop()

    def glide(self):
        now=perf_counter()
        if self.open or not self.window().isActiveWindow() or clock().busy:   # 展开列表、窗口不在前台或切页时先停住
            self.mark=now
            self.beat.start(200)
            return
        if self.stage in (0,2):
            self.stage+=1
            self.mark=now
            self.beat.start(12)
            return
        passed,self.mark=min(.05,now-self.mark),now
        far=self.extra()
        if self.stage==1:
            self.shift=min(far,self.shift+self.SPEED*passed)
            wait=self.HOLD if self.shift>=far else 12
        else:
            self.shift=max(0.0,self.shift-2*self.SPEED*passed)
            wait=self.REST if self.shift<=0 else 12
        if wait!=12:
            self.stage=(self.stage+1)%4
        self.beat.start(wait)
        self.update(self.field())

    def paintEvent(self,event):
        p=QStylePainter(self)
        option=QStyleOptionComboBox()
        self.initStyleOption(option)
        p.drawComplexControl(QStyle.CC_ComboBox,option)
        area=self.field()
        color=QColor(INK if self.isEnabled() else GREY)
        far=self.extra()
        if not far:
            p.setPen(color)
            p.drawText(area,Qt.AlignVCenter|Qt.AlignLeft,self.currentText())
            return
        scale=self.devicePixelRatioF()
        layer=QPixmap(area.size()*scale)
        layer.setDevicePixelRatio(scale)
        layer.fill(Qt.transparent)
        q=QPainter(layer)
        q.setFont(self.font())
        q.setPen(color)
        q.drawText(QRectF(-self.shift,0,area.width()+far+4,area.height()),Qt.AlignVCenter|Qt.AlignLeft,self.currentText())
        q.setCompositionMode(QPainter.CompositionMode_DestinationIn)
        edge=16/area.width()   # 还有内容被遮住的一侧逐渐淡出
        fade=QLinearGradient(0,0,area.width(),0)
        fade.setColorAt(0,QColor(0,0,0,round(255*(1-min(1,self.shift/16)))))
        fade.setColorAt(edge,QColor(0,0,0,255))
        fade.setColorAt(1-edge,QColor(0,0,0,255))
        fade.setColorAt(1,QColor(0,0,0,round(255*(1-min(1,(far-self.shift)/16)))))
        q.fillRect(QRectF(0,0,area.width(),area.height()),fade)
        q.end()
        p.drawPixmap(area.topLeft(),layer)

    def showPopup(self):
        """展开的列表按最长的一项加宽。"""
        self.open=True
        widest=max((self.fontMetrics().horizontalAdvance(self.itemText(i)) for i in range(self.count())),default=0)
        self.view().setMinimumWidth(min(640,max(self.width(),widest+56)))
        super().showPopup()

    def hidePopup(self):
        super().hidePopup()
        self.open=False

    def showEvent(self,event):
        super().showEvent(event)
        self.restart()

    def hideEvent(self,event):
        self.beat.stop()
        super().hideEvent(event)

    def resizeEvent(self,event):
        super().resizeEvent(event)
        self.restart()


def combo(items,default=None):
    w=Combo()
    w.setMaxVisibleItems(10)
    w.setView(QListView())
    popup=w.view().window()
    popup.setWindowFlags(Qt.Popup|Qt.FramelessWindowHint|Qt.NoDropShadowWindowHint)
    popup.setAttribute(Qt.WA_TranslucentBackground)
    for key,title in items:
        w.addItem(str(title),key)
    index=w.findData(default)
    if index>=0:
        w.setCurrentIndex(index)
    w.home=w.currentIndex()   # 缓存的页面再次打开时恢复到这一项
    return w


def password_box():
    w=QLineEdit()
    w.setEchoMode(QLineEdit.Password)
    w.setMaxLength(128)
    reveal=w.addAction(icon("eye"), QLineEdit.TrailingPosition)
    def toggle():
        hidden=w.echoMode()==QLineEdit.Password
        w.setEchoMode(QLineEdit.Normal if hidden else QLineEdit.Password)
        reveal.setIcon(icon("hide" if hidden else "eye"))
    reveal.triggered.connect(toggle)
    return w


def card_scroll(content):
    area=QScrollArea()
    area.setWidgetResizable(True)
    area.setWidget(content)
    content.setAutoFillBackground(False)
    return area


def term_name(t):
    return f"{t['学年']}–{t['学年']+1} 学年  第{DAYS[t['学期序号']-1]}学期"


class Campus(QWidget):
    """登录页背景：校园照片加一层暗色渐变，并画登录卡片的阴影。"""
    def __init__(self):
        super().__init__()
        self.photo=QPixmap(str(ASSETS/"campus.png"))
        self.ready=None
        self.card=None

    def scene(self):
        """按当前窗口大小处理好的背景。"""
        scale=self.devicePixelRatioF()
        size=self.size()*scale
        if self.ready is None or self.ready.size()!=size:
            whole=self.photo.scaled(size,Qt.KeepAspectRatioByExpanding,Qt.SmoothTransformation)
            self.ready=whole.copy((whole.width()-size.width())//2,(whole.height()-size.height())//2,size.width(),size.height())
            q=QPainter(self.ready)
            grad=QLinearGradient(0,0,0,size.height())
            for stop,alpha in ((0,140),(.38,40),(.67,45),(1,165)):
                grad.setColorAt(stop,QColor(38,18,40,alpha))
            q.fillRect(self.ready.rect(),grad)
            q.end()
            self.ready.setDevicePixelRatio(scale)
        return self.ready

    def paintEvent(self,event):
        p=QPainter(self)
        p.drawPixmap(0,0,self.scene())
        if self.card and self.card.isVisible():
            self.shadow(p,self.card.geometry())

    @staticmethod
    def shadow(p,rect):
        cast(p,rect,0,44,.34,14)


class Donut(Chart):
    def __init__(self,grades):
        super().__init__()
        self.grades=grades
        self.setMinimumHeight(170)

    def sketch(self,p,grown):
        radius=min(82,self.height()/2-6,self.width()/2-6)
        p.translate(self.width()/2,self.height()/2)
        start=90*16
        p.setBrush(Qt.NoBrush)
        band=radius*.25
        ring=QRectF(-radius+band/2,-radius+band/2,2*radius-band,2*radius-band)
        for i,n in enumerate(self.grades if sum(self.grades) else [1]):
            span=round(n/(sum(self.grades) or 1)*5760*(grown if sum(self.grades) else 1))
            p.setPen(QPen(QColor(BAND_COLORS[i] if sum(self.grades) else "#ecebf0"),band,Qt.SolidLine,Qt.FlatCap))
            p.drawArc(ring,start,-span)
            start-=span
        p.setPen(QColor(INK))
        p.setFont(font(26,True,True))
        rate=f"{1-self.grades[-1]/sum(self.grades):.0%}" if sum(self.grades) else "—"
        p.drawText(QRectF(-60,-26,120,33),Qt.AlignCenter,rate)
        p.setFont(font(13))
        p.setPen(QColor(GREY))
        p.drawText(QRectF(-50,8,100,25),Qt.AlignCenter,"及格率")


class GradeBars(Chart):
    """成绩分段柱状图。series 为 (名称, 颜色, 五段人次)，人次按优秀到不及格排列。"""
    NAMES=("0–59","60–69","70–79","80–89","90–100")

    def __init__(self,series,percent=False):
        super().__init__()
        self.percent=percent
        self.series=[]
        for name,color,counts in series:
            counts=list(counts)[::-1]
            total=sum(counts)
            values=[100*n/total if total else 0 for n in counts] if percent else counts
            self.series.append((name,color,counts,values,total))
        self.setFixedHeight(268)
        self.setMinimumWidth(330)
        self.setMouseTracking(True)
        self.setAccessibleName("成绩分段柱状图")
        self.setAccessibleDescription("；".join(name+"："+"，".join(f"{band} 分 {n} 人次" for band,n in zip(self.NAMES,counts))
                                               for name,_,counts,_,_ in self.series))

    def frame(self):
        """绘图区：左边界、底边、宽度、高度。"""
        return 44,self.height()-34,self.width()-52,self.height()-64

    def mouseMoveEvent(self,event):
        left,bottom,width,_=self.frame()
        i=int((event.position().x()-left)//(width/5))
        if 0<=i<5 and event.position().y()<bottom+30 and any(x[4] for x in self.series):
            lines=[self.NAMES[i]+" 分"]+[f"{name}  {counts[i]} 人次，占 {100*counts[i]/total if total else 0:.0f}%"
                                         for name,_,counts,_,total in self.series]
            QToolTip.showText(event.globalPosition().toPoint(),"\n".join(lines),self)
        else:
            QToolTip.hideText()

    def sketch(self,p,grown):
        if not any(x[4] for x in self.series):
            p.setPen(QColor(GREY))
            p.drawText(self.rect(),Qt.AlignCenter,"暂无已录成绩")
            return
        left,bottom,width,height=self.frame()
        peak=max(max(x[3]) for x in self.series)
        step=next(n for n in (1,2,5,10,20,25,50,100,200,500,1000,5000,10**9) if n*4>=peak)
        top=4*step
        for tick in range(5):
            y=bottom-height*tick/4
            p.setPen(QPen(QColor("#edecf1"),1))
            p.drawLine(QPointF(left,y),QPointF(left+width,y))
            p.setPen(QColor(GREY))
            p.drawText(QRectF(0,y-11,left-9,22),Qt.AlignRight|Qt.AlignVCenter,f"{tick*step}"+("%" if self.percent else ""))
        slot=width/5
        gap=3
        count=len(self.series)
        bar=min(46,(slot*.72-gap*(count-1))/count)
        small=font(12)
        for i,band in enumerate(self.NAMES):
            start=left+i*slot+(slot-bar*count-gap*(count-1))/2
            for j,(_,color,counts,values,_) in enumerate(self.series):
                x=start+j*(bar+gap)
                h=height*values[i]/top*grown
                if h>0:
                    shape=QPainterPath()
                    shape.setFillRule(Qt.WindingFill)
                    radius=min(4,h)
                    shape.addRoundedRect(QRectF(x,bottom-h,bar,h),radius,radius)
                    shape.addRect(QRectF(x,bottom-h/2,bar,h/2))
                    p.fillPath(shape.simplified(),QColor(color))
                p.setPen(QColor(INK if counts[i] else GREY))
                p.setFont(small)
                text=f"{values[i]:.0f}%" if self.percent else str(counts[i])
                p.drawText(QRectF(x-14,bottom-h-20,bar+28,18),Qt.AlignCenter,text)
            p.setFont(font(13))
            p.setPen(QColor(GREY))
            p.drawText(QRectF(left+i*slot,bottom+7,slot,24),Qt.AlignCenter,band+(" 分" if slot>84 else ""))


class Trend(Chart):
    def __init__(self,series):
        super().__init__()
        self.series=series
        self.setMinimumHeight(200)
        self.setMinimumWidth(88*len(series)+60)

    def sketch(self,p,grown):
        base=self.height()-44
        unit=(base-26)/100
        for y in range(0,101,20):
            pos=base-unit*y
            p.setPen(QColor("#edecf1"))
            p.drawLine(45,int(pos),self.width()-10,int(pos))
            p.setPen(QColor(GREY))
            p.drawText(5,int(pos)+5,str(y))
        prev=None
        for i,(name,scores) in enumerate(self.series):
            x=50+(self.width()-60)*(i+.5)/len(self.series)
            p.setPen(QColor(GREY))
            p.setFont(font(12))
            p.drawText(QRectF(x-62,base+7,124,37),Qt.AlignCenter|Qt.TextWordWrap,name.replace("  ","\n"))
            p.setFont(self.font())
            if not scores:
                p.drawText(QRectF(x-60,base/2-6,120,26),Qt.AlignCenter,"暂无成绩")
                prev=None
                continue
            pair=[sum(scores)/len(scores),100*sum(s>=60 for s in scores)/len(scores)]
            pts=[QPointF(x,base-unit*v*grown) for v in pair]
            for j,pt in enumerate(pts):
                p.setPen(QPen(QColor(COLORS[j]),2))
                if prev:
                    p.drawLine(prev[j],pt)
                p.setBrush(QColor(COLORS[j]))
                p.drawEllipse(pt,4,4)
                p.drawText(QRectF(round(x-45),round(pt.y())+(-25 if (pair[j]>pair[1-j] or (j and pair[0]==pair[1])) else 4),90,21),Qt.AlignCenter,
                           f"{pair[j]:.1f}"+("%" if j else " 分"))
            prev=pts
