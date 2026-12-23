"""辅导员端和管理员端的分层页面，由 Workspace 混入使用。"""
from collections import defaultdict

from native_ui import (Card,CardGrid,Elided,Flow,RankBars,actions_row,class_badge,avatar,box,button,chips,combo,figure,join,label,panel,pill,title,
                       term_name,BAD,DAYS,GOOD,GREY,INK,PURPLE,SERIES,WAIT)
from course_views import bands,course_mark,spans
from PySide6.QtWidgets import QSpinBox,QWidget
from reports import reports


class StaffViews:
    # ---- 数据整理 ----
    def go(self,page,tab="",**place):
        """跳到其他页面并保留当前学期。"""
        self.navigate(page,tab,keep_term=True,**place)

    def class_names(self):
        """可查看的行政班。没有行政班权限时从选课记录中取。"""
        return sorted({r["班级编号"] for r in self.rows("行政班")} or {r["班级编号"] for r in self.rows("选课记录")})

    def by_student(self,records):
        """把选课记录汇总成每名学生一行，没有选课的在册学生也列出。"""
        people={r["学号"]:dict(姓名=r["姓名"],学号=r["学号"],班级编号=r["班级编号"],记录=[]) for r in self.rows("学生")}
        for r in records:
            people.setdefault(r["学号"],dict(姓名=r["姓名"],学号=r["学号"],班级编号=r["班级编号"],记录=[]))["记录"].append(r)
        for p in people.values():
            active=[r for r in p["记录"] if not r["退课时间"]]
            scores=[r["成绩"] for r in active if r["成绩"] is not None]
            p.update(已选=len(active),待录=len(active)-len(scores),退课=len(p["记录"])-len(active),
                     平均分=round(sum(scores)/len(scores),1) if scores else None,
                     不及格=len({r["课程编号"] for r in active if r["成绩"] is not None and r["成绩"]<60}))
        return sorted(people.values(),key=lambda p:p["学号"])

    def class_line_text(self,people):
        """班级卡片上的说明：平均分和及格率。"""
        average,_,_,rate=self.numbers(people)
        return join(f"平均 {average}",f"及格率 {rate}") if average!="—" else "暂无已录成绩"

    # ---- 概览 ----
    def class_overview(self,selected):
        card=panel()
        stack=box(card,pad=(22,16,22,18),gap=13)
        stack.addLayout(self.heading("我带的班级"))
        sizes={r["班级编号"]:r["班级人数"] for r in self.rows("行政班")}
        for name in self.class_names()[:6]:
            people=[r for r in selected if r["班级编号"]==name]
            failed=len({r["学号"] for r in people if r["成绩"] is not None and r["成绩"]<60})
            line=box(horizontal=True,gap=12)
            line.addWidget(avatar(name[-2:],38,10))
            words=box(gap=1)
            words.addWidget(Elided(name,14,INK,True))
            words.addWidget(Elided(join(f"{sizes.get(name,len({r['学号'] for r in people}))} 人",self.class_line_text(people)),12,GREY))
            line.addLayout(words,1)
            if failed:
                line.addWidget(pill(f"{failed} 人不及格",BAD))
            line.addWidget(button("查看",lambda n=name:self.go("选课与成绩",klass=n),"soft"))
            stack.addLayout(line)
        if not self.class_names():
            stack.addWidget(label("暂未分配班级",13,GREY))
        stack.addStretch()
        return card

    def attention(self,selected):
        """辅导员看学业风险，管理员看待处理的教务事项。"""
        notes=[]
        def add(count,title,detail,page,tab="",mark=""):
            if count and page in self.sections():
                def open_page():
                    self.go(page,tab)
                    if mark:
                        self.pick_filter(mark)
                notes.append((f"{count} {title}",detail,"去查看",open_page))
        if self.role=="辅导员":
            add(len(reports(selected,"学业预警")),"名学生有不及格","","学业报表","学业预警")
            add(len(reports(selected,"两门及以上")),"名学生两门及以上不及格","","学业报表","两门及以上")
            add(sum(r["成绩"] is None for r in selected),"条成绩待录入","","班级统计")
            return self.notice_card("需要关注",notes,"所选学期暂无需要关注的情况")
        classes=self.semester("教学班")
        planned={r["教学班编号"] for r in self.rows("排课记录")}
        add(sum(r["审核状态"]=="待审核" for r in self.rows("用户账号")),"个账号待审核","","账号与权限","用户账号","待审核")
        if "排课记录" in self.data:
            add(sum(r["教学班编号"] not in planned for r in classes),"个教学班未排课","","教学班管理","教学班","未排课")
        return self.notice_card("待办提醒",notes)

    # ---- 选课与成绩 ----
    def grades_hub(self):
        if self.student:
            self.student_page()
        elif self.view=="课程":
            self.section_scores()
        elif self.klass:
            self.class_scores()
        else:
            self.class_choice()

    def open_student(self,number,term=False):
        """打开一名学生的成绩单。term 给出时同时切换学期。"""
        klass=next((r["班级编号"] for t in ("学生","选课记录") for r in self.rows(t) if r["学号"]==number),None)
        if term is not False:
            self.term=term
        self.go("选课与成绩",klass=klass,student=number)

    def pick_class(self,name):
        self.klass,self.student,self.roster=name,None,None
        self.keyword=self.filter=""
        self.shown=60
        self.draw()

    def back_line(self,text,back,heading,*extra):
        line=box(horizontal=True,gap=10)
        line.addWidget(button("‹  "+text,back,"soft"))
        line.addWidget(Elided(heading,20,INK,True),1)
        for w in extra:
            line.addWidget(w)
        self.body.addLayout(line)

    def student_table(self,people,with_class=False):
        heads=[("姓名",3),("学号",3),("已选",2),("平均分",2),("不及格",2)]
        if with_class:
            heads.insert(2,("行政班",3))
        def cells(p):
            bad=p["不及格"]>0
            yield label(p["姓名"],14,BAD if bad else INK,True)
            yield label(p["学号"],14,INK)
            if with_class:
                yield Elided(p["班级编号"],14,INK)
            yield label(f"{p['已选']} 门",14,INK)
            yield label("—" if p["平均分"] is None else f"{p['平均分']:.1f}",16,GREY if p["平均分"] is None else INK,True,digits=True)
            yield self.mark(f"{p['不及格']} 门" if bad else "无",BAD if bad else "")
        return self.people_list(heads,people,cells,lambda p:self.open_student(p["学号"]))

    def export_students(self,name,people):
        self.export_rows(name,[r for p in people for r in p["记录"]],table="选课记录")

    def class_choice(self):
        records=self.semester("选课记录")
        people=self.by_student(records)
        active=[r for r in records if not r["退课时间"]]
        def cards():
            groups=defaultdict(list)
            for p in people:
                groups[p["班级编号"]].append(p)
            majors={r["班级编号"]:r.get("专业名称") for r in self.rows("行政班")}
            for name in self.class_names():
                card=Card(lambda n=name:self.pick_class(n))
                stack=box(card,pad=(18,16,18,16),gap=8)
                stack.addWidget(Elided(name,22,INK,True))
                stack.addWidget(Elided(join(majors.get(name),f"{len(groups[name])} 名学生"),13,GREY))
                stack.addWidget(Elided(self.class_line_text([r for r in active if r["班级编号"]==name]),13,INK))
                failed=sum(p["不及格"]>0 for p in groups[name])
                stack.addWidget(pill(f"{failed} 人有不及格" if failed else "没有不及格",BAD if failed else GOOD))
                stack.addStretch()
                yield card
        search=self.search_box("搜索学生姓名或学号")
        bar=box(horizontal=True,gap=8)
        bar.addWidget(search,1)
        bar.addStretch()
        bar.addWidget(button("导出",lambda:self.export_rows("选课记录",records,table="选课记录"),"","down"))
        self.shelf().addLayout(bar)
        def fill(query):
            if query:
                found=[p for p in people if query in p["姓名"].casefold() or query in p["学号"].casefold()]
                return [self.student_table(found,True)] if found else [self.empty("没有找到这名学生")]
            made=list(cards())
            out=[CardGrid(made)] if made else [self.empty("暂无班级")]
            grades=[r["成绩"] for r in active if r["成绩"] is not None]
            if self.role=="管理员" and grades:
                charts=QWidget()
                line=box(charts,True,gap=14)
                line.addWidget(self.trend(),3)
                line.addWidget(self.distribution(grades),2)
                out.append(charts)
            return out
        self.fill_area(search,fill)

    def class_scores(self):
        people=[p for p in self.by_student([r for r in self.semester("选课记录") if r["班级编号"]==self.klass]) if p["班级编号"]==self.klass]
        self.back_line("全部班级",lambda:self.pick_class(None),self.klass)
        records=[r for p in people for r in p["记录"] if not r["退课时间"]]
        tests={"":lambda p:True,"有不及格":lambda p:p["不及格"]>0,"有待录入":lambda p:p["待录"]>0,"有退课":lambda p:p["退课"]>0}
        orders={"按学号":lambda p:p["学号"],"平均分从高到低":lambda p:(p["平均分"] is None,-(p["平均分"] or 0),p["学号"]),
                "平均分从低到高":lambda p:(p["平均分"] is None,p["平均分"] or 0,p["学号"]),"不及格门数":lambda p:(-p["不及格"],p["学号"])}
        average,high,low,rate=self.numbers(records)
        def render(found):
            yield self.strip([("平均分",average,""),("最高分",high,""),("最低分",low,""),("及格率",rate,""),
                              ("已录入",f"{sum(r['成绩'] is not None for r in records)}/{len(records)}","")])
            yield self.student_table(found)
        self.browse("学生成绩",people,render,tests,orders,hint="搜索姓名或学号",
                    export=lambda found:self.export_students(self.klass+"选课与成绩",found))

    def student_page(self):
        history=[r for r in self.rows("选课记录") if r["学号"]==self.student]
        person=next((r for r in self.rows("学生") if r["学号"]==self.student),None) or (history[0] if history else {})
        def back():
            self.pick_class(self.klass or person.get("班级编号"))
        file=next((r for r in self.rows("学生") if r["学号"]==self.student),None)
        self.back_line(self.klass or "返回",back,f"{person.get('姓名','')}（{self.student}）",
                       *([button("学生档案",lambda:self.details(file,"学生"))] if file else []))
        self.grade_sheet([r for r in history if not self.term or r["学期编号"]==self.term],f"{person.get('姓名','')}{self.student}成绩",history)

    def section_scores(self):
        section=self.choose_section()
        if not section:
            return
        rows=[r for r in self.semester("选课记录") if r["教学班编号"]==section["教学班编号"]]
        active=[r for r in rows if not r["退课时间"]]
        tests={"":lambda r:not r["退课时间"],"待录入":lambda r:r["成绩"] is None and not r["退课时间"],"已录入":lambda r:r["成绩"] is not None,
               "不及格":lambda r:r["成绩"] is not None and r["成绩"]<60,"已退":lambda r:bool(r["退课时间"])}
        orders={"按学号":lambda r:r["学号"],"成绩从高到低":lambda r:(r["成绩"] is None,-(r["成绩"] or 0),r["学号"]),
                "成绩从低到高":lambda r:(r["成绩"] is None,r["成绩"] or 0,r["学号"])}
        average,high,low,rate=self.numbers(active)
        mixed=self.outsiders(section,rows)
        def cells(r):
            score=r["成绩"]
            bad=score is not None and score<60
            yield label(r["姓名"],14,BAD if bad else INK,True)
            yield label(r["学号"],14,INK)
            if mixed:
                yield self.class_cell(section,r)
            yield self.mark("已退",GREY) if r["退课时间"] else self.score_cell(score)
        def render(found):
            yield self.strip([("平均分",average,""),("及格率",rate,""),
                              ("已录入",f"{sum(r['成绩'] is not None for r in active)}/{len(active)}",""),("任课教师",section["教师"],"")])
            yield self.people_list([("姓名",3),("学号",3)]+[("行政班",3)]*mixed+[("成绩",2)],found,cells,lambda r:self.open_student(r["学号"]))
        self.browse("选课记录",rows,render,tests,orders,name=f"{section['课程名称']}{section['班级编号']}选课与成绩",hint="搜索姓名或学号")

    # ---- 班级统计 ----
    def class_stats(self):
        everyone=self.enrolled()
        classes=[c for c in self.class_names() if any(r["班级编号"]==c for r in everyone)]
        courses=dict(sorted({(r["课程编号"],r["课程名称"]) for r in everyone},key=lambda x:x[1]))
        if self.klass not in classes:
            self.klass=None
        if self.course not in courses:
            self.course=None
        keys=[None,*courses]
        pick=combo([(i,courses.get(k,"全部课程")) for i,k in enumerate(keys)],keys.index(self.course))
        pick.setMinimumWidth(200)
        pick.setMaximumWidth(330)
        def set_course(i):
            self.course=keys[i]
            self.draw()
        pick.activated.connect(set_course)
        def switch(percent):
            self.percent=percent
            self.draw()
        shown=lambda rows:[r for r in rows if self.klass in (None,r["班级编号"]) and self.course in (None,r["课程编号"])]
        summary=shown(self.semester("班级统计"))
        bar=box(horizontal=True,gap=8)
        bar.addWidget(pick)
        bar.addStretch(1)
        bar.addLayout(chips([(False,"人数"),(True,"占比")],self.percent,switch))
        bar.addWidget(button("导出",lambda:self.export_rows("班级统计",summary,table="班级统计"),"","down"))
        self.shelf().addLayout(bar)
        if len(classes)>1:
            self.shelf().addLayout(chips([(None,"全部班")]+[(c,c) for c in classes],self.klass,self.pick_class_only))
        people=shown(everyone)
        if not people:
            self.body.addWidget(self.empty("所选范围暂无选课记录"))
            self.body.addStretch()
            return
        color={c:SERIES[i] if i<3 else PURPLE for i,c in enumerate(classes)}
        score=lambda c:bands([r["成绩"] for r in people if r["成绩"] is not None and c in (None,r["班级编号"])])
        if self.klass:
            series=[(self.klass,color[self.klass],score(self.klass))]
        elif 1<len(classes)<=3:
            series=[(c,color[c],score(c)) for c in classes]
        else:
            series=[("全部",PURPLE,score(None))]
        filled=[x for x in series if sum(x[2])] or series[:1]
        blank=[x[0] for x in series if x not in filled]
        holder=QWidget()
        stack=box(holder,gap=16)
        self.scroll_area(holder)
        self.analysis(stack,people,filled,bool(self.klass or len(series)>1),f"{'、'.join(blank)}暂无已录成绩" if blank and len(filled)<len(series) else "")
        stack.addWidget(self.trend(shown(self.rows("选课记录"))))
        rows=[]
        for r in summary[:self.shown]:
            name=join(r["班级编号"],r["课程名称"])+("" if self.term else f"（{term_name(self.term_row(r['学期编号']))}）")
            group=[x for x in everyone if (x["班级编号"],x["学期编号"],x["课程编号"])==(r["班级编号"],r["学期编号"],r["课程编号"])]
            def choose(row=r):
                self.klass,self.course=row["班级编号"],row["课程编号"]
                self.draw()
            rows.append((name,group,choose))
        stack.addWidget(self.score_table("班级和课程",rows))
        if len(summary)>self.shown:
            stack.addWidget(self.more_button(len(summary)))
        stack.addStretch(1)

    def pick_class_only(self,name):
        """只换班级，保留所选课程。"""
        self.klass=name
        self.shown=60
        self.draw()

    # ---- 学业报表 ----
    def report_page(self):
        kind=self.tab
        rows=reports(self.enrolled(),kind,self.limit)
        classes=sorted({r["班级编号"] for r in rows})
        tests={"":lambda r:True,**{c:(lambda r,c=c:r["班级编号"]==c) for c in classes}} if len(classes)>1 and kind!="班级汇总" else None
        extra=[]
        orders={"按学号":lambda r:r["学号"],"平均分从高到低":lambda r:(r["平均分"] is None,-(r["平均分"] or 0)),
                "不及格门数":lambda r:-r["不及格课程数"]}
        student=lambda r:self.open_student(r["学号"],r.get("学期编号",self.term))
        def class_card(r):
            card=Card(lambda:self.go("选课与成绩",klass=r["班级编号"]))
            stack=box(card,pad=(18,16,18,16),gap=10)
            stack.addWidget(Elided(r["班级编号"],22,INK,True))
            stack.addWidget(label(f"{r['选课人数']} 人选课",13,GREY))
            line=box(horizontal=True,gap=22)
            for name,value in (("平均分","—" if r["平均分"] is None else f"{r['平均分']:.1f}"),("及格率","—" if r["及格率"] is None else f"{r['及格率']:.0f}%")):
                pair=box(gap=0)
                pair.addWidget(figure(value,28))
                pair.addWidget(label(name,12,GREY))
                line.addLayout(pair)
            line.addStretch()
            stack.addLayout(line)
            stack.addWidget(pill(f"{r['不及格人数']} 人不及格" if r["不及格人数"] else "没有不及格",BAD if r["不及格人数"] else GOOD))
            stack.addWidget(label(f"{r['待录入']} 条成绩待录入" if r["待录入"] else "成绩已录齐",12,GREY))
            return card
        def person(r):
            bad=bool(r.get("不及格课程数"))
            yield label(r["姓名"],14,BAD if bad else INK,True)
            yield label(r["学号"],14,INK)
        def average(r):
            return label("—" if r["平均分"] is None else f"{r['平均分']:.1f}",16,INK,True,digits=True)
        if kind=="班级汇总":
            orders=None
            render=lambda found:[CardGrid([class_card(r) for r in found])]
        elif kind=="挂科前五":
            orders=None
            def render(found):
                for c in classes:
                    part=[r for r in found if r["班级编号"]==c]
                    if part:
                        card=panel()
                        stack=box(card,pad=(22,16,22,16),gap=6)
                        stack.addLayout(self.heading(c))
                        stack.addWidget(RankBars([(r["课程名称"],r["不及格人数"]) for r in part]," 人"))
                        yield card
        elif kind=="个人学期":
            def cells(r):
                yield from person(r)
                yield average(r)
                yield self.mark(f"{r['不及格课程数']} 门" if r["不及格课程数"] else "无",BAD if r["不及格课程数"] else "")
            def render(found):
                """每学期一张表，最近的学期在前。筛选和排序在各表内生效。"""
                for t in self.rows("学期"):
                    part=[r for r in found if r["学期编号"]==t["学期编号"]]
                    if part:
                        yield self.section_line(term_name(t),f"{len(part)} 人")
                        yield self.people_list((("姓名",2),("学号",2),("平均分",2),("不及格",2)),part,cells,student)
        elif kind=="奖学金资格":
            orders=None
            count=QSpinBox()
            count.setRange(1,99999)
            count.setValue(self.limit)
            count.setPrefix("每班前 ")
            count.setSuffix(" 名")
            count.setKeyboardTracking(False)
            def limit(n):
                self.limit=n
                self.redraw()
            count.valueChanged.connect(limit)
            extra=[count]
            def cells(r):
                yield self.mark(f"第 {r['排名']} 名",PURPLE)
                yield from person(r)
                yield Elided(r["班级编号"],14,INK)
                yield average(r)
            render=lambda found:[self.people_list((("排名",2),("姓名",2),("学号",2),("行政班",2),("平均分",2)),found,cells,student)]
        else:
            orders={k:orders[k] for k in ("不及格门数","按学号")}
            def cells(r):
                yield from person(r)
                yield Elided(r["班级编号"],14,INK)
                yield self.mark(f"{r['不及格课程数']} 门",BAD)
                yield Elided(r["不及格课程"],14,INK)
            render=lambda found:[self.people_list((("姓名",2),("学号",2),("行政班",2),("不及格",1),("课程",4)),found,cells,student)]
        self.browse(kind,rows,render,tests,orders,extra=extra)

    # ---- 教学班 ----
    def section_board(self):
        planned={r["教学班编号"] for r in self.rows("排课记录")}
        rows=sorted(self.semester("教学班"),key=lambda r:(-r["学期编号"],r["课程名称"],r["班级编号"]))
        admin=self.role=="管理员"
        def line_of(r):
            row=Card(lambda:self.details(r,"教学班"),"row")
            line=box(row,True,pad=(0,11,0,11),gap=12)
            line.addWidget(class_badge(r["班级编号"]))
            words=box(gap=1)
            words.addWidget(Elided(r["教师"],14,INK,True))
            for when,weeks in self.meetings(r["教学班编号"])[:3] or [("暂未排课","")]:
                words.addWidget(Elided(when+(f"（{weeks}）" if weeks else ""),12,GREY))
            line.addLayout(words,5)
            line.addWidget(label(f"{r['已选人数']}/{r['选课容量']} 人",13,GREY))
            acts=self.row_actions("教学班",r)
            if acts:
                line.addWidget(actions_row(acts,2 if self.win.width()>1100 else 1))
            return row
        def render(found):
            groups={}
            for r in found[:self.shown]:
                groups.setdefault((r["课程编号"],r["学期编号"]),[]).append(r)
            for key,part in groups.items():
                card=panel()
                stack=box(card,pad=(22,16,22,10),gap=4)
                head=box(horizontal=True,gap=10)
                head.addWidget(course_mark(part[0]["课程名称"]))
                head.addWidget(Elided(self.course_title(key,part),18,INK,True),1)
                head.addWidget(label(join(f"{len(part)} 个教学班",f"{float(part[0]['学分']):g} 学分"),13,GREY))
                stack.addLayout(head)
                for r in part:
                    stack.addWidget(line_of(r))
                yield card
            if len(found)>self.shown:
                yield self.more_button(len(found))
        tests={"":lambda r:True,"未排课":lambda r:r["教学班编号"] not in planned} if admin else None
        self.browse("教学班",rows,render,tests,hint="搜索课程、班级或教师")

    # ---- 班级与人员 ----
    def people(self):
        if self.tab=="学生":
            self.class_people()
        elif self.tab=="行政班":
            self.class_files()
        elif self.tab=="专业":
            self.major_files()
        else:
            self.plain(self.tab,orders={"按编号":lambda r:r[self.tab+"编号"],"按姓名":lambda r:r["姓名"]})

    def class_people(self):
        everyone=self.rows("学生")
        names=self.class_names()
        if self.klass not in names:
            self.klass=names[0] if len(names)==1 else None
        if len(names)>1:
            self.shelf().addLayout(chips([(None,"全部班级")]+[(n,n) for n in names],self.klass,self.pick_class))
        rows=[r for r in everyone if self.klass in (None,r["班级编号"])]
        acts=any(self.row_actions("学生",r) for r in rows[:1])
        def cells(r):
            yield label(r["姓名"],14,INK,True)
            yield label(r["学号"],14,INK)
            yield Elided(r["班级编号"],14,INK) if not self.klass else label(r.get("性别") or "—",14,INK)
            yield Elided(r.get("联系电话") or "—",14,INK if r.get("联系电话") else GREY)
            yield Elided(r.get("邮箱") or "—",14,INK if r.get("邮箱") else GREY)
            if acts:
                yield actions_row(self.row_actions("学生",r))
        heads=[("姓名",2),("学号",2),("性别",1) if self.klass else ("行政班",2),("联系电话",2),("邮箱",4)]+([("操作",1)] if acts else [])
        self.browse("学生",rows,lambda found:[self.people_list(heads,found,cells,lambda r:self.details(r,"学生"),76)],
                    orders={"按学号":lambda r:r["学号"],"按姓名":lambda r:r["姓名"]},name=(self.klass or "")+"学生名单",hint="搜索姓名、学号或联系方式",
                    preset={"班级编号":self.klass} if self.klass else None)

    def class_files(self):
        def card(r):
            w=Card(lambda:self.details(r,"行政班"))
            stack=box(w,pad=(18,16,18,14),gap=6)
            stack.addWidget(Elided(r["班级编号"],22,INK,True))
            stack.addWidget(Elided(join(r["专业名称"],f"{r['入学年份']} 级"),13,GREY))
            stack.addWidget(label(join(f"{r['班级人数']} 名学生",f"辅导员 {r['辅导员']}"),13,INK))
            stack.addStretch()
            line=box(horizontal=True,gap=7)
            line.addWidget(button("学生名单",lambda:self.go(self.page,"学生",klass=r["班级编号"]),"soft"))
            line.addWidget(actions_row(self.row_actions("行政班",r)),1)
            stack.addLayout(line)
            return w
        self.browse("行政班",self.rows("行政班"),lambda found:self.card_pages(found,card))

    def major_files(self):
        counts=defaultdict(int)
        for r in self.rows("行政班"):
            counts[r["专业编号"]]+=1
        def card(r):
            w=Card(lambda:self.details(r,"专业"))
            stack=box(w,pad=(18,16,18,14),gap=6)
            stack.addWidget(Elided(r["专业名称"],18,INK,True))
            stack.addWidget(label(join(r["专业编号"],f"{counts[r['专业编号']]} 个行政班"),13,GREY))
            self.card_actions(stack,"专业",r)
            return w
        self.browse("专业",self.rows("专业"),lambda found:self.card_pages(found,card))

    # ---- 管理员：课程评价 ----
    def review_board(self):
        everything=self.semester("课程评价")
        groups=defaultdict(list)
        for r in everything:
            groups[(r["课程编号"],r["课程名称"])].append(r)
        stars=lambda n:"★"*n+"☆"*(5-n)
        chosen=next((k for k in groups if k[0]==self.course),None)
        if not chosen:
            self.course=None
            def card(key,rows):
                mean=sum(r["评分"] for r in rows)/len(rows)
                w=Card(lambda:self.pick_course(key[0]))
                stack=box(w,pad=(18,16,18,16),gap=6)
                stack.addWidget(Elided(key[1],17,INK,True))
                line=box(horizontal=True,gap=10)
                line.addWidget(figure(f"{mean:.1f}",32,PURPLE))
                line.addWidget(label(stars(round(mean)),16,"#b8740f"))
                line.addStretch()
                stack.addLayout(line)
                stack.addWidget(label(f"{len(rows)} 条评价（{sum(bool(r['评价内容']) for r in rows)} 条有文字）",12,GREY))
                return w
            def render(found):
                part=defaultdict(list)
                for r in found:
                    part[(r["课程编号"],r["课程名称"])].append(r)
                yield CardGrid([card(k,v) for k,v in sorted(part.items())])
            self.browse("课程评价",everything,render,hint="搜索课程、学生或评价内容")
            return
        rows=groups[chosen]
        mean=sum(r["评分"] for r in rows)/len(rows)
        self.back_line("全部课程",lambda:self.pick_course(None),f"{chosen[1]}（平均 {mean:.1f} 分）")
        def opinion(r):
            w=Card(lambda:self.details(r,"课程评价"))
            stack=box(w,pad=(18,15,18,15),gap=6)
            line=box(horizontal=True,gap=8)
            line.addWidget(label(stars(r["评分"]),16,"#b8740f"))
            line.addStretch()
            line.addWidget(label(r["开课班级"],12,GREY))
            stack.addLayout(line)
            text=r["评价内容"] or "未填写文字评价"
            words=label(text if len(text)<=60 else text[:59]+"…",14,INK if r["评价内容"] else GREY)
            words.setWordWrap(True)
            stack.addWidget(words)
            stack.addStretch()
            stack.addWidget(Elided(join(f"{r['姓名']}（{r['学号']}）",f"{r['评价时间']:%Y-%m-%d}"),12,GREY))
            return w
        tests={"":lambda r:True,"好评":lambda r:r["评分"]>=4,"中评":lambda r:r["评分"]==3,"差评":lambda r:r["评分"]<=2}
        self.browse("课程评价",rows,lambda found:self.card_pages(found,opinion),tests,name=chosen[1]+"评价",hint="搜索学生或评价内容")

    # ---- 成绩变更 ----
    def grade_changes(self):
        rows=self.semester("成绩修改记录")
        def line_of(r):
            row=Card(lambda:self.details(r,"成绩修改记录"),"row")
            line=box(row,True,pad=(0,12,0,12),gap=14)
            line.addWidget(avatar(r["姓名"][:1],38,10))
            words=box(gap=1)
            words.addWidget(Elided(f"{r['姓名']}（{r['学号']}）",14,INK,True))
            words.addWidget(Elided(join(r["课程名称"],r["班级编号"],None if self.term else term_name(self.term_row(r["学期编号"]))),12,GREY))
            line.addLayout(words,3)
            up=r["新成绩"]>r["原成绩"]
            for text,size,tint,bold,wide in ((r["原成绩"],17,GREY,False,34),("→",15,GREY,False,20),(r["新成绩"],19,BAD if r["新成绩"]<60 else INK,True,38),
                                             (f"{'+' if up else ''}{r['新成绩']-r['原成绩']}",13,GOOD if up else BAD,False,34)):
                w=label(text,size,tint,bold,True)
                w.setMinimumWidth(wide)
                line.addWidget(w)
            line.addSpacing(10)
            why=box(gap=1)
            why.addWidget(Elided(r["修改原因"],13,INK))
            why.addWidget(Elided(f"{r['修改老师']}（{r['修改时间']:%Y-%m-%d %H:%M}）",12,GREY))
            line.addLayout(why,3)
            return row
        def render(found):
            card=panel()
            stack=box(card,pad=(22,6,22,8),gap=0)
            for r in found[:self.shown]:
                stack.addWidget(line_of(r))
            if len(found)>self.shown:
                stack.addWidget(self.more_button(len(found)))
            yield card
        tests={"":lambda r:True,"提高":lambda r:r["新成绩"]>r["原成绩"],"降低":lambda r:r["新成绩"]<r["原成绩"]}
        orders={"时间从新到旧":lambda r:-r["修改编号"],"时间从旧到新":lambda r:r["修改编号"],"改动幅度":lambda r:-abs(r["新成绩"]-r["原成绩"])}
        self.browse("成绩修改记录",rows,render,tests,orders,hint="搜索学生、课程或原因")

    # ---- 管理员：教务管理 ----
    def affairs(self):
        if self.tab=="学期":
            self.terms()
        elif self.tab=="排课记录":
            self.timetable()
        else:
            self.catalog()

    def terms(self):
        now=self.data["now"]
        def card(r):
            w=Card(lambda:self.details(r,"学期"))
            stack=box(w,pad=(18,16,18,14),gap=7)
            stack.addWidget(Elided(term_name(r),17,INK,True))
            select="选课开放中" if r["开放"] else "选课未开始" if r["选课开始时间"]>now else "选课已结束"
            stack.addWidget(Flow([pill(select,GOOD if r["开放"] else GREY),pill("可录分" if r["可录分"] else "录分已截止",GOOD if r["可录分"] else GREY)]))
            for name,key in (("选课开始","选课开始时间"),("选课截止","选课截止时间"),("录分截止","成绩截止时间")):
                line=box(horizontal=True)
                line.addWidget(label(name,13,GREY),1)
                line.addWidget(label(f"{r[key]:%Y-%m-%d %H:%M}",13,INK),2)
                stack.addLayout(line)
            self.card_actions(stack,"学期",r)
            return w
        self.browse("学期",self.rows("学期"),lambda found:self.card_pages(found,card,290))

    def timetable(self):
        term=self.semester("排课记录")
        if self.course not in self.teaching():
            bar=box(horizontal=True,gap=8)
            bar.addWidget(label(f"共 {len(term)} 条排课",13,GREY))
            bar.addStretch()
            bar.addWidget(button("导出",lambda:self.export_rows("排课记录",term,table="排课记录"),"","down"))
            if "排课记录" in self.data.get("schema",{}):
                bar.addWidget(button("新增排课",lambda:self.editor("排课记录"),"primary","plus"))
            self.shelf().addLayout(bar)
        planned={r["教学班编号"] for r in self.rows("排课记录")}
        section=self.choose_section(lambda sections:(sum(r["教学班编号"] in planned for r in sections),len(sections),"已排课"))
        if not section:
            return
        rows=sorted((r for r in self.rows("排课记录") if r["教学班编号"]==section["教学班编号"]),key=lambda r:r["教学周"])
        def render(found):
            groups=defaultdict(list)
            for r in found:
                groups[(r["星期"],r["开始节次"],r["结束节次"],r["教学楼"],r["房间号"])].append(r)
            for key,part in sorted(groups.items()):
                day,first,last,hall,room=key
                card=panel()
                stack=box(card,pad=(22,14,22,14),gap=12)
                line=box(horizontal=True,gap=12)
                line.addWidget(avatar("周"+DAYS[day-1],50,10))
                words=box(gap=1)
                words.addWidget(Elided(join(f"第 {first}–{last} 节",f"{hall} {room}"),16,INK,True))
                words.addWidget(Elided(f"第 {spans([r['教学周'] for r in part])} 周，共 {len(part)} 次",13,GREY))
                line.addLayout(words,1)
                shown=self.opened==key
                def toggle(k=key,shown=shown):
                    self.opened=None if shown else k
                    self.redraw()
                line.addWidget(button("收起" if shown else "按周调整",toggle,"" if shown else "soft"))
                stack.addLayout(line)
                if shown:
                    cards=[]
                    for r in part:
                        w=Card(lambda r=r:self.details(r,"排课记录"))
                        week=box(w,True,pad=(14,8,8,8),gap=8)
                        week.addWidget(label(f"第 {r['教学周']} 周",14,INK,True))
                        week.addStretch()
                        week.addWidget(actions_row(self.row_actions("排课记录",r)))
                        cards.append(w)
                    stack.addWidget(CardGrid(cards,235))
                yield card
        self.browse("排课记录",rows,render,name=f"{section['课程名称']}{section['班级编号']}排课",add="排课",
                    preset={"教学班编号":section["教学班编号"]})

    # ---- 管理员：账号与权限 ----
    def access(self):
        {"用户账号":self.accounts,"角色":self.roles,"权限":self.permissions,"用户角色":self.role_users,"角色权限":self.role_permissions}[self.tab]()

    def accounts(self):
        wide=self.win.width()>1100
        def cells(r):
            yield Elided(r["用户名"],14,INK,True)
            yield Elided(r["姓名"] or "未建档",14,INK if r["姓名"] else GREY)
            yield Elided((r["角色"] or "未分配").replace(",","、"),14,INK if r["角色"] else GREY)
            state=r["审核状态"] if r["审核状态"]!="已通过" else r["账号状态"]
            yield self.mark(state,{"待审核":WAIT,"启用":GOOD}.get(state,BAD))
            acts=self.row_actions("用户账号",r)
            yield actions_row(acts,2 if wide else 1) if acts else label("当前账号",13,GREY)
        heads=(("用户名",3),("姓名",2),("角色",2),("状态",2),("操作",1))
        tests={"":lambda r:True,"待审核":lambda r:r["审核状态"]=="待审核","已通过":lambda r:r["审核状态"]=="已通过",
               "未通过":lambda r:r["审核状态"]=="未通过","禁用":lambda r:r["审核状态"]=="已通过" and r["账号状态"]=="禁用"}
        orders={"待审核优先":lambda r:(r["审核状态"]!="待审核",r["用户编号"]),"按用户名":lambda r:r["用户名"],"注册时间从新到旧":lambda r:-r["注册时间"].timestamp()}
        self.browse("用户账号",self.rows("用户账号"),
                    lambda found:[self.people_list(heads,found,cells,lambda r:self.details(r,"用户账号"),278 if wide else 180)],
                    tests,orders,hint="搜索用户名、姓名或角色")

    def roles(self):
        users,grants=defaultdict(int),defaultdict(int)
        for r in self.rows("用户角色"):
            users[r["角色编号"]]+=1
        for r in self.rows("角色权限"):
            grants[r["角色编号"]]+=1
        tabs=self.sections()[self.page][1]
        def card(r):
            w=Card(lambda:self.details(r,"角色"))
            stack=box(w,pad=(18,16,18,14),gap=6)
            stack.addWidget(Elided(r["角色名称"],18,INK,True))
            stack.addWidget(Elided(r["角色说明"] or "暂无说明",13,INK if r["角色说明"] else GREY))
            stack.addWidget(label(join(*[text for tab,text in (("用户角色",f"{users[r['角色编号']]} 个账号"),("角色权限",f"{grants[r['角色编号']]} 项权限")) if tab in tabs]),12,GREY))
            stack.addStretch()
            line=box(horizontal=True,gap=7)
            if "角色权限" in tabs:
                line.addWidget(button("查看权限",lambda:self.go(self.page,"角色权限",course=r["角色编号"]),"soft"))
            line.addWidget(actions_row([(t,f,"" if k=="primary" else k) for t,f,k in self.row_actions("角色",r)]),1)
            stack.addLayout(line)
            return w
        self.browse("角色",self.rows("角色"),lambda found:self.card_pages(found,card))

    def permissions(self):
        def card(r):
            w=Card(lambda:self.details(r,"权限"))
            stack=box(w,pad=(16,13,16,12),gap=5)
            stack.addWidget(Elided(r["权限名称"],15,INK,True))
            stack.addWidget(Elided("对象："+r["操作对象"],12,GREY))
            self.card_actions(stack,"权限",r)
            return w
        def render(found):
            for kind in sorted({r["操作类型"] for r in found}):
                part=[r for r in found if r["操作类型"]==kind]
                yield self.section_line(kind,f"{len(part)} 项")
                yield CardGrid([card(r) for r in part],200)
        self.browse("权限",self.rows("权限"),render)

    def pick_role(self,table):
        """角色选择按钮，返回所选角色编号和该角色的记录。"""
        rows=self.rows(table)
        names={r["角色编号"]:r["角色名称"] for r in self.rows("角色")} or {r["角色编号"]:f"角色 {r['角色编号']}" for r in rows}
        if self.course not in names:
            self.course=next(iter(names),None)
        self.shelf().addLayout(chips([(k,name) for k,name in names.items()],self.course,self.pick_course))
        return names.get(self.course,""),[r for r in rows if r["角色编号"]==self.course]

    def role_users(self):
        role,rows=self.pick_role("用户角色")
        users={r["用户编号"]:r for r in self.rows("用户账号")}
        def cells(r):
            u=users.get(r["用户编号"],{})
            yield Elided(u.get("用户名") or f"用户 {r['用户编号']}",14,INK,True)
            yield Elided(u.get("姓名") or "未建档",14,INK if u.get("姓名") else GREY)
            state=u.get("审核状态") if u.get("审核状态")!="已通过" else u.get("账号状态")
            yield self.mark(state or "—",{"待审核":WAIT,"启用":GOOD}.get(state,BAD) if state else "")
            yield actions_row(self.row_actions("用户角色",r))
        heads=(("用户名",3),("姓名",3),("状态",2),("操作",1))
        self.browse("用户角色",rows,lambda found:[self.people_list(heads,found,cells,lambda r:self.details(users.get(r["用户编号"],r),"用户账号"),76)],
                    name=role+"账号",preset={"角色编号":self.course})

    def role_permissions(self):
        role,rows=self.pick_role("角色权限")
        known={r["权限编号"]:r for r in self.rows("权限")}
        def render(found):
            groups=defaultdict(list)
            for r in found:
                groups[known.get(r["权限编号"],{}).get("操作类型","其他")].append(r)
            for kind,part in sorted(groups.items()):
                card=panel()
                line=box(card,True,pad=(20,14,20,14),gap=14)
                words=box(gap=1)
                words.addWidget(title(kind,17))
                words.addWidget(label(f"{len(part)} 项",12,GREY))
                line.addLayout(words,1)
                line.addWidget(Flow([self.link_tag("角色权限",r,known.get(r["权限编号"],{}).get("权限名称",str(r["权限编号"]))) for r in part]),5)
                yield card
        self.browse("角色权限",rows,render,name=role+"权限",preset={"角色编号":self.course})
