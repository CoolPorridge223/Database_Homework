"""登录后的工作台：导航、页面缓存、切页过渡、记录操作和管理表单。"""
from collections import OrderedDict,deque
from contextlib import contextmanager
from time import perf_counter
import csv

from PySide6.QtCore import QEvent,Qt,QTimer
from PySide6.QtWidgets import QApplication,QComboBox,QSpinBox,QWidget
from shiboken6 import isValid
from academic import PEOPLE,Problem,run
from dialogs import EntryForm,ExportSheet,Notice,confirm,details
from motion import Reveal,clock,shoot,tidy
from native_ui import (Canvas,Ground,Header,NavLinks,Side,avatar,box,button,card_scroll,combo,gutter,join,label,logo,motto,term_name,title,
                       DAYS,GOOD,GREY,INK,PAGE,WAIT)

from course_views import FIRST,CourseViews
from staff_views import StaffViews
from reports import REPORTS

COLUMNS={
    "教学班":"课程名称 班级编号 教师 学分 已选人数 选课容量 教学班编号 课程编号",
    "学生":"学号 姓名 班级编号 性别 出生日期 联系电话 邮箱",
    "选课记录":"课程名称 开课班级 学号 姓名 成绩 学分 班级编号 教师 选课状态 选课时间 退课时间",
    "课程评价":"课程名称 开课班级 评分 评价内容 评价时间 学号 姓名",
    "待评价":"课程名称 教师 开课班级 学分 选课时间",
    "成绩修改记录":"班级编号 姓名 课程名称 原成绩 新成绩 修改老师 修改时间 修改原因 学号 开课班级",
    "班级统计":"班级编号 课程名称 平均分 及格率 已录入 待录入 不及格 最高分 最低分",
    "排课记录":"课程名称 班级编号 教师 教学周 星期 开始节次 结束节次 教学楼 房间号 教学班编号",
    "用户账号":"用户名 姓名 角色 审核状态 账号状态 注册时间 审核管理员编号 用户编号",
    "学期":"学年 学期序号 选课开始时间 选课截止时间 成绩截止时间 学期编号",
    "行政班":"班级编号 入学年份 专业名称 辅导员 班级人数 辅导员编号 专业编号"
}

# 通用名单 plain() 显示的主要字段，其余在详情和导出中查看。
BRIEF={
    "教学班":"课程名称 班级编号 教师 已选人数 选课容量",
    "学生":"姓名 学号 班级编号 性别 联系电话",
    "选课记录":"姓名 学号 课程名称 开课班级 成绩 选课状态",
    "课程评价":"课程名称 开课班级 评分 评价内容 评价时间",
    "教师":"姓名 教师编号 职称 联系电话 邮箱",
    "辅导员":"姓名 辅导员编号 联系电话 邮箱",
    "管理员":"姓名 管理员编号 联系电话"
}


# 决定页面内容的全部状态。状态相同的页面可以直接复用。
STATE=("page","tab","term","week","roster","course","klass","student","view","shown","opened","order","percent","keyword","filter","limit")
KEEP=16     # 最多保留的页面数


class Page(Ground):
    """一个搭好的页面，离开后保留，再次打开直接显示。"""
    paper=PAGE

    def __init__(self,area,state,key,version):
        super().__init__(area)
        self.hide()
        self.setGeometry(area.rect())
        self.state,self.key,self.version=state,key,version   # 搭建过程会选定默认的排序和班级，搭完后 state 随之更新
        self.frame=box(self,gap=0)   # 依次放标题区、工具区和滚动区
        self.body=box(gap=12)
        self.rack=self.scroll=self.search=self.class_line=None
        self.room=FIRST
        self.later=deque()   # 尚未搭建的名单行

    def untouched(self):
        """没有输入过搜索内容，可以原样留作下次使用。"""
        return self.search is None or self.search.text()==self.state["keyword"]

    def rewind(self):
        """再次打开前回到初始样子：滚动到顶部，下拉框恢复选中项。"""
        if self.scroll:
            self.scroll.verticalScrollBar().setValue(0)
        for w in self.findChildren(QComboBox):
            w.setCurrentIndex(getattr(w,"home",w.currentIndex()))
        for w in self.findChildren(QSpinBox):
            w.blockSignals(True)
            w.setValue(self.state["limit"])
            w.blockSignals(False)

    def resizeEvent(self,event):
        super().resizeEvent(event)
        self.align()

    def align(self):
        """工具区与滚动区内的卡片左右对齐。"""
        side=gutter(self.width())
        tools=self.body.count()>0
        self.body.setContentsMargins(side,16 if tools else 0,side,8 if tools else 0)
        page=self.scroll.widget() if self.scroll else None
        if isinstance(page,Canvas):
            page.top=8 if tools else 18


class Area(QWidget):
    """导航栏右侧的区域，当前页面铺满其中。"""
    page=None

    def resizeEvent(self,event):
        super().resizeEvent(event)
        if self.page:
            self.page.setGeometry(self.rect())


def part(name):
    """页面各部分放在当前 Page 上，搭建页面的代码用 self.body 等名称访问。"""
    return property(lambda self:getattr(self.sheet,name),lambda self,value:setattr(self.sheet,name,value))


class Workspace(StaffViews,CourseViews,QWidget):
    frame,body,rack,scroll,search,class_line=map(part,("frame","body","rack","scroll","search","class_line"))

    def __init__(self,window,data):
        super().__init__()
        self.setObjectName("work")
        self.win=window
        self.data=data
        self.role=window.role
        self.limit=10
        self.page="概览"
        self.tab=""
        self.term=None
        self.week=1
        self.roster=None
        self.course=None
        self.klass=self.student=None   # 辅导员端、管理员端当前查看的行政班和学生
        self.view="班级"
        self.shown=60
        self.opened=None   # 排课页展开的时段
        self.names={}
        self.sheet=None       # 当前页面
        self.pages=OrderedDict()   # 搭好的其他页面
        self.version=0        # 数据每更新一次加一，旧页面随之作废
        self.order="学号"
        self.percent=False
        self.keyword=self.filter=""
        for t in self.rows("学期"):
            if (self.role=="教师" and any(c["学期编号"]==t["学期编号"] for c in self.rows("教学班"))) or (
                    self.role!="教师" and t["开放"]):
                self.term=t["学期编号"]
                break
        if self.role=="教师" and self.term:
            graded_terms={r["学期编号"] for r in self.rows("选课记录") if not r["退课时间"] and r["成绩"] is not None}
            if graded_terms and self.term not in graded_terms:
                self.term=None
        content=box(self,True,gap=0)
        content.addWidget(self.sidebar())
        self.area=Area()
        content.addWidget(self.area,1)
        self.reveal=None
        self.touched=perf_counter()
        self.plans=deque()    # 等待预先搭建的页面
        self.trash=deque()    # 等待销毁的页面，避开动画
        self.idle=QTimer(self)
        self.idle.timeout.connect(self.spare_time)
        self.idle.start(12)
        self.pending=None
        if self.role=="辅导员":
            self.sync_timer=QTimer(self)
            self.sync_timer.timeout.connect(self.sync_grades)
            self.sync_timer.start(3000)
        self.draw(False)

    def sidebar(self):
        """导航栏只搭一次，切换页面时只移动选中底块。"""
        side=self.side=Side()
        side.setFixedWidth(216)
        side.setProperty("still",True)
        nav=box(side,pad=(14,24,15,18),gap=6)
        nav.addWidget(logo(True),0,Qt.AlignHCenter)
        nav.addSpacing(22)
        self.links=NavLinks([(name,symbol) for name,(symbol,_) in self.sections().items()],self.navigate)
        self.rail=card_scroll(self.links)
        nav.addWidget(self.rail,1)
        self.sync_label=label("",12,WAIT,False,True)
        self.sync_label.hide()
        nav.addWidget(self.sync_label)
        nav.addWidget(button("退出登录",self.win.log_out,"nav","exit"))
        nav.addSpacing(8)
        nav.addWidget(motto(12,GREY))
        return side

    def tell_sync(self,text):
        self.sync_label.setText(text)
        self.sync_label.setVisible(bool(text))

    def pull(self,data):
        """在后台线程读取最新数据，并比较是否有变化。"""
        latest=run(self.win.config,"data",{},self.win.auth)
        return latest,any(latest.get(k)!=data.get(k) for k in ("选课记录","成绩修改记录","permissions","学期","行政班"))

    def sync_grades(self):
        """辅导员端定时读取成绩。动画播放或刚操作过时稍后再读，避免抢占界面。"""
        if not self.isVisible() or self.win.busy or QApplication.activeModalWidget() or clock().busy or perf_counter()-self.touched<.8:
            return
        if self.pending is None:
            self.pending=self.win.pool.submit(self.pull,self.data)
            self.sync_timer.setInterval(150)
            return
        if not self.pending.done():
            return
        job,self.pending=self.pending,None
        self.sync_timer.setInterval(3000)
        try:
            latest,changed=job.result()
        except Exception as exc:
            if isinstance(exc,Problem) and exc.status==401:
                self.win.show_login(str(exc))
                return
            self.tell_sync("同步失败，正在重试")
            return
        self.tell_sync("")
        if changed:
            self.refresh(latest)

    def rows(self,name):
        return self.data.get(name,[])

    def can(self,permission):
        return permission in self.data["permissions"]

    def term_row(self,number):
        return next((t for t in self.rows("学期") if t["学期编号"]==number),None)

    def semester(self,name):
        return [r for r in self.rows(name) if not self.term or name=="学期" or
                r.get("学期编号",self.term)==self.term]

    def enrolled(self):
        return [r for r in self.semester("选课记录") if not r["退课时间"]]

    def sections(self):
        student,teacher,admin=self.role=="学生",self.role=="教师",self.role=="管理员"
        entries=[
            ("概览","home",""),("周课表","calendar","排课记录"),
            ("选课中心" if student else "我的教学班" if teacher else "教学班管理" if admin else "教学班","book","教学班"),
            ("我的成绩" if student else "成绩管理" if teacher else "选课与成绩","chart","选课记录"),
            ("课程评价","star","待评价 课程评价"),
            ("课程统计","chart","课程统计"),
            ("学业报表","chart"," ".join(REPORTS)),
            ("成绩变更","history","成绩修改记录"),
            ("班级统计","list","班级统计"),
            ("人员档案" if admin else "学生名单" if teacher else "班级管理","辅导员","学生 行政班 教师 辅导员 管理员 专业"),
            ("教务管理" if admin else "课程目录","list","课程 课程先修 学期 教室 排课记录" if admin else "课程 课程先修 教室"),
            ("账号与权限","管理员","用户账号 角色 权限 用户角色 角色权限"),("个人中心","user","")
        ]
        groups={}
        for title,symbol,keys in entries:
            tabs=[x for x in keys.split() if x in self.data or (self.can("查看选课") and
                  ((teacher and x=="课程统计") or (self.role=="辅导员" and x in REPORTS)))]
            if tabs or title=="概览" or (title=="个人中心" and self.can("查看个人资料")):
                groups[title]=(symbol,tabs)
        return groups

    def reset(self):
        self.keyword=self.filter=""
        self.roster=self.course=self.klass=self.student=None
        self.shown=60
        self.opened=None
        self.order="学号"
        self.week=1

    def current_semester(self):
        terms=self.rows("学期")
        if not terms:
            return None
        return next((t for t in terms if t["选课开始时间"]<=self.data["now"]),terms[-1])["学期编号"]

    def aim(self,title,tab="",roster=None,course=None,klass=None,student=None,keep_term=False):
        """设定要看的页面，不改动界面。"""
        self.reset()
        if title in ("学业报表","班级统计","成绩变更","课程评价") and title!=self.page and not keep_term:
            self.term=None
        if title!=self.page or course or student or klass:
            self.view="课程" if course else "班级"
        self.page=title
        self.tab=tab
        self.roster,self.course,self.klass,self.student=roster,course,klass,student
        if title=="周课表" or (title=="选课中心" and not self.term):
            self.term=self.current_semester()

    def navigate(self,title,tab="",**place):
        self.links.choose(title,self.isVisible())
        self.links.repaint()   # 先让导航有反应，再准备页面
        self.aim(title,tab,**place)
        self.draw()

    def change_term(self,term):
        place=self.klass,self.student
        self.reset()
        self.klass,self.student=place
        self.term=term
        self.draw()

    # ---- 页面缓存 ----
    def check_state(self):
        """把页面、标签和学期修正到有效值，返回这组状态。"""
        groups=self.sections()
        if self.page not in groups:
            self.page="概览"
        tabs=groups[self.page][1]
        if self.tab not in tabs:
            self.tab=tabs[0] if tabs else ""
        if self.term and not self.term_row(self.term):
            self.term=None
        if self.page=="周课表" and (self.role in ("学生","教师") or self.term is None):
            self.term=self.current_semester()
        return self.now()

    @contextmanager
    def visiting(self,sheet=None):
        """临时切换到另一个页面的状态，结束后恢复。"""
        state,current,names=self.now(),self.sheet,self.names
        if sheet:
            self.sheet=sheet
            self.names={}
            self.recall(sheet.state)
        try:
            yield
        finally:
            self.sheet,self.names=current,names
            self.recall(state)

    def make(self):
        """按当前状态搭一个新页面，放到 self.sheet。"""
        state=self.check_state()
        self.sheet=Page(self.area,state,self.key(state),self.version)
        self.names={}
        self.build()
        self.sheet.align()
        self.sheet.state=self.now()
        return self.sheet

    def now(self):
        return {k:getattr(self,k) for k in STATE}

    def recall(self,state):
        for k,v in state.items():
            setattr(self,k,v)

    def key(self,state):
        return (*state.values(),self.win.width()>1100)

    def settle(self):
        """登录后第一次显示时立即排好版。"""
        self.show()
        QApplication.sendPostedEvents(None,QEvent.LayoutRequest)
        self.show_sheet(self.sheet)
        self.links.place_now()

    def store(self,page):
        """离开的页面留作下次使用，不能复用的稍后销毁。"""
        page.hide()
        if page.version==self.version and page.untouched():
            self.pages[page.key]=page
            self.pages.move_to_end(page.key)
            while len(self.pages)>KEEP:
                self.trash.append(self.pages.popitem(last=False)[1])
        else:
            self.trash.append(page)

    def show_sheet(self,page):
        """显示页面并立即完成排版。"""
        self.area.page=page
        page.setGeometry(self.area.rect())
        page.show()
        for _ in range(2):   # 两侧留白在第一轮排版后才确定
            QApplication.sendPostedEvents(None,QEvent.LayoutRequest)
        if self.reveal:
            self.reveal.raise_()

    def draw(self,animate=True):
        """显示当前状态对应的页面。搭过的直接取用，切换时播放过渡。"""
        self.touched=perf_counter()
        before=self.sheet
        old=None
        if animate and before and self.isVisible() and self.area.width()>100:
            old=self.reveal.frame() if self.reveal else shoot(before)
        if self.reveal:
            self.reveal.finish()
            self.reveal=None
        cover=self.reveal=Reveal(self.area,old) if old else None
        key=self.key(self.check_state())
        page=None
        if before and before.key==key and before.version==self.version and before.untouched():
            page=before
        elif key in self.pages:
            page=self.pages.pop(key)
        if page:
            self.sheet,self.names=page,{}
            self.recall(page.state)
            page.rewind()
        else:
            page=self.make()
        if before and before is not page:
            self.store(before)
        self.show_sheet(page)
        self.links.choose(self.page,bool(cover))
        self.rail.ensureWidgetVisible(self.links.links[self.page],0,8)
        if cover:
            same=before.state["page"]==self.page and before.state["tab"]==self.tab
            def after():
                if self.reveal is cover:
                    self.reveal=None
            cover.begin(page,PAGE,after,light=same)
        self.plan()

    def redraw(self):
        """按最新数据重画当前页面，保留滚动位置和正在输入的搜索框，不播放过渡。"""
        self.touched=perf_counter()
        before=self.sheet
        offset=before.scroll.verticalScrollBar().value() if before.scroll else 0
        typing=before.search.cursorPosition() if before.search and before.search.hasFocus() else None
        if self.reveal:
            self.reveal.finish()
            self.reveal=None
        page=self.make()
        self.show_sheet(page)
        self.links.choose(self.page,False)
        if typing is not None and page.search:
            page.search.setFocus()
            page.search.setCursorPosition(typing)
        if offset and page.scroll:
            self.fill_rows(page,offset+page.scroll.height())
            QApplication.sendPostedEvents(None,QEvent.LayoutRequest)
            page.scroll.verticalScrollBar().setValue(offset)
        before.hide()
        self.trash.append(before)
        self.plan()

    def refresh(self,latest=None):
        try:
            if latest is None:
                self.pending=None
                if self.role=="辅导员":
                    self.sync_timer.setInterval(3000)
            self.data=latest if latest is not None else self.win.db("data")
        except Problem as e:
            Notice(self,"刷新失败："+str(e))
            return
        self.version+=1
        if list(self.sections())!=list(self.links.links):   # 权限变化后导航项可能增减
            self.links=NavLinks([(name,symbol) for name,(symbol,_) in self.sections().items()],self.navigate)
            self.rail.setWidget(self.links)
        self.trash.extend(self.pages.values())
        self.pages.clear()
        self.redraw()

    # ---- 空闲时的准备工作 ----
    def plan(self):
        """排定接下来要预先搭建的页面：当前页的其他标签，然后是导航里的各页。"""
        groups=self.sections()
        self.plans=deque([(self.page,tab) for tab in groups[self.page][1] if tab!=self.tab][:5]+[(name,"") for name in groups if name!=self.page])

    def spare_time(self):
        """每次只做一小步。动画、弹窗和数据库操作期间不做，用户刚操作过时先等一等。"""
        if clock().busy or not self.isVisible() or self.win.busy or QApplication.activeModalWidget():
            return
        if self.sheet.later:
            self.next_rows(self.sheet)
        elif perf_counter()-self.touched<.45:
            return
        elif self.trash:
            page=self.trash.popleft()
            if isValid(page):
                page.deleteLater()
        elif self.plans:
            title,tab=self.plans.popleft()
            with self.visiting():
                self.aim(title,tab)
                key=self.key(self.check_state())
                if key not in self.pages and key!=self.sheet.key and len(self.pages)<KEEP:
                    page=self.make()
                    shoot(page)   # 提前完成排版和字形缓存
                    self.pages[key]=page
        elif perf_counter()-self.touched>1.5 and tidy():
            pass
        elif self.idle.interval()<100:
            self.idle.setInterval(100)
            return
        if self.plans or self.trash or self.sheet.later:
            self.idle.setInterval(12)

    def next_rows(self,page):
        with self.visiting(page):
            if page.later[0]():
                page.later.popleft()

    def fill_rows(self,page,bottom):
        """滚动到还没搭好的位置时，立即补齐到 bottom。"""
        while page.later and page.later[0].top(page)<bottom+200:
            self.next_rows(page)

    def controls(self):
        """右上角的姓名、刷新和学期选择。切页时保持不动。"""
        holder=QWidget()
        holder.setProperty("still",True)
        line=box(holder,True,gap=12)
        name=self.data["me"]["姓名"]
        line.addWidget(avatar(name[:1],34,17))
        line.addWidget(label(name,14,INK,500))
        renew=button("",self.refresh,"round","refresh")
        renew.setToolTip("刷新")
        renew.setAccessibleName("刷新")
        line.addWidget(renew)
        if self.page=="周课表" and self.role in ("学生","教师"):
            term=self.term_row(self.term)
            line.addWidget(label(term_name(term) if term else "暂无学期",14,INK,500))
        elif self.page in ("概览","周课表","学业报表","课程统计","学生名单") or self.tab in ("排课记录","选课记录","课程评价","待评价","班级统计","成绩修改记录","教学班"):
            choices=[(t["学期编号"],term_name(t)) for t in self.rows("学期")]
            if self.page!="周课表":
                choices.insert(0,(None,"全部学期"))
            pick=combo(choices,self.term)
            pick.setMinimumWidth(222)
            line.addWidget(pick)
            pick.activated.connect(lambda _:self.change_term(pick.currentData()))
        return holder

    def build(self):
        """搭建标题区，再由各页面方法填入工具区和内容。"""
        tabs=self.sections()[self.page][1]
        head=Header()
        options=[("已评价" if k=="课程评价" and self.role=="学生" else k,self.tab==k,lambda key=k:self.navigate(self.page,key)) for k in tabs]
        if self.page=="选课与成绩":   # 同一份数据的两种看法，也作为标签显示
            options=[("按"+v,self.view==v,lambda view=v:self.switch_view(view)) for v in ("班级","课程")]
        head.setProperty("tabs",len(options)>1)
        stack=box(head,gap=8)
        top=box(horizontal=True,gap=13)
        top.addWidget(title(self.greeting() if self.page=="概览" else self.page,26))
        top.addStretch()
        top.addWidget(self.controls())
        stack.addLayout(top)
        if len(options)>1:
            line=box(horizontal=True,gap=20)
            for caption,active,fn in options:
                line.addWidget(button(caption,fn,"activeTab" if active else "tab"))
            line.addStretch()
            stack.addLayout(line)
        self.frame.addWidget(head)
        self.frame.addLayout(self.body)
        self.show_page()

    def greeting(self):
        hour=self.data["now"].hour
        return ("早上好" if hour<11 else "中午好" if hour<13 else "下午好" if hour<18 else "晚上好")+"，"+self.data["me"]["姓名"]

    def switch_view(self,view):
        self.reset()
        self.view=view
        self.draw()

    def show_page(self):
        if self.page=="概览":
            self.dashboard()
        elif self.page=="周课表":
            self.schedule()
        elif self.page=="个人中心":
            self.profile()
        else:
            view={"学生":{"选课中心":self.course_market,"我的成绩":self.my_grades,"课程评价":self.reviews},
                  "教师":{"我的教学班":self.my_classes,"成绩管理":self.grade_book,"学生名单":self.class_roster,"课程统计":self.grade_charts,
                         "成绩变更":self.grade_changes},
                  "辅导员":{"教学班":self.section_board,"选课与成绩":self.grades_hub,"学业报表":self.report_page,
                         "班级统计":self.class_stats,"班级管理":self.people,"成绩变更":self.grade_changes},
                  "管理员":{"教学班管理":self.section_board,"选课与成绩":self.grades_hub,"课程评价":self.review_board,"成绩变更":self.grade_changes,
                         "人员档案":self.people,"教务管理":self.affairs,"账号与权限":self.access}
                 }.get(self.role,{}).get(self.page)
            if self.page=="课程目录":
                view=self.catalog
            if self.role=="教师" and not (self.can("查看教学班") and self.can("查看选课")) and self.page not in ("我的教学班","课程目录"):
                view=None
            view() if view else self.plain(self.tab)

    def brief(self,table):
        return BRIEF.get(table,"").split()

    def all_columns(self,sample,table=None):
        columns=[k for k in COLUMNS.get(table or self.tab," ".join(sample)).split() if k in sample and
                 not (self.role=="学生" and k in ("学号","姓名","班级编号"))]
        if self.term is None and "学期编号" in sample and "学期编号" not in columns:
            columns.insert(1,"学期编号")
        return columns

    def display(self,key,value,table=None):
        table=table or self.tab
        if value is None:
            return "待录入" if key=="成绩" else "—"
        if key=="学期编号" and table!="学期":
            t=self.term_row(value)
            if t:
                return term_name(t)
        if key=="星期":
            return "星期"+DAYS[value-1]
        if key=="评分":
            return "★"*value
        if key=="及格率":
            return f"{value:g}%"
        if table in ("用户角色","角色权限"):
            if key not in self.names:   # 一次重画内只查一遍名称
                self.names[key]=dict(self.choices(key) or [])
            return str(self.names[key].get(value,value))
        return str(value)

    def row_actions(self,table,row):
        """一条记录可用的操作，返回 (名称, 函数, 样式)。"""
        found=[]
        def add(title,fn,kind=""):
            found.append((title,fn,kind))
        schema=self.data.get("schema",{})
        if table=="教学班" and self.can("查看选课") and self.role!="学生":
            add("学生名单",lambda:self.show_roster(row))
        if table=="用户账号" and row["用户编号"]!=self.data["me"]["用户编号"]:
            if row["审核状态"]!="已通过" and self.can("审核账号"):
                if row["姓名"]:
                    add("通过审核",lambda:self.account(row,"已通过"),"primary")
                elif row["角色"] in PEOPLE and row["角色"] in schema:
                    add("建档",lambda:self.editor(row["角色"],binding=row),"primary")
                if row["审核状态"]=="待审核":
                    add("驳回",lambda:self.account(row,"未通过"),"danger")
            if self.can("维护账号状态"):
                if row["审核状态"]=="已通过":
                    state="启用" if row["账号状态"]=="禁用" else "禁用"
                    add(state,lambda:self.account(row,state))
                add("重置密码",lambda:self.password(row))
        if table in schema:
            if schema[table][1]:
                add("编辑",lambda:self.editor(table,row),"primary")
            if table not in PEOPLE and not (table=="角色" and row["角色名称"] in PEOPLE):
                link=not schema[table][1]   # 只有主码的关系表，解除关系不影响两端的记录
                add("移除" if link else "删除",lambda:self.delete(row,table),"" if link else "danger")
        return found

    def show_roster(self,row):
        self.term=row["学期编号"]
        page="成绩管理" if self.role=="教师" else "选课与成绩"
        self.navigate(page,roster=row["教学班编号"],course=(row["课程编号"],row["学期编号"]))

    def export_rows(self,name,rows,columns=None,table=None):
        """导出筛选结果。界面只显示主要列，导出仍包含全部字段。"""
        if not rows:
            Notice(self,"没有可导出的数据",WAIT,stay=3500)
            return
        columns=columns or self.all_columns(rows[0],table)
        def safe(v):
            text=str(v)
            return "'"+text if text.lstrip().startswith(("=","+","-","@")) else text
        def write(path):
            with open(path,"w",encoding="utf-8-sig",newline="") as f:
                writer=csv.writer(f)
                writer.writerow(columns)
                for r in rows:
                    writer.writerow([safe(self.display(k,r[k],table) if k!="评分" else r[k]) for k in columns])
        if ExportSheet(self,name,len(rows),write).ask():
            Notice(self,f"已导出 {len(rows)} 条记录",GOOD)

    def details(self,row,table=None):
        if not row:
            return
        table=table or self.tab
        pairs=[(k,self.display(k,v,table)) for k,v in row.items()]
        sections=[]
        if table=="教学班":
            course=next((r for r in self.rows("课程") if r["课程编号"]==row["课程编号"]),{})
            requirements=[r["先修课程"] for r in self.rows("课程先修") if r["当前课程编号"]==row["课程编号"]]
            sections=[("上课安排",[when+(f"（{weeks}）" if weeks else "") for when,weeks in self.meetings(row["教学班编号"])] or ["暂未排课"]),
                      ("先修课程",["、".join(requirements) or "无"]),("课程简介",[course.get("课程简介") or "暂无简介"])]
        name=next((str(row[k]) for k in ("姓名","课程名称","专业名称","角色名称","权限名称","用户名","房间号","班级编号") if row.get(k)),table)
        details(self,table,term_name(row) if table=="学期" else name,pairs,sections)

    def choices(self,k):
        lookup={"用户编号":("用户账号","用户名"),"班级编号":("行政班","班级编号"),
                "专业编号":("专业","专业名称"),"角色编号":("角色","角色名称"),
                "权限编号":("权限","权限名称"),"教师编号":("教师","姓名"),
                "辅导员编号":("辅导员","姓名"),"课程编号":("课程","课程名称")}
        if k in lookup:
            table,name=lookup[k]
            return [(r[k],r[k] if name==k else f"{r[name]}（{r[k]}）") for r in self.rows(table)]
        if k.endswith("课程编号"):
            return self.choices("课程编号")
        if k=="教学班编号":
            return [(r[k],join(f"{r['课程名称']}（{r['班级编号']}）",r["教师"],term_name(self.term_row(r["学期编号"]))))
                    for r in self.rows("教学班")]
        if k=="学期编号":
            return [(r[k],term_name(r)) for r in self.rows("学期")]
        if k=="教室编号":
            return [(r[k],f"{r['教学楼']} {r['房间号']}（{r['座位数']} 座）") for r in self.rows("教室")]
        if k=="星期":
            return [(i+1,"星期"+day) for i,day in enumerate(DAYS)]
        if k=="性别":
            return [("男","男"),("女","女")]
        if k=="学期序号":
            return [(1,"第一学期"),(2,"第二学期")]

    def save_form(self,dlg,action,extra=None):
        if dlg.run(lambda fields:self.win.db(action,{**fields,**(extra or {})})):
            self.refresh()
            return True
        return False

    def editor(self,table,row=None,binding=None,preset=None):
        pk,cols,auto=self.data["schema"][table]
        keys=pk.split()
        op="编辑" if row else "新增"
        info=""
        if not row and table in PEOPLE:
            info=f"为 {binding['用户名']} 建立人员档案，保存后请审核。" if binding else ""
        if table=="排课记录" and not row:
            info="填写截止周可连续排课。任何一周有冲突，整批都不会保存。"
        if table=="教学班":
            info="已有学生选课，班级不能更改。" if row and row["已选人数"] else ""
        dlg=EntryForm(self,op+table,info)
        if not row and not binding and table in PEOPLE:
            dlg.add("用户名")
            dlg.add("密码")
            dlg.add("确认密码")
        for key in ([] if auto and not row else keys)+cols.split():
            locked=bool(row) and ((key in keys and (table!="排课记录" or key=="教学班编号")) or
                (table=="教学班" and (key in ("课程编号","教师编号","学期编号") or key=="班级编号" and row["已选人数"])) or
                (table=="角色" and row["角色名称"] in PEOPLE and key=="角色名称"))
            ref=not (key in keys and len(keys)==1)
            choices=self.choices(key) if ref else None
            initial=row[key] if row else preset[key] if preset and key in preset else self.term if key=="学期编号" else None
            dlg.add(key,initial,choices,locked)
        if table=="排课记录" and not row:
            dlg.add("截止周",optional=True)
        extra={"表":table,"操作":op,"原记录":row}
        if binding:
            extra["用户编号"]=binding["用户编号"]
        self.save_form(dlg,"maintain",extra)

    def execute(self,heading,detail,action,body,word="确认",danger=False):
        if not confirm(self,heading,detail,word,danger):
            return
        try:
            self.win.db(action,body)
            self.refresh()
        except Problem as e:
            Notice(self,word+"失败："+str(e))

    def delete(self,row,table=None):
        table=table or self.tab
        keys=self.data["schema"][table][0].split()
        names=[k for k in ("课程名称","班级编号","先修课程","专业名称","教学楼","房间号","权限名称","角色名称") if row.get(k) and k not in keys]
        text="\n".join(k+"　"+self.display(k,row[k],table) for k in keys+names)
        word="删除" if self.data["schema"][table][1] else "移除"
        self.execute(f"{word}这条{table}？",text,"maintain",
                     {"表":table,"操作":"删除","原记录":row},word,True)

    def enroll(self,row,drop):
        note=""
        mine=self.data["me"].get("班级编号")
        if drop and mine and mine!=row["班级编号"]:
            note="\n\n这不是你所在班级的教学班，退课后不能再选。"
        self.execute("确认"+("退课" if drop else "选课"),
            join(row["课程名称"],row["班级编号"],row["教师"])+note,
            "drop" if drop else "enroll",{"教学班编号":row["教学班编号"]},"退课" if drop else "选课",drop)

    def grade(self,row):
        old=row["成绩"]
        dlg=EntryForm(self,"录入成绩" if old is None else "修改成绩",
                      join(row["课程名称"],f"{row['姓名']}（{row['学号']}）")+"\n请输入 0 至 100 的整数")
        dlg.add("成绩",old)
        if old is not None:
            dlg.add("修改原因")
        self.save_form(dlg,"grade",{"学号":row["学号"],"教学班编号":row["教学班编号"],"原成绩":old})

    def review(self,row):
        dlg=EntryForm(self,f"评价《{row['课程名称']}》","只能提交一次，提交后不能修改，也不能再退课。","提交评价")
        dlg.add("评分",choices=[(i,"★"*i+f"   {i} 分") for i in range(5,0,-1)])
        dlg.add("评价内容")
        if self.save_form(dlg,"review",{"教学班编号":row["教学班编号"]}) and self.page=="课程评价":
            self.navigate("课程评价","课程评价")

    def account(self,row,op):
        self.execute("修改账号状态",f"将账号 {row['用户名']} 改为「{op}」？",
                     "account",{"用户编号":row["用户编号"],"操作":op},"确认",op in ("禁用","未通过"))

    def contact(self,row):
        dlg=EntryForm(self,f"修改联系方式（{row['姓名']}）")
        for key in ("联系电话","邮箱"):
            if key in row:
                dlg.add(key,row[key])
        self.save_form(dlg,"contact",{"学号":row["学号"]} if self.tab=="学生" else {})

    def password(self,row=None):
        dlg=EntryForm(self,f"重置密码（{row['用户名']}）" if row else "修改密码")
        if not row:
            dlg.add("原密码")
        dlg.add("新密码")
        dlg.add("确认密码")
        if row:
            self.save_form(dlg,"account",{"操作":"重置密码","用户编号":row["用户编号"]})
        elif dlg.run(lambda d:self.win.db("password",d)):
            self.win.show_login("密码已更新，请重新登录",GOOD)

