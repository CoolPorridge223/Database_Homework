"""Aggregate only the active enrollments in the selected period and role scope."""
from collections import defaultdict
from statistics import mean

BANDS=("90分及以上","80–89分","70–79分","60–69分","60分以下")
REPORTS=("班级汇总","个人学期","学业预警","两门及以上","挂科前五","奖学金资格")


def pending_students(rows):
    return len({r["学号"] for r in rows if not r["退课时间"] and r["成绩"] is None})


def reports(rows,tab,limit=10):
    groups=defaultdict(list)
    keys={
        "课程统计":"课程编号 课程名称",
        "班级汇总":"班级编号",
        "挂科前五":"班级编号 课程编号 课程名称",
        "个人学期":"班级编号 学号 姓名 学期编号"
    }.get(tab,"班级编号 学号 姓名").split()
    for row in rows:
        if not row["退课时间"]:
            groups[tuple(row[k] for k in keys)].append(row)
    result=[]
    ranked=defaultdict(list)
    for key,items in sorted(groups.items()):
        data=dict(zip(keys,key))
        graded=[r for r in items if r["成绩"] is not None]
        scores=[r["成绩"] for r in graded]
        failed=[r for r in graded if r["成绩"]<60]
        n=len(scores)
        if tab=="挂科前五":
            if failed:
                ranked[key[0]].append(dict(data,不及格人数=len({r["学号"] for r in failed})))
            continue
        avg=mean(scores) if n else None
        data.update(平均分=round(avg,2) if n else None,及格率=round(100*(n-len(failed))/n,2) if n else None,
                    已录入=n,待录入=len(items)-n)
        if tab=="课程统计":
            del data["待录入"]
            data["待录学生人数"]=pending_students(items)
            data.update(最高分=max(scores,default=None),最低分=min(scores,default=None))
            for i,band in enumerate(BANDS):
                data[band]=sum(min(4,max(0,9-v//10))==i for v in scores)
        elif tab=="班级汇总":
            data.update(选课人数=len({r["学号"] for r in items}),不及格人数=len({r["学号"] for r in failed}))
        else:
            courses={r["课程编号"]:r["课程名称"] for r in failed}
            data.update(不及格课程数=len(courses))
            if tab=="奖学金资格":
                if n:
                    ranked[key[0]].append((avg,data))
                continue
            if len(courses)<{"学业预警":1,"两门及以上":2}.get(tab,0):
                continue
            data["不及格课程"]="、".join(courses.values())
        result.append(data)
    for group in ranked.values():
        if tab=="挂科前五":
            result.extend(sorted(group,key=lambda r:-r["不及格人数"])[:5])
        else:
            for rank,(_,r) in enumerate(sorted(group,key=lambda pair:-pair[0])[:limit],1):
                if not r["不及格课程数"]:
                    result.append(dict(排名=rank,**r))
    return result
