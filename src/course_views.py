"""学生端和教师端的分层页面，由 Workspace 混入使用。"""
from collections import Counter,defaultdict
from time import perf_counter

from native_ui import (Badge,Canvas,Card,CardGrid,Donut,Elided,Flow,GradeBars,Surface,Trend,actions_row,avatar,box,button,card_scroll,chips,
                       class_badge,combo,dot,figure,icon,icon_tile,join,label,meter,panel,pill,tag,term_name,title,
                       BAD,BAND_COLORS,COLORS,DAYS,GOOD,GREY,INK,PURPLE,SERIES,TEXT,WAIT)
from PySide6.QtCore import QPoint,Qt
from PySide6.QtWidgets import QGridLayout,QLineEdit,QWidget
from shiboken6 import isValid
from dialogs import details
from reports import pending_students, reports

FIRST=16   # 名单先搭的行数，约一屏，其余在空闲时补齐
ROW=52     # 名单每行的高度
BAND_NAMES=("优秀  90–100","良好  80–89","中等  70–79","及格  60–69","不及格  0–59")


def bands(scores):
    """按优秀、良好、中等、及格、不及格的顺序统计人次。"""
    counts=Counter(min(4,max(0,9-s//10)) for s in scores)
    return [counts[i] for i in range(5)]


# 课表和课程标记的浅底色与同色系深字。
TINTS=(("#f3e3f0","#5a1a52"),("#e1f3ef","#0b5a4d"),("#fbeed8","#6e4508"),("#e9e6fa","#3f3486"),("#fbe6ea","#7a1f34"))


def course_mark(name,size=38):
    """课程首字方块，颜色与课表一致。"""
    back,ink=TINTS[sum(map(ord,name))%5]
    w=Badge(name[:1],17,ink,back)
    w.setFixedSize(size,size)
    return w


def spans(numbers):
    """[1,2,3,7] 写成 1–3、7。"""
    parts=[]
    for n in sorted(set(numbers)):
        if parts and parts[-1][1]==n-1:
            parts[-1][1]=n
        else:
            parts.append([n,n])
    return "、".join(str(a) if a==b else f"{a}–{b}" for a,b in parts)


def divider(vertical=False):
    line=panel("divider")
    line.setFixedWidth(1) if vertical else line.setFixedHeight(1)
    return line


class RestRows:
    """名单尚未搭好的部分。先用同样高的空白占位，再一批批补上，滚动条长度不变。"""
    STEP=6

    def __init__(self,stack,rows,build):
        self.stack,self.rows,self.build=stack,list(rows),build
        self.made=0
        self.base=None
        self.gap=QWidget()
        self.gap.setFixedHeight(ROW*len(self.rows))
        stack.addWidget(self.gap)

    def top(self,page):
        """空白部分在页面中的起点。"""
        if not isValid(self.gap):
            return 0
        if self.base is None:
            self.base=self.gap.mapTo(page.scroll.widget(),QPoint()).y()-ROW*self.made
        return self.base+ROW*self.made

    def __call__(self):
        """补一批，返回是否已全部补完。"""
        if not isValid(self.gap):
            return True
        at=self.stack.indexOf(self.gap)
        batch,self.rows=self.rows[:self.STEP],self.rows[self.STEP:]
        for i,r in enumerate(batch):
            row=self.build(r)
            self.stack.insertWidget(at+i,row)
            row.show()   # 快速滚动时立即可见
        self.made+=len(batch)
        self.gap.setFixedHeight(ROW*len(self.rows))
        if not self.rows:
            self.stack.removeWidget(self.gap)
            self.gap.deleteLater()
        return not self.rows


class CourseViews:
    def dashboard(self):
        selected=self.enrolled()
        grades=[r["成绩"] for r in selected if r["成绩"] is not None]
        holder=QWidget()
        rows=box(holder,gap=18)
        line=box(horizontal=True,gap=16)
        for i,(name,value,symbol) in enumerate(self.key_figures(selected,grades)):   # 第一个数字最大
            card=panel()
            part=box(card,True,pad=(18,18,16,18),gap=6)
            pair=box(gap=3)
            pair.addWidget(label(name,13,GREY))
            pair.addWidget(figure(value,38 if i==0 else 28,PURPLE if i==0 else INK))
            pair.setAlignment(Qt.AlignVCenter)
            part.addLayout(pair,1)
            part.addWidget(icon_tile(symbol,38),0,Qt.AlignTop)
            line.addWidget(card,6 if i==0 else 5)
        rows.addLayout(line)
        grid=box(horizontal=True,gap=18)
        rows.addLayout(grid)
        grid.addWidget(self.class_overview(selected) if self.role=="辅导员" else self.course_summary(selected),3)
        grid.addWidget(self.attention(selected) if self.role in ("辅导员","管理员") else self.reminders(selected),2)
        if grades:
            charts=box(horizontal=True,gap=18)
            charts.addWidget(self.trend(),3)
            charts.addWidget(self.distribution(grades),2)
            rows.addLayout(charts)
        rows.addStretch()
        self.scroll_area(holder)

    def key_figures(self,selected,grades,personal=False):
        """四个关键数字，返回 (名称, 数值, 图标)。personal 表示只统计一名学生。"""
        passed=sum(r["学分"] for r in selected if (r["成绩"] or 0)>=60)
        people=len({x["学号"] for x in selected})
        average=("平均成绩",f"{sum(grades)/len(grades):.1f}" if grades else "—","chart")
        if personal or self.role=="学生":
            return [average,("已获学分",f"{float(passed):g}","学生"),("已选课程",len(selected),"book"),
                    ("待录成绩",len(selected)-len(grades),"edit")]
        last={"教师":("待录学生人数",pending_students(selected),"edit"),
              "管理员":("待审核账号",sum(r["审核状态"]=="待审核" for r in self.rows("用户账号")),"管理员")
             }.get(self.role,("待录成绩",len(selected)-len(grades),"edit"))
        return [average,("学生人数",people,"辅导员"),("教学班",len(self.semester("教学班")),"book"),last]

    def figures(self,selected,grades,personal=False):
        return self.strip(self.key_figures(selected,grades,personal))

    def strip(self,items):
        """一行关键数字。items 为 (名称, 数值, 图标)，图标可为空。"""
        card=panel()
        line=box(card,True,pad=(12,18,12,16),gap=0)
        for i,(name,value,symbol) in enumerate(items):
            if i:
                line.addWidget(divider(True))
            part=box(horizontal=True,pad=(16,0,10,0),gap=13)
            pair=box(gap=2)
            words=isinstance(value,str) and value!="—" and not any(c.isdigit() for c in value)
            pair.addWidget(title(value,22) if words else figure(value,34 if i==0 else 26,PURPLE if i==0 else INK))
            pair.addWidget(label(name,13,GREY))
            pair.setAlignment(Qt.AlignBottom)
            part.addLayout(pair,1)
            if symbol:
                part.addWidget(icon_tile(symbol,36),0,Qt.AlignVCenter)
            line.addLayout(part,6 if i==0 else 5)
        return card

    def heading(self,text,link="",target=None):
        line=box(horizontal=True)
        name=title(text,17)
        name.setFixedHeight(32)
        line.addWidget(name)
        line.addStretch()
        if target:
            line.addWidget(button(link,lambda:self.navigate(target),"link"))
        return line

    def course_summary(self,selected):
        personal=self.role=="学生"
        card=panel()
        stack=box(card,pad=(22,16,22,18),gap=13)
        target=next((k for k,(_,a) in self.sections().items() if "选课记录" in a),None)
        stack.addLayout(self.heading("我的课程" if personal else "录分进度","查看全部  ›",target))
        if personal:
            items=[(r["课程名称"],r["教师"],r["成绩"]) for r in selected]
        else:
            groups={}
            for r in selected:
                groups.setdefault((r["课程编号"],r["课程名称"]),[]).append(r)
            items=[(name,f"{len({r['教学班编号'] for r in rows})} 个教学班",rows) for (_,name),rows in groups.items()]
        if not items:
            stack.addWidget(label("暂无课程",14,GREY,False,True))
        for name,note,value in items[:5]:
            line=box(horizontal=True,gap=12)
            line.addWidget(course_mark(name))
            words=box(gap=1)
            words.addWidget(Elided(name,14,INK,True))
            words.addWidget(label(note,12,GREY))
            line.addLayout(words,1)
            if personal:
                line.addWidget(label("待录入" if value is None else f"{value} 分",14 if value is not None else 13,
                                     GREY if value is None else BAD if value<60 else INK,value is not None))
            else:
                done=sum(r["成绩"] is not None for r in value)
                line.addWidget(meter(done,len(value),90),0,Qt.AlignVCenter)
                count=label(f"{done}/{len(value)}",13,GREY)
                count.setMinimumWidth(50)
                count.setAlignment(Qt.AlignRight|Qt.AlignVCenter)
                line.addWidget(count)
            stack.addLayout(line)
        if len(items)>5:
            stack.addWidget(label(f"还有 {len(items)-5} 门",12,GREY))
        stack.addStretch()
        return card

    def reminders(self,selected):
        """只列出现在需要处理的事。"""
        now=self.data["now"]
        def left(moment):
            days=(moment.date()-now.date()).days
            return f"{moment:%m 月 %d 日}截止，"+(f"还有 {days} 天" if days else "就在今天")
        notes=[]
        t=self.term_row(self.term) or self.term_row(self.current_semester())
        if self.role=="学生":
            waiting=len(self.semester("待评价"))
            if waiting and "课程评价" in self.sections():
                notes.append((f"{waiting} 门课程待评价","","去评价","课程评价"))
            if t and t["开放"]:
                notes.append(("选课开放中",left(t["选课截止时间"]),"去选课","选课中心"))
        else:
            waiting=sum(r["成绩"] is None for r in selected)
            if waiting and t:
                notes.append((f"{waiting} 条成绩待录入",left(t["成绩截止时间"]) if t["可录分"] else "本学期录分已截止",
                              "去录入" if t["可录分"] else "去查看","成绩管理"))
        return self.notice_card("待办提醒",[(title,detail,action,lambda p=page:self.navigate(p)) for title,detail,action,page in notes])

    def notice_card(self,caption,notes,blank="暂时没有需要处理的事"):
        """提醒卡片。notes 为 (标题, 说明, 按钮文字, 函数)。"""
        card=panel()
        stack=box(card,pad=(22,16,22,18),gap=13)
        stack.addLayout(self.heading(caption))
        for title,detail,action,fn in notes:
            line=box(horizontal=True,gap=12)
            words=box(gap=1)
            words.addWidget(Elided(title,14,INK,True))
            if detail:
                words.addWidget(Elided(detail,12,WAIT))
            line.addLayout(words,1)
            line.addWidget(button(action,fn,"soft"))
            stack.addLayout(line)
        if not notes:
            stack.addWidget(label(blank,13,GREY))
        stack.addStretch()
        return card

    def distribution(self,grades):
        card=panel()
        graph=box(card,pad=(22,16,22,18),gap=8)
        graph.addLayout(self.heading("成绩分布"))
        counts=bands(grades)
        graph.addWidget(Donut(counts))
        for i,text in enumerate(BAND_NAMES):
            line=box(horizontal=True)
            line.addWidget(dot(BAND_COLORS[i]))
            line.addWidget(label(text,13,GREY))
            line.addStretch()
            line.addWidget(label(counts[i],13,INK,True))
            graph.addLayout(line)
        graph.addStretch()
        return card

    def trend(self,rows=None):
        card=panel()
        stack=box(card,pad=(22,16,22,18))
        row=self.heading("学期成绩趋势")
        for name,color in (("平均成绩",PURPLE),("及格率",COLORS[1])):
            row.addWidget(dot(color))
            row.addWidget(label(name,13,GREY))
            row.addSpacing(8)
        stack.addLayout(row)
        series=[(term_name(t),[r["成绩"] for r in (self.rows("选课记录") if rows is None else rows) if r["学期编号"]==t["学期编号"]
                                 and not r["退课时间"] and r["成绩"] is not None]) for t in reversed(self.rows("学期"))]
        scroll=card_scroll(Trend(series))
        scroll.setMinimumHeight(215)
        stack.addWidget(scroll,1)
        return card

    # ---- 周课表 ----
    def schedule(self):
        mine={r["教学班编号"] for r in self.enrolled()}
        items=[x for x in self.rows("排课记录") if x["学期编号"]==self.term
               and (self.role!="学生" or x["教学班编号"] in mine)]
        maximum=max((x["教学周"] for x in items),default=1)
        self.week=min(max(1,self.week),maximum)
        def jump(value):
            self.week=value
            self.draw()
        bar=box(horizontal=True)
        self.shelf().addLayout(bar)
        bar.addWidget(title({"辅导员":"所带学生课程","管理员":"全校课程"}.get(self.role,"我的课程"),17))
        if not items:
            bar.addWidget(label("本学期暂无课程" if self.term==self.current_semester() else "所选学期暂无课程",13,GREY))
        bar.addStretch()
        before=button("上一周",lambda:jump(self.week-1))
        before.setEnabled(self.week>1)
        bar.addWidget(before)
        week=combo([(n,f"第 {n} 周") for n in range(1,maximum+1)],self.week)
        week.activated.connect(lambda _:jump(week.currentData()))
        bar.addWidget(week)
        after=button("下一周",lambda:jump(self.week+1))
        after.setEnabled(self.week<maximum)
        bar.addWidget(after)

        board=panel()
        grid=QGridLayout(board)
        grid.setContentsMargins(14,14,14,16)
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(12)
        days=7 if any(x["星期"]>5 for x in items) else 5
        blocks=max(5,(max((x["结束节次"] for x in items),default=1)+1)//2)
        for d in range(1,days+1):
            head=Badge("星期"+DAYS[d-1],14,TEXT,"#f7f7f9",8,500,(0,8))
            grid.addWidget(head,0,d)
            grid.setColumnStretch(d,1)
        for b in range(blocks):
            grid.addWidget(label(f"{b*2+1}–{b*2+2}",13,GREY,500,True),b+1,0)
            grid.setRowMinimumHeight(b+1,88)
        for d in range(1,days+1):
            free=set(range(blocks))
            today=sorted((x for x in items if x["教学周"]==self.week and x["星期"]==d),key=lambda x:x["开始节次"])
            groups=[]   # 占用同一时段的课放在同一格
            for x in today:
                first,last=(x["开始节次"]-1)//2,(x["结束节次"]-1)//2
                if groups and first<=groups[-1][1]:
                    groups[-1][1]=max(last,groups[-1][1])
                    groups[-1][2].append(x)
                else:
                    groups.append([first,last,[x]])
            for first,last,lessons in groups:
                free-=set(range(first,last+1))
                grid.addWidget(self.lessons(lessons),first+1,d,last-first+1,1)
            for b in free:
                grid.addWidget(panel("blank"),b+1,d)
        for b in range(blocks):
            grid.setRowStretch(b+1,1)
        self.scroll_area(board)

    def lessons(self,items):
        """一格内的课程。课多时只显示前三门，其余点开查看。"""
        holder=QWidget()
        stack=box(holder,gap=6)
        crowded=len(items)>1
        for x in items[:3]:
            back,ink=TINTS[sum(map(ord,x["课程名称"]))%5]
            where=f"{x['教学楼']} {x['房间号']}"
            when=f"第 {x['开始节次']}–{x['结束节次']} 节"
            card=Surface("blank",back)
            card.setToolTip(f"{x['课程名称']}  {x['班级编号']}\n{x['教师']}\n{when}  {where}")
            part=box(card,pad=(10,8,8,8),gap=3)
            if crowded:
                part.addWidget(Elided(x["课程名称"],13,ink,True))
                part.addWidget(Elided(join(x["班级编号"],where),12,ink))
            else:
                name=label(x["课程名称"],14,ink,True)
                name.setWordWrap(True)
                part.addWidget(name)
                part.addWidget(Elided(where,12,ink))
                for text in ((join(x["教师"],x["班级编号"]),) if self.win.width()>1100 else (x["教师"],x["班级编号"])):
                    part.addWidget(Elided(text,12,ink))
                if x["结束节次"]-x["开始节次"]!=1 or x["开始节次"]%2==0:
                    part.addWidget(label(when,12,ink))
            part.addStretch()
            stack.addWidget(card,1)
        if len(items)>3:
            stack.addWidget(button(f"共 {len(items)} 门，查看全部",lambda:self.lesson_sheet(items),"link"))
        return holder

    def lesson_sheet(self,items):
        details(self,"周课表",f"星期{DAYS[items[0]['星期']-1]}，第 {self.week} 周",[],
                [(f"{x['课程名称']}（{x['班级编号']}）",[join(x["教师"],f"第 {x['开始节次']}–{x['结束节次']} 节",f"{x['教学楼']} {x['房间号']}")]) for x in items])

    # ---- 公共部分 ----
    def scroll_area(self,content):
        page=self.sheet
        page.scroll=card_scroll(Canvas(content))
        page.scroll.verticalScrollBar().valueChanged.connect(lambda value:self.scrolled(page,value))
        page.frame.addWidget(page.scroll,1)
        return self.scroll

    def scrolled(self,page,value):
        self.touched=perf_counter()
        if page.later:
            self.fill_rows(page,value+page.scroll.height())

    def meetings(self,section):
        """教学班的上课安排，相同时间地点的教学周合并。"""
        times=defaultdict(list)
        for r in self.rows("排课记录"):
            if r["教学班编号"]==section:
                times[(r["星期"],r["开始节次"],r["结束节次"],r["教学楼"],r["房间号"])].append(r["教学周"])
        return [(join(f"周{DAYS[d-1]} {a}–{b} 节",f"{hall} {room}"),f"第 {spans(weeks)} 周")
                for (d,a,b,hall,room),weeks in sorted(times.items())]

    def search_box(self,hint):
        """输入时只重画列表，不重建搜索框，避免打断输入。"""
        w=QLineEdit(self.keyword)
        w.setPlaceholderText(hint)
        w.setClearButtonEnabled(True)
        w.addAction(icon("search"),QLineEdit.LeadingPosition)
        w.setMinimumWidth(150)
        w.setMaximumWidth(260)
        return w

    def shelf(self):
        """放搜索、筛选、排序和导出的白色工具区，同一页面只有一块。"""
        if self.rack is None:
            card=panel()
            self.rack=box(card,pad=(14,11,14,11),gap=10)
            self.body.addWidget(card)
        return self.rack

    def listing(self,tools,fill,hint):
        """工具行加可滚动列表。fill(关键字) 返回列表控件。"""
        search=self.search_box(hint)
        tools.addWidget(search,1)
        self.shelf().addLayout(tools)
        self.fill_area(search,fill)

    def fill_area(self,search,fill):
        page=self.sheet
        page.search=search
        holder=QWidget()
        stack=box(holder,gap=14)
        self.scroll_area(holder)
        def show(text):
            self.keyword=text
            page.room=FIRST
            page.later.clear()
            while stack.count():
                item=stack.takeAt(0)
                if item.widget():
                    item.widget().hide()
                    item.widget().deleteLater()
            for w in fill(text.strip().casefold()):
                stack.addWidget(w)
            stack.addStretch(1)
        search.textChanged.connect(show)
        show(self.keyword)

    def pick_filter(self,value):
        self.filter=value
        self.draw()

    def empty(self,text):
        card=panel()
        box(card,pad=36).addWidget(label(text,14,GREY,False,True))
        return card

    # ---- 学生端 ----
    def enroll_state(self,row):
        """返回 (状态文字, 可执行的操作)。操作为 选课、退课 或空。"""
        t=self.term_row(row["学期编号"])
        active=next((e for e in self.rows("选课记录") if e["教学班编号"]==row["教学班编号"] and not e["退课时间"]),None)
        if active:
            reviewed=any(x["教学班编号"]==row["教学班编号"] for x in self.rows("课程评价"))
            drop=self.can("办理退课") and t["开放"] and not reviewed and active["成绩"] is None
            return "已选","退课" if drop else ""
        if not t["开放"]:
            return "未开放",""
        if row["已选人数"]>=row["选课容量"]:
            return "已满",""
        return "可选","选课" if self.can("办理选课") else ""

    def course_market(self):
        t=self.term_row(self.term)
        if t:
            state="选课开放中" if t["开放"] else "当前不在选课时间"
            when=box(horizontal=True,gap=10)
            when.addWidget(pill(state,GOOD if t["开放"] else GREY))
            when.addWidget(label(f"{t['选课开始时间']:%Y-%m-%d %H:%M} 至 {t['选课截止时间']:%Y-%m-%d %H:%M}",13,GREY))
            when.addStretch()
            self.shelf().addLayout(when)
        rows=[(r,*self.enroll_state(r)) for r in self.semester("教学班")]
        kinds=[("","全部"),("可选","可选"),("已选","已选")]
        tools=chips([(k,f"{name} {sum(not k or s==k for _,s,_ in rows)}") for k,name in kinds],self.filter,self.pick_filter)
        def fill(query):
            found=[x for x in rows if (not self.filter or x[1]==self.filter) and
                   any(query in str(x[0][k]).casefold() for k in ("课程名称","教师","课程编号"))]
            return [CardGrid([self.market_card(*x) for x in found])] if found else [
                self.empty("没有符合条件的课程" if rows else "本班这个学期暂无可选课程")]
        self.listing(tools,fill,"搜索课程或教师")

    def market_card(self,row,state,action):
        card=Card(lambda:self.details(row))
        stack=box(card,pad=(18,16,18,16),gap=8)
        top=box(horizontal=True,gap=12)
        top.addWidget(course_mark(row["课程名称"]))
        top.addWidget(Elided(row["课程名称"],17,INK,True),1)
        if state=="已选" or not action:
            top.addWidget(pill(state,GOOD if state=="已选" else BAD if state=="已满" else GREY))
        stack.addLayout(top)
        note=join(row["教师"],row["班级编号"],f"{float(row['学分']):g} 学分",None if self.term else term_name(self.term_row(row["学期编号"])))
        stack.addWidget(Elided(note,13,GREY))
        for when,weeks in self.meetings(row["教学班编号"])[:3] or [("暂未排课","")]:
            stack.addWidget(Elided(when+(f"（{weeks}）" if weeks else ""),12,INK))
        stack.addStretch()
        bottom=box(horizontal=True,gap=10)
        bottom.addStrut(38)
        bottom.addWidget(meter(row["已选人数"],row["选课容量"]),1,Qt.AlignVCenter)
        bottom.addWidget(label(f"{row['已选人数']}/{row['选课容量']} 人",12,GREY))
        if action:
            bottom.addWidget(button(action,lambda:self.enroll(row,action=="退课"),"primary" if action=="选课" else "danger"))
        stack.addLayout(bottom)
        return card

    def my_grades(self):
        self.grade_sheet(self.semester("选课记录"),"我的成绩",self.rows("选课记录"))

    def grade_sheet(self,records,name,history):
        """一名学生的成绩单。history 为全部学期的记录，用于趋势图。"""
        active=[r for r in records if not r["退课时间"]]
        grades=[r["成绩"] for r in active if r["成绩"] is not None]
        tests={"":lambda r:not r["退课时间"],"已录入":lambda r:r["成绩"] is not None,
               "待录入":lambda r:r["成绩"] is None and not r["退课时间"],
               "不及格":lambda r:r["成绩"] is not None and r["成绩"]<60,"已退":lambda r:bool(r["退课时间"])}
        options=[(k,f"{k or '全部'} {sum(map(test,records))}") for k,test in tests.items() if not k or any(map(test,records))]
        if self.filter not in dict(options):
            self.filter=""
        tools=chips(options,self.filter,self.pick_filter)
        if len(options)>(4 if self.win.width()>1100 else 3):   # 筛选项放不下时单独占一行
            self.shelf().addLayout(tools)
            tools=box(horizontal=True,gap=8)
            tools.addStretch()
        tools.addWidget(button("导出 CSV",lambda:self.export_rows(name,[r for r in records if tests[self.filter](r)],table="选课记录"),"","down"))
        def fill(query):
            yield self.figures(active,grades,True)
            found=[r for r in records if tests[self.filter](r) and any(query in str(r[k]).casefold() for k in ("课程名称","教师"))]
            for t in self.rows("学期"):
                part=[r for r in found if r["学期编号"]==t["学期编号"]]
                if part:
                    yield self.section_line(term_name(t),f"{len(part)} 门")
                    yield CardGrid([self.score_card(r) for r in part],240)
            if not found:
                yield self.empty("没有符合条件的成绩")
            if grades and not query and not self.filter:
                charts=QWidget()
                line=box(charts,True,gap=14)
                line.addWidget(self.trend(history),3)
                line.addWidget(self.distribution(grades),2)
                yield charts
        self.listing(tools,fill,"搜索课程或教师")

    def score_card(self,row):
        card=Card(lambda:self.details(row,"选课记录"))
        line=box(card,True,pad=(16,13,16,13),gap=10)
        line.addWidget(course_mark(row["课程名称"]))
        words=box(gap=2)
        words.addWidget(Elided(row["课程名称"],15,INK,True))
        words.addWidget(Elided(join(row["教师"],f"{float(row['学分']):g} 学分"),12,GREY))
        line.addLayout(words,1)
        score=row["成绩"]
        if row["退课时间"]:
            line.addWidget(pill("已退"))
        elif score is None:
            line.addWidget(pill("待录入",WAIT))
        else:
            pair=box(gap=0)
            pair.addWidget(label(score,26,BAD if score<60 else PURPLE,True,digits=True))
            if score<60:
                pair.addWidget(label("不及格",11,BAD))
            line.addLayout(pair)
        return card

    def reviews(self):
        waiting=self.tab=="待评价"
        rows=self.semester(self.tab)
        tools=box(horizontal=True)
        tools.addWidget(label(f"共 {len(rows)} 门待评价" if waiting else f"共 {len(rows)} 条评价",13,GREY))
        tools.addStretch()
        def fill(query):
            found=[r for r in rows if any(query in str(r.get(k) or "").casefold() for k in ("课程名称","教师","评价内容"))]
            return [CardGrid([self.review_card(r,waiting) for r in found])] if found else [
                self.empty("没有待评价的课程" if waiting and not query else "没有符合条件的评价")]
        self.listing(tools,fill,"搜索课程")

    def review_card(self,row,waiting):
        card=Card(None if waiting else lambda:self.details(row))
        stack=box(card,pad=(18,15,18,15),gap=6)
        top=box(horizontal=True,gap=12)
        top.addWidget(course_mark(row["课程名称"]))
        top.addWidget(Elided(row["课程名称"],17,INK,True),1)
        stack.addLayout(top)
        term=term_name(self.term_row(row["学期编号"]))
        if waiting:
            stack.addWidget(Elided(join(row["教师"],term),12,GREY))
            stack.addWidget(button("评价课程",lambda:self.review(row),"soft"),0,Qt.AlignLeft)
        else:
            stars=box(horizontal=True,gap=8)
            stars.addWidget(label("★"*row["评分"]+"☆"*(5-row["评分"]),16,"#b8740f"))
            stars.addWidget(label(f"{row['评分']} 分",13,GREY))
            stars.addStretch()
            stack.addLayout(stars)
            stack.addWidget(Elided(row["评价内容"] or "未填写文字评价",13,INK))
            stack.addWidget(Elided(f"{term}（{row['评价时间']:%Y-%m-%d}）",12,GREY))
        stack.addStretch()
        return card

    # ---- 教师端 ----
    def teaching(self):
        """按 (课程编号, 学期编号) 归组的任课教学班，组内按班级编号排序。"""
        groups={}
        for r in sorted(self.semester("教学班"),key=lambda r:(-r["学期编号"],r["课程名称"],r["班级编号"])):
            groups.setdefault((r["课程编号"],r["学期编号"]),[]).append(r)
        return groups

    def members(self,sections):
        ids={r["教学班编号"] for r in sections}
        return [r for r in self.enrolled() if r["教学班编号"] in ids]

    def course_title(self,key,sections):
        """看全部学期时，课程名后面带上学期。"""
        name=sections[0]["课程名称"]
        return name if self.term else f"{name}（{term_name(self.term_row(key[1]))}）"

    def no_courses(self):
        self.body.addWidget(self.empty("所选学期暂无课程"))
        self.body.addStretch()

    def open_class(self,page,row):
        self.navigate(page,roster=row["教学班编号"],course=(row["课程编号"],row["学期编号"]))

    def pick_course(self,key):
        self.course,self.roster=key,None
        self.keyword=self.filter=""
        self.draw()

    def pick_section(self,number):
        self.roster=number
        self.keyword=self.filter=""
        self.draw()

    def choose_section(self,progress=None):
        """先选课程，再选教学班。返回选中的教学班，尚未选课程时画出课程卡片并返回空。
        progress(教学班列表) 返回 (完成数, 总数, 说明)，默认显示录分进度。"""
        groups=self.teaching()
        if not groups:
            self.no_courses()
            return None
        if self.course not in groups:
            self.course=next(iter(groups)) if len(groups)==1 else None
        if self.course is None:
            cards=[]
            for key,sections in groups.items():
                card=Card(lambda k=key:self.pick_course(k))
                stack=box(card,pad=(18,16,18,16),gap=8)
                top=box(horizontal=True,gap=12)
                top.addWidget(course_mark(sections[0]["课程名称"]))
                top.addWidget(Elided(sections[0]["课程名称"],17,INK,True),1)
                stack.addLayout(top)
                stack.addWidget(Elided(term_name(self.term_row(key[1])),12,GREY))
                people=self.members(sections)
                done,total,word=progress(sections) if progress else (sum(r["成绩"] is not None for r in people),len(people),"已录")
                stack.addWidget(label(join(f"{len(sections)} 个教学班",f"{len(people)} 名学生"),13,INK))
                line=box(horizontal=True,gap=10)
                line.addWidget(meter(done,total),1,Qt.AlignVCenter)
                line.addWidget(label(f"{word} {done}/{total}",12,GREY))
                stack.addLayout(line)
                cards.append(card)
            holder=QWidget()
            stack=box(holder)
            stack.addWidget(CardGrid(cards))
            stack.addStretch(1)
            self.scroll_area(holder)
            return None
        sections=groups[self.course]
        if self.roster not in {r["教学班编号"] for r in sections}:
            self.roster=sections[0]["教学班编号"]
        line=box(horizontal=True,gap=10)
        if len(groups)>1:
            line.addWidget(button("‹  全部课程",lambda:self.pick_course(None),"soft"))
        line.addWidget(Elided(self.course_title(self.course,sections),20,INK,True),1)
        self.body.addLayout(line)
        self.class_line=chips([(r["教学班编号"],r["班级编号"]) for r in sections],self.roster,self.pick_section)
        self.shelf().addLayout(self.class_line)
        return next(r for r in sections if r["教学班编号"]==self.roster)

    def my_classes(self):
        groups=self.teaching()
        if not groups:
            self.no_courses()
            return
        holder=QWidget()
        stack=box(holder,gap=16)
        for key,sections in groups.items():
            card=panel()
            part=box(card,pad=(22,16,22,10),gap=6)
            head=box(horizontal=True,gap=10)
            head.addWidget(course_mark(sections[0]["课程名称"]))
            head.addWidget(Elided(self.course_title(key,sections),18,INK,True),1)
            head.addWidget(label(join(f"{len(sections)} 个教学班",f"{float(sections[0]['学分']):g} 学分"),13,GREY))
            part.addLayout(head)
            for r in sections:
                row=Card(lambda r=r:self.details(r),"row")
                line=box(row,True,pad=(0,11,0,11),gap=12)
                line.addWidget(class_badge(r["班级编号"]))
                words=box(gap=1)
                for when,weeks in self.meetings(r["教学班编号"])[:3] or [("暂未排课","")]:
                    words.addWidget(Elided(when+(f"（{weeks}）" if weeks else ""),13,INK))
                line.addLayout(words,1)
                line.addWidget(label(f"{r['已选人数']}/{r['选课容量']} 人",13,GREY))
                if self.can("查看选课"):
                    line.addWidget(button("学生名单",lambda r=r:self.open_class("学生名单",r)))
                    line.addWidget(button("成绩管理",lambda r=r:self.open_class("成绩管理",r),"soft"))
                part.addWidget(row)
            stack.addWidget(card)
        stack.addStretch(1)
        self.scroll_area(holder)

    def people_list(self,heads,rows,cells,action=None,ops=92):
        """短名单。heads 为 (列名, 宽度比例)，cells(行) 返回对应控件，操作列固定宽 ops。先显示一批，其余按需加载。"""
        card=panel()
        stack=box(card,pad=(14,14,14,10),gap=0)
        bar=panel("listhead")
        top=box(bar,True,pad=(12,9,12,9),gap=12)
        def put(line,w,width,fixed):
            """操作列按按钮宽度固定，表头与各行才能对齐。"""
            if not fixed:
                w.setMinimumWidth(1)
                line.addWidget(w,width)
                return
            w.setFixedWidth(ops)
            cell=box(horizontal=True)
            cell.addWidget(w)
            cell.addStretch()
            line.addLayout(cell,width)
        for name,width in heads:
            put(top,label(name,13,GREY,500),width,name=="操作")
        stack.addWidget(bar)
        def build(r):
            row=Card(lambda:(action or self.details)(r),"row")
            row.setFixedHeight(ROW)
            line=box(row,True,pad=(12,0,12,1),gap=12)
            for (name,width),w in zip(heads,cells(r)):
                put(line,w,width,name=="操作")
            return row
        shown=rows[:self.shown]
        page=self.sheet
        first=min(len(shown),page.room)
        page.room-=first
        for r in shown[:first]:
            stack.addWidget(build(r))
        if first<len(shown):
            page.later.append(RestRows(stack,shown[first:],build))
        if len(rows)>self.shown:
            stack.addWidget(self.more_button(len(rows)))
        return card

    def more_button(self,total):
        def more():
            self.shown+=60
            self.redraw()
        return button(f"显示更多（还有 {total-self.shown} 条）",more,"link")

    def score_cell(self,score):
        """名单中的成绩，未录入时显示标签。"""
        return self.mark("待录入",WAIT) if score is None else label(score,18,BAD if score<60 else INK,True,digits=True)

    def section_line(self,text,note=""):
        """内容分组的标题，右侧可带数量。"""
        holder=QWidget()
        line=box(holder,True,pad=(2,6,2,0),gap=10)
        line.addWidget(title(text,18))
        if note:
            line.addWidget(pill(note,PURPLE))
        line.addStretch()
        return holder

    def mark(self,text,tone=""):
        """名单里的状态标签。tone 为空时只显示灰字。"""
        holder=QWidget()
        line=box(holder,True)
        line.addWidget(pill(text,tone) if tone else label(text,14,GREY))
        line.addStretch()
        return holder

    def outsiders(self,section,rows):
        """教学班里是否有其他行政班的学生。都是本班学生时，名单不重复显示行政班。"""
        return any(r["班级编号"]!=section["班级编号"] for r in rows)

    def class_cell(self,section,row):
        return Elided(row["班级编号"],14,INK if row["班级编号"]==section["班级编号"] else WAIT)

    def grade_book(self):
        section=self.choose_section()
        if not section:
            return
        people=self.members([section])
        mixed=self.outsiders(section,people)
        t=self.term_row(section["学期编号"])
        scores=[r["成绩"] for r in people if r["成绩"] is not None]
        tests={"":lambda r:True,"待录入":lambda r:r["成绩"] is None,"不及格":lambda r:r["成绩"] is not None and r["成绩"]<60}
        self.filter=self.filter if self.filter in tests else ""
        tools=chips([(k,f"{k or '全部'} {sum(map(test,people))}") for k,test in tests.items()],self.filter,self.pick_filter)
        orders={"学号":lambda r:r["学号"],"成绩从高到低":lambda r:(r["成绩"] is None,-(r["成绩"] or 0),r["学号"]),
                "成绩从低到高":lambda r:(r["成绩"] is None,r["成绩"] or 0,r["学号"])}
        order=combo([(k,"按"+k) for k in orders],self.order)
        def reorder(_):
            self.order=order.currentData()
            self.draw()
        order.activated.connect(reorder)
        self.class_line.addWidget(order)
        def chosen(query=""):
            return sorted((r for r in people if tests[self.filter](r) and
                           any(query in str(r[k]).casefold() for k in ("姓名","学号","班级编号"))),key=orders[self.order])
        self.class_line.addWidget(button("导出",lambda:self.export_rows(f"{section['课程名称']}{section['班级编号']}成绩",chosen(self.keyword.strip().casefold())),"","down"))
        def cells(r):
            score=r["成绩"]
            yield label(r["姓名"],14,INK,True)
            yield label(r["学号"],14,INK)
            if mixed:
                yield self.class_cell(section,r)
            yield self.score_cell(score)
            if not t["可录分"]:
                yield pill("已截止")
            elif not self.can("录入成绩" if score is None else "修改成绩"):
                yield label("—",13,GREY)
            else:
                yield button("录入成绩" if score is None else "修改",lambda:self.grade(r),"soft" if score is None else "")
        def fill(query):
            passed=sum(v>=60 for v in scores)
            yield self.strip([("平均分",f"{sum(scores)/len(scores):.1f}" if scores else "—",""),
                              ("及格率",f"{100*passed/len(scores):.0f}%" if scores else "—",""),
                              ("已录入",f"{len(scores)}/{len(people)}",""),
                              ("录分截止" if t["可录分"] else "录分已截止",f"{t['成绩截止时间']:%Y-%m-%d}","")])
            found=chosen(query)
            yield self.people_list([("姓名",3),("学号",3)]+[("行政班",3)]*mixed+[("成绩",2),("操作",2)],found,cells) if found else self.empty("没有符合条件的学生")
        self.listing(tools,fill,"搜索姓名或学号")

    def class_roster(self):
        section=self.choose_section()
        if not section:
            return
        mail={r["学号"]:r.get("邮箱") for r in self.rows("学生")}
        people=[dict(姓名=r["姓名"],学号=r["学号"],班级编号=r["班级编号"],邮箱=mail.get(r["学号"]),
                     课程名称=r["课程名称"],开课班级=r["开课班级"],选课时间=r["选课时间"]) for r in self.members([section])]
        mixed=self.outsiders(section,people)
        tools=box(horizontal=True,gap=8)
        tools.addWidget(label(f"共 {len(people)} 名学生",14,GREY))
        tools.addStretch()
        def chosen(query=""):
            return [r for r in people if any(query in str(r[k] or "").casefold() for k in ("姓名","学号","班级编号","邮箱"))]
        self.class_line.addWidget(button("导出",lambda:self.export_rows(f"{section['课程名称']}{section['班级编号']}名单",
                                                            chosen(self.keyword.strip().casefold()),["课程名称","开课班级","姓名","学号","班级编号","邮箱"]),"","down"))
        def cells(r):
            yield label(r["姓名"],14,INK,True)
            yield label(r["学号"],14,INK)
            if mixed:
                yield self.class_cell(section,r)
            yield Elided(r["邮箱"] or "—",14,INK)
        def fill(query):
            found=chosen(query)
            yield self.people_list([("姓名",2),("学号",2)]+[("行政班",2)]*mixed+[("邮箱",4)],found,cells) if found else self.empty("没有符合条件的学生")
        self.listing(tools,fill,"搜索姓名或学号")

    def grade_charts(self):
        groups=self.teaching()
        if not groups:
            self.no_courses()
            return
        if self.course not in groups:
            self.course=next(iter(groups)) if len(groups)==1 else None
        sections=groups.get(self.course,[])
        if self.roster not in {r["教学班编号"] for r in sections}:
            self.roster=None
        bar=box(horizontal=True,gap=8)
        self.shelf().addLayout(bar)
        keys=([None] if len(groups)>1 else [])+list(groups)
        pick=combo([(i,"全部课程" if k is None else self.course_title(k,groups[k])) for i,k in enumerate(keys)],keys.index(self.course))
        pick.setMinimumWidth(200)
        pick.setMaximumWidth(330)
        pick.activated.connect(lambda i:self.pick_course(keys[i]))
        bar.addWidget(pick)
        bar.addStretch(1)
        def switch(percent):
            self.percent=percent
            self.draw()
        bar.addLayout(chips([(False,"人数"),(True,"占比")],self.percent,switch))
        bar.addWidget(button("导出",lambda:self.export_rows("课程统计",reports(self.enrolled(),"课程统计")),"","down"))
        if len(sections)>1:
            self.shelf().addLayout(chips([(None,"全部班")]+[(r["教学班编号"],r["班级编号"]) for r in sections],self.roster,self.pick_section))

        shown=[r for r in sections if self.roster in (None,r["教学班编号"])] or [r for v in groups.values() for r in v]
        people=self.members(shown)
        scores=[r["成绩"] for r in people if r["成绩"] is not None]
        color={r["教学班编号"]:SERIES[i] if i<3 else PURPLE for i,r in enumerate(sections)}
        compare=sections and self.roster is None and 1<len(sections)<=3
        if compare or self.roster:
            series=[(r["班级编号"],color[r["教学班编号"]],bands([e["成绩"] for e in self.members([r]) if e["成绩"] is not None])) for r in shown]
        else:
            series=[("全部",PURPLE,bands(scores))]
        blank=[name for name,_,counts in series if not sum(counts)] if compare and scores else []
        series=[x for x in series if x[0] not in blank]
        note=f"{'、'.join(blank)}暂无已录成绩" if blank else ""
        holder=QWidget()
        stack=box(holder,gap=16)
        self.scroll_area(holder)
        self.analysis(stack,people,series,bool(compare or self.roster),note)
        rows=[(r["班级编号"],[r],lambda n=r["教学班编号"]:self.pick_section(n)) for r in sections] or [
            (self.course_title(k,v),v,lambda key=k:self.pick_course(key)) for k,v in groups.items()]
        if len(rows)>1:
            stack.addWidget(self.score_table("教学班" if sections else "课程",[(name,self.members(group),action) for name,group,action in rows]))
        stack.addStretch(1)

    def numbers(self,rows):
        """平均分、最高分、最低分和及格率的显示文字。"""
        v=[r["成绩"] for r in rows if r["成绩"] is not None]
        return [f"{sum(v)/len(v):.1f}",str(max(v)),str(min(v)),f"{100*sum(x>=60 for x in v)/len(v):.0f}%"] if v else ["—"]*4

    def analysis(self,stack,people,series,legend,note=""):
        """关键数字、分数段柱状图和环形图。"""
        scores=[r["成绩"] for r in people if r["成绩"] is not None]
        average,high,low,rate=self.numbers(people)
        stack.addWidget(self.strip([("平均分",average,""),("最高分",high,""),("最低分",low,""),("及格率",rate,""),("已录入",f"{len(scores)}/{len(people)}","")]))
        line=box(horizontal=True,gap=16)
        stack.addLayout(line)
        card=panel()
        part=box(card,pad=(22,16,22,14),gap=8)
        head=self.heading("成绩分段")
        for name,tint,_ in series if legend else []:
            head.addWidget(dot(tint))
            head.addWidget(label(name,13,INK))
        part.addLayout(head)
        part.addWidget(GradeBars(series,self.percent))
        if note:
            part.addWidget(label(note,12,GREY))
        part.addStretch()
        line.addWidget(card,3)
        line.addWidget(self.distribution(scores),2)

    def score_table(self,caption,rows):
        """各教学班、课程或班级的成绩对照。rows 为 (名称, 选课记录, 点击动作)。"""
        table=panel()
        part=box(table,pad=(14,14,14,10),gap=0)
        widths=(7,2,2,2,2,2)
        bar=panel("listhead")
        top=box(bar,True,pad=(12,9,12,9),gap=12)
        for name,width in zip((caption,"已录入","平均分","最高分","最低分","及格率"),widths):
            top.addWidget(label(name,13,GREY,500),width)
        part.addWidget(bar)
        for name,people,action in rows:
            row=Card(action,"row")
            cells=box(row,True,pad=(12,12,12,12),gap=12)
            values=[f"{sum(r['成绩'] is not None for r in people)}/{len(people)}",*self.numbers(people)]
            for w,width in zip([Elided(name,14,INK,True)]+[label(v,16,INK,digits=True) for v in values],widths):
                w.setMinimumWidth(1)
                cells.addWidget(w,width)
            part.addWidget(row)
        return table

    # ---- 四端共用 ----
    def catalog(self):
        """课程目录。课程卡片直接显示简介和先修课。"""
        if self.tab=="教室":
            return self.rooms()
        if self.tab=="课程先修":
            return self.prerequisites()
        needs=defaultdict(list)
        for r in self.rows("课程先修"):
            needs[r["当前课程编号"]].append(r["先修课程"])
        def card(r):
            w=Card(lambda:self.details(r,"课程"))
            stack=box(w,pad=(18,16,18,14),gap=7)
            top=box(horizontal=True,gap=12)
            top.addWidget(course_mark(r["课程名称"]))
            top.addWidget(Elided(r["课程名称"],17,INK,True),1)
            stack.addLayout(top)
            stack.addWidget(label(join(r["课程编号"],f"{float(r['学分']):g} 学分"),13,GREY))
            intro=r["课程简介"] or "暂无简介"
            text=label(intro if len(intro)<=44 else intro[:43]+"…",13,INK if r["课程简介"] else GREY)
            text.setWordWrap(True)
            stack.addWidget(text)
            stack.addWidget(Elided("先修："+("、".join(needs[r["课程编号"]]) or "无"),12,GREY))
            stack.addStretch()
            self.card_actions(stack,"课程",r)
            return w
        self.browse("课程",self.rows("课程"),lambda found:self.card_pages(found,card))

    def prerequisites(self):
        groups=defaultdict(list)
        for r in self.rows("课程先修"):
            groups[(r["当前课程编号"],r["课程名称"])].append(r)
        def render(found):
            keep={r["当前课程编号"] for r in found}
            for (code,name),rows in groups.items():
                if code in keep:
                    card=panel()
                    line=box(card,True,pad=(20,13,20,13),gap=14)
                    words=box(gap=1)
                    words.addWidget(Elided(name,16,INK,True))
                    words.addWidget(label("需要先修",12,GREY))
                    line.addLayout(words,2)
                    line.addWidget(Flow([self.link_tag("课程先修",r,r["先修课程"]) for r in rows]),3)
                    if "课程先修" in self.data.get("schema",{}):
                        line.addWidget(button("添加",lambda c=code:self.editor("课程先修",preset={"当前课程编号":c}),"soft"))
                    yield card
        self.browse("课程先修",self.rows("课程先修"),render)

    def rooms(self):
        def card(r):
            w=Card(lambda:self.details(r,"教室"))
            stack=box(w,pad=(16,13,16,12),gap=4)
            stack.addWidget(label(r["房间号"],24,INK,True,digits=True))
            stack.addWidget(label(f"{r['座位数']} 座",13,GREY))
            self.card_actions(stack,"教室",r)
            return w
        def render(found):
            for hall in sorted({r["教学楼"] for r in found}):
                yield self.section_line(hall)
                yield CardGrid([card(r) for r in sorted(found,key=lambda r:r["房间号"]) if r["教学楼"]==hall],190)
        self.browse("教室",self.rows("教室"),render)

    def link_tag(self,table,row,text):
        """关系表中的一条记录显示为标签，有维护权限时可移除。"""
        return tag(text,(lambda:self.delete(row,table)) if table in self.data.get("schema",{}) else None)

    def card_actions(self,stack,table,row):
        actions=self.row_actions(table,row)
        if actions:
            stack.addWidget(actions_row(actions))

    def card_pages(self,rows,build,least=270):
        """分批显示的卡片网格。"""
        yield CardGrid([build(r) for r in rows[:self.shown]],least)
        if len(rows)>self.shown:
            yield self.more_button(len(rows))

    def browse(self,table,rows,render,tests=None,orders=None,name=None,extra=(),add=None,export=None,hint="搜索",preset=None):
        """通用浏览页：搜索、筛选、排序、导出和新增在上方，render(筛选结果) 返回下方控件。
        搜索和导出覆盖该表全部字段，export(筛选结果) 可改为导出其他内容。"""
        full=self.all_columns(rows[0],table) if rows else []
        tests=tests or {"":lambda r:True}
        if self.filter not in tests:
            self.filter=next(iter(tests))
        if orders and self.order not in orders:
            self.order=next(iter(orders))
        def chosen(query):
            found=[r for r in rows if tests[self.filter](r) and
                   (not query or any(query in self.display(k,r.get(k),table).casefold() for k in full))]
            return sorted(found,key=orders[self.order]) if orders else found
        shelf=self.shelf()
        bar=box(horizontal=True,gap=8)
        search=self.search_box(hint)
        bar.addWidget(search,1)
        count=label("",13,GREY)
        bar.addWidget(count)
        bar.addStretch()
        for w in extra:
            bar.addWidget(w)
        if orders and len(orders)>1:
            pick=combo([(k,k) for k in orders],self.order)
            def reorder(_):
                self.order=pick.currentData()
                self.redraw()
            pick.activated.connect(reorder)
            bar.addWidget(pick)
        bar.addWidget(button("导出",lambda:(export or (lambda found:self.export_rows(name or table,found,full,table)))(
            chosen(self.keyword.strip().casefold())),"","down"))
        if table in self.data.get("schema",{}):
            bar.addWidget(button("新增"+(add or table),lambda:self.editor(table,preset=preset),"primary","plus"))
        shelf.addLayout(bar)
        if len(tests)>1:
            shelf.addLayout(chips([(k,(f"{k}（{sum(map(test,rows))}）" if k[-1:].isdigit() else f"{k or '全部'} {sum(map(test,rows))}"))
                                          for k,test in tests.items()],self.filter,self.pick_filter))
        def fill(query):
            found=chosen(query)
            count.setText(f"共 {len(found)} 条")
            return list(render(found)) if found else [self.empty("没有符合条件的记录" if rows else "暂无记录")]
        self.fill_area(search,fill)

    def plain(self,table,rows=None,tests=None,orders=None):
        """没有专门页面的表用短名单显示主要字段。"""
        rows=self.semester(table) if rows is None else rows
        columns=[k for k in self.brief(table) if rows and k in rows[0]] or (self.all_columns(rows[0],table)[:5] if rows else [])
        acts=any(self.row_actions(table,r) for r in rows[:1])
        def cells(r):
            for i,k in enumerate(columns):
                yield Elided(self.display(k,r.get(k),table),14,INK if r.get(k) is not None else GREY,not i)
            if acts:
                yield actions_row(self.row_actions(table,r),1)
        heads=[(k,2) for k in columns]+([("操作",2)] if acts else [])
        self.browse(table,rows,lambda found:[self.people_list(heads,found,cells,lambda r:self.details(r,table),76 if len(self.row_actions(table,rows[0]))<2 else 150)],tests,orders)

    def profile(self):
        me=self.data["me"]
        holder=QWidget()
        stack=box(holder,gap=16)
        self.scroll_area(holder)
        card=panel()
        line=box(card,True,pad=(26,24,26,24),gap=20)
        line.addWidget(avatar(me["姓名"][:1],64,32))
        words=box(gap=3)
        words.addWidget(title(me["姓名"],23))
        words.addWidget(label(join(self.role,me.get("职称"),me.get("班级编号")),14,GREY))
        line.addLayout(words,1)
        line.addWidget(button("修改联系方式",lambda:self.contact(me),"soft","edit"))
        line.addWidget(button("修改密码",self.password,"","lock"))
        stack.addWidget(card)
        def group(title,keys):
            keys=[k for k in keys if k in me]
            if not keys:
                return
            card=panel()
            part=box(card,pad=(26,16,26,14),gap=0)
            part.addLayout(self.heading(title))
            for i,k in enumerate(keys):
                if i:
                    part.addWidget(divider())
                row=box(horizontal=True,pad=(0,12,0,12))
                row.addWidget(label(k,14,GREY),1)
                row.addWidget(label(me[k] if me[k] not in (None,"") else "未填写",14,INK if me[k] not in (None,"") else GREY),3)
                part.addLayout(row)
            stack.addWidget(card)
        contact=["联系电话","邮箱"]
        group("联系方式",contact)
        group("基本信息",[k for k in me if k not in ("用户编号","角色编号",*contact)])
        stack.addStretch(1)
