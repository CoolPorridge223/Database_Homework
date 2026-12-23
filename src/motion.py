"""界面动效。所有动画共用一个按屏幕刷新率走的时钟，系统关闭动画时直接显示结果。"""
import ctypes
import gc
import sys
from time import perf_counter

from PySide6.QtCore import QEasingCurve,QObject,QPoint,QPointF,QRect,QRectF,Qt,QTimer
from PySide6.QtGui import QColor,QGuiApplication,QImage,QPainter,QPixmap,QRegion
from PySide6.QtWidgets import QScrollArea,QWidget
from shiboken6 import isValid


def enabled():
    """跟随 Windows 的“动画效果”开关。"""
    if sys.platform!="win32":
        return True
    state=ctypes.c_int(1)
    ctypes.windll.user32.SystemParametersInfoW(0x1042,0,ctypes.byref(state),0)
    return bool(state.value)


class Move:
    """一段动画。进度按实际经过的时间推进。"""
    def __init__(self,owner,ms,step,done,curve,start,end):
        self.owner,self.ms,self.step,self.done=owner,ms,step,done
        self.curve=QEasingCurve(curve)
        self.start,self.end=start,end
        self.spent=0.0

    def advance(self,passed):
        """推进一帧，返回是否还要继续。"""
        if not isValid(self.owner):
            return False
        self.spent+=passed
        if self.spent>=self.ms:
            self.step(self.end)
            return False
        self.step(self.start+(self.end-self.start)*self.curve.valueForProgress(self.spent/self.ms))
        return True

    def stop(self):
        clock().drop(self)


class Clock(QObject):
    """全部动画共用的帧时钟。没有动画时停止。"""
    def __init__(self):
        super().__init__(QGuiApplication.instance())
        self.moves=[]
        self.last=0.0
        self.timer=QTimer(self)
        self.timer.setTimerType(Qt.PreciseTimer)
        self.timer.timeout.connect(self.tick)
        gc.disable()   # 自动垃圾回收会造成几十毫秒的停顿，改由 tidy() 在空闲时进行

    @property
    def busy(self):
        return bool(self.moves)

    def add(self,move):
        if not self.moves:
            screen=QGuiApplication.primaryScreen()
            rate=min(240,max(60,screen.refreshRate() if screen else 60))
            self.last=perf_counter()
            self.timer.start(int(1000/rate))
        self.moves.append(move)

    def drop(self,move):
        if move in self.moves:
            self.moves.remove(move)
            self.rest()

    def rest(self):
        if not self.moves:
            self.timer.stop()

    def tick(self):
        now=perf_counter()
        passed=min(20.0,1000*(now-self.last))   # 偶尔卡住时接着走，不跳帧
        self.last=now
        for move in self.moves[:]:
            if move in self.moves and not move.advance(passed):
                if move in self.moves:
                    self.moves.remove(move)
                if move.done and isValid(move.owner):
                    move.done()
        self.rest()


def clock():
    app=QGuiApplication.instance()
    found=getattr(app,"frame_clock",None)
    if found is None:
        found=app.frame_clock=Clock()
    return found


def tidy():
    """积累了较多对象时回收一次，返回是否执行。只在用户没有操作时调用。"""
    if gc.get_count()[0]<20000:
        return False
    gc.collect()
    return True


def run(owner,ms,step,done=None,curve=QEasingCurve.OutCubic,start=0.0,end=1.0):
    """从 start 到 end 逐帧调用 step(数值)，返回可以停止的动画。owner 销毁时自动结束。"""
    if not enabled():
        step(float(end))
        if done:
            done()
        return None
    move=Move(owner,ms,step,done,curve,float(start),float(end))
    step(move.start)
    clock().add(move)
    return move


def soon(owner,fn):
    """当前事件处理完后执行。owner 销毁时自动取消。"""
    QTimer.singleShot(0,owner,fn)


def ease(t):
    t=min(1.0,max(0.0,t))
    return 1-(1-t)**3


class Chart(QWidget):
    """图表。sketch(画笔, 生长进度) 负责绘制，切页时由过渡层画出生长过程。"""
    blank=False   # 截图时留空，由过渡层绘制

    def paintEvent(self,event):
        if not self.blank:
            p=QPainter(self)
            p.setRenderHint(QPainter.Antialiasing)
            self.sketch(p,1.0)


def shoot(widget):
    """不透明截图。与屏幕使用相同的文字渲染，过渡结束时字形不会跳变。"""
    scale=widget.devicePixelRatioF()
    image=QImage(round(widget.width()*scale+.49),round(widget.height()*scale+.49),QImage.Format_RGB32)
    image.setDevicePixelRatio(scale)
    image.fill(Qt.white)
    widget.render(image,QPoint())
    return QPixmap.fromImage(image)


def cutout(widget,rect,area):
    """只取控件本身的透明截图，用在照片背景上，移动时不带着背景一起动。"""
    scale=widget.devicePixelRatioF()
    image=QImage(round(rect.width()*scale+.49),round(rect.height()*scale+.49),QImage.Format_ARGB32_Premultiplied)
    image.setDevicePixelRatio(scale)
    image.fill(Qt.transparent)
    p=QPainter(image)
    place=widget.mapTo(area,QPoint())-rect.topLeft()
    under=getattr(widget,"under",None)
    if under:   # 卡片的阴影
        under(p,QRect(place,widget.size()))
    widget.render(p,place,QRegion(),QWidget.DrawChildren)
    p.end()
    return QPixmap.fromImage(image)


def pieces(root,area):
    """把页面拆成依次出现的小块：标题、标签、工具区和每张卡片。返回 [(位置, 次序, 控件)]。"""
    found=[]
    def add(w,bounds):
        x,y=w.property("edge") or 8,w.property("edge") or 4
        rect=QRect(w.mapTo(area,QPoint()),w.size()).adjusted(-x,-y,x,max(8,x))&bounds
        if rect.width()>1 and rect.height()>1:
            found.append((rect,w))
    def walk(w,bounds):
        if not w.isVisible() or w.property("still"):
            return
        if isinstance(w,QScrollArea):
            port=w.viewport()
            walk(w.widget(),QRect(port.mapTo(area,QPoint()),port.size())&bounds)
        elif w.objectName() in ("panel","choice","row","card") or w.layout() is None:
            add(w,bounds)
        else:
            lay(w.layout(),bounds)
    def lay(layout,bounds):
        for i in range(layout.count()):
            item=layout.itemAt(i)
            if item.widget():
                walk(item.widget(),bounds)
            elif item.layout():
                lay(item.layout(),bounds)
    walk(root,QRect(root.mapTo(area,QPoint()),root.size()))
    found.sort(key=lambda x:(x[0].y(),x[0].x()))
    result=[]
    line,top,column=-1,-10**6,0
    for r,w in found:
        if r.y()-top>14:
            line,top,column=line+1,r.y(),0
        result.append((r,line+min(column,3)*.5,w))
        column+=1
    return result


class Reveal(QWidget):
    """页面过渡层。只画截图，不影响真实控件，鼠标操作会穿透到页面。
    换页时旧页淡出，新页各部分依次上浮；页内变化时只做一次交叉淡入。"""
    LEAD=35     # 旧页先淡出一点，新内容再出现，避免两页文字重叠
    TIME=190    # 每一块上浮的时间
    STEP=16     # 相邻两行的间隔
    LAST=65     # 间隔累计的上限
    CROSS=80    # 旧页淡出的时间
    RISE=14

    def __init__(self,area,old):
        """old 是旧页截图。创建后立刻盖住 area，搭建新页时屏幕不闪。"""
        super().__init__(area)
        for flag in (Qt.WA_TransparentForMouseEvents,Qt.WA_OpaquePaintEvent,Qt.WA_NoSystemBackground):
            self.setAttribute(flag)
        self.old,self.new,self.base=old,None,None
        self.parts,self.charts=[],[]
        self.clock=self.total=0.0
        self.move_=self.after=None
        self.wake=None   # 第一次画到屏幕后调用一次
        self.over=False
        self.setGeometry(area.rect())
        self.show()
        self.raise_()

    def begin(self,root,paper,after=None,light=False,base=None):
        """root 与 area 一样大，已排好版并显示在过渡层下面。paper 是底色。
        背景是照片时用 base 给出不含控件的背景，控件单独截取。"""
        self.after=after
        area=self.parentWidget()
        if light:
            self.new=shoot(root)
            self.total=120.0
        else:
            charts=[c for c in root.findChildren(Chart) if c.isVisible()]
            found=pieces(root,area)
            self.parts=[(r,n,cutout(w,r,area) if base else None) for r,n,w in found]
            for c in charts:
                c.blank=True
            self.new=shoot(root)
            for c in charts:
                c.blank=False
            if base is None:
                base=QPixmap(self.new)
                p=QPainter(base)
                for r,_,_ in self.parts:
                    p.fillRect(r,QColor(paper))
                p.end()
            self.base=base
            for c in charts:
                place=c.mapTo(area,QPoint())
                port=c.parentWidget()
                spot=QRect(place,c.size())
                while port is not None and port is not area:   # 被滚动区遮住的部分不画
                    spot&=QRect(port.mapTo(area,QPoint()),port.size())
                    port=port.parentWidget()
                owner=next((i for i,(r,_,_) in enumerate(self.parts) if r.contains(spot.center())),None)
                if owner is not None and not spot.isEmpty():
                    self.charts.append((c,place,spot,owner))
            self.total=float(self.LEAD+self.TIME+min(self.LAST,self.STEP*max((n for _,n,_ in self.parts),default=0)))
        self.move_=run(self,self.total,self.step,self.finish,QEasingCurve.Linear,0,self.total)

    def step(self,value):
        done=self.clock
        self.clock=value
        if self.base is None or done<self.CROSS:
            self.update()
            return
        area=QRegion()   # 只更新还在移动的部分
        for r,n,_ in self.parts:
            if done-self.delay(n)<self.TIME+20:
                area+=r.adjusted(0,-2,0,self.RISE+2)
        self.update(area)

    def delay(self,order):
        return self.LEAD+min(self.LAST,self.STEP*order)

    def frame(self):
        """当前画面，连续点击时作为下一次过渡的起点。"""
        return shoot(self)

    def finish(self):
        """结束过渡，露出真实页面。可重复调用。"""
        if self.over:
            return
        self.over=True
        if self.move_:
            self.move_.stop()
        self.hide()
        self.deleteLater()
        if self.after:
            self.after()

    def paintEvent(self,event):
        p=QPainter(self)
        if self.new is None:
            p.drawPixmap(0,0,self.old)
            if self.wake:
                soon(self,self.wake)
                self.wake=None
            return
        full=ease(self.clock/(self.total if self.base is None else self.CROSS))
        if full<1:
            p.drawPixmap(0,0,self.old)
            p.setOpacity(full)
        p.drawPixmap(0,0,self.new if self.base is None else self.base)
        scale=self.new.devicePixelRatio()
        shifts=[]
        for r,n,own in self.parts:
            t=ease((self.clock-self.delay(n))/self.TIME)
            shift=round(self.RISE*(1-t)*scale)/scale   # 对齐到屏幕像素，文字清晰，字形也不必反复生成
            shifts.append((t,shift))
            if t>0:
                p.setOpacity(t)
                if own:
                    p.drawPixmap(QPointF(r.x(),r.y()+shift),own)
                else:
                    p.drawPixmap(QRectF(r).translated(0,shift),self.new,QRectF(r.x()*scale,r.y()*scale,r.width()*scale,r.height()*scale))
        for c,place,spot,owner in self.charts:
            t,shift=shifts[owner]
            if t>0 and isValid(c):
                p.save()
                p.setOpacity(t)
                p.setRenderHint(QPainter.Antialiasing)
                p.setClipRect(QRectF(spot).translated(0,shift))
                p.translate(QPointF(place)+QPointF(0,shift))
                p.setFont(c.font())
                c.sketch(p,ease(self.clock/self.total))
                p.restore()

