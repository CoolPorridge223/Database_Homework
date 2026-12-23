"""学业过程管理系统的业务规则、权限检查和 MySQL 数据访问。"""
import hashlib
import hmac
import re
import secrets
from datetime import datetime
import pymysql

PEOPLE = {"学生": "学号 姓名 性别 出生日期 班级编号 联系电话 邮箱", "教师": "教师编号 姓名 职称 联系电话 邮箱",
          "辅导员": "辅导员编号 姓名 联系电话 邮箱", "管理员": "管理员编号 姓名 联系电话"}
# All SQL identifiers come from these allowlists.
TABLES = {
    "专业": ("专业编号", "专业名称", "维护专业"),
    "行政班": ("班级编号", "入学年份 专业编号 辅导员编号", "维护行政班"),
    "课程": ("课程编号", "课程名称 学分 课程简介", "维护课程"),
    "课程先修": ("当前课程编号 先修课程编号", "", "维护先修关系"),
    "学期": ("学期编号", "学年 学期序号 选课开始时间 选课截止时间 成绩截止时间", "维护学期"),
    "教室": ("教室编号", "教学楼 房间号 座位数", "维护教室"),
    "教学班": ("教学班编号", "班级编号 选课容量 课程编号 教师编号 学期编号", "维护教学班"),
    "排课记录": ("教学班编号 教学周 星期 开始节次", "结束节次 教室编号", "维护排课"),
    "角色": ("角色编号", "角色名称 角色说明", "维护角色"),
    "权限": ("权限编号", "权限名称 操作对象 操作类型", "维护权限"),
    "用户角色": ("用户编号 角色编号", "", "分配用户角色"),
    "角色权限": ("角色编号 权限编号", "", "授予角色权限"),
}
for role, cols in PEOPLE.items():
    key, fields = cols.split(" ", 1)
    TABLES[role] = (key, fields, "维护账号状态" if role == "管理员" else "维护" + role)
AUTO = {"学期", "教室", "教学班", "角色", "权限"}
NUMBERS = set("用户编号 教学班编号 角色编号 权限编号 学期编号 教室编号 学年 入学年份 学期序号 教学周 星期 开始节次 结束节次 座位数 选课容量".split())
OPTIONAL = {"联系电话", "邮箱", "课程简介", "角色说明", "评价内容"}


class Problem(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def check(ok, msg, status=400):
    if not ok:
        raise Problem(msg, status)


def value(d, k, required=True, limit=255):
    v = d.get(k)
    check(v is None or type(v) in (str, int, float), f"{k}格式错误")
    v = "" if v is None else str(v).strip()
    check(not required or v, f"请填写{k}")
    check(len(v) <= limit, f"{k}最多 {limit} 个字符")
    return v or None


def number(d, k, low=1, high=4294967295):
    v = value(d, k, limit=10)
    check(re.fullmatch("[0-9]+", v) and low <= int(v) <= high, f"{k}须为 {low} 至 {high} 的整数")
    return int(v)


def clean(d, k):
    if k in NUMBERS:
        return number(d, k)
    v = value(d, k, k not in OPTIONAL, 10000 if k == '课程简介' else 255)
    if k == '学分':
        check(re.fullmatch(r"[0-9]{1,3}(\.[0-9]{1,2})?", v) and float(v)>0, "学分须为正数，最多两位小数")
    if k == "邮箱" and v:
        check(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", v), "邮箱格式不正确")
    if k.endswith("时间"):
        try:
            return datetime.fromisoformat(v).replace(tzinfo=None)
        except ValueError:
            raise Problem("请填写完整的日期和时间")
    return v


def password_hash(password):
    check(isinstance(password, str) and 8 <= len(password) <= 128 and password.strip(), "密码长度须为 8 至 128 位")
    salt = secrets.token_hex(12)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 600000)
    return "$".join(("pbkdf2:sha256:600000",salt,digest.hex()))


def verify(password, encoded):
    if not isinstance(password, str) or not 1 <= len(password) <= 128:
        return False
    m = re.fullmatch(r"pbkdf2:sha256:(\d{1,7})\$([^$]+)\$([a-f0-9]{64})", encoded)
    if not m or not 1 <= int(m[1]) <= 3000000:
        return False
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), m[2].encode(), int(m[1]))
    return hmac.compare_digest(digest.hex(), m[3])


class Academic:
    def __init__(self, conn):
        self.c = conn.cursor(pymysql.cursors.DictCursor)
        self.c.execute("SET NAMES utf8mb4 COLLATE utf8mb4_0900_as_cs")
        self.c.execute("SET SESSION time_zone='+08:00'")
        self.c.execute("SET SESSION TRANSACTION ISOLATION LEVEL READ COMMITTED")

    def rows(self, sql, *args):
        self.c.execute(sql, args)
        return list(self.c.fetchall())

    def first(self, sql, *args):
        self.c.execute(sql, args)
        return self.c.fetchone()

    def change(self, sql, *args):
        check(self.c.execute(sql, args) == 1, "记录不存在或内容未变化", 409)

    def insert(self, table, data):
        columns = ",".join(data)
        params = ",".join(["%s"] * len(data))
        self.change(f"INSERT INTO {table} ({columns}) VALUES ({params})", *data.values())
        return self.c.lastrowid

    def need(self, permission, *roles):
        check(permission in self.perms and (not roles or self.role in roles), "当前身份无此操作权限", 403)

    def login(self, data):
        role = value(data, "角色")
        check(role in PEOPLE, "请选择登录身份")
        username = value(data,"用户名",limit=50)
        key = PEOPLE[role].split()[0]
        u = self.first("SELECT * FROM 用户账号 WHERE 用户名=%s",username)
        if not u:
            u = self.first(f"""SELECT u.* FROM 用户账号 u JOIN {role} p USING(用户编号)
                             WHERE p.{key}=%s""",username)
        check(u and verify(data.get('密码'), u['密码哈希']), "账号或密码不正确", 401)
        check(u['审核状态'] == '已通过', '账号' + u['审核状态'], 403)
        check(u['账号状态'] == '启用', '账号已禁用，请联系管理员', 403)
        return u['用户编号'], role, hashlib.sha256(u['密码哈希'].encode()).digest()

    def authorize(self, auth, login=False):
        uid, role, fingerprint = auth
        key = PEOPLE[role].split()[0]
        user = self.first(f"""SELECT p.*,u.用户名,u.密码哈希,r.角色编号 FROM 用户账号 u
            JOIN {role} p USING(用户编号) JOIN 用户角色 a USING(用户编号) JOIN 角色 r USING(角色编号)
            WHERE u.用户编号=%s AND r.角色名称=%s AND u.审核状态='已通过' AND u.账号状态='启用'""", uid, role)
        check(user and hmac.compare_digest(fingerprint, hashlib.sha256(user['密码哈希'].encode()).digest()),
              "账号与所选身份不符或未绑定人员档案" if login else "登录已失效，请重新登录", 401)
        self.encoded = user.pop("密码哈希")
        self.user, self.role, self.id, self.uid = user, role, user[key], uid
        self.perms = {p["权限名称"] for p in self.rows("""SELECT 权限名称 FROM 权限
                       JOIN 角色权限 USING(权限编号) WHERE 角色编号=%s""", user["角色编号"])}

        allowed = {
            "教师": "查看学生 查看课程 查看教学班 查看课表 查看选课 录入成绩 修改成绩 查看个人资料",
            "辅导员": "查看学生 查看行政班 查看课程 查看教学班 查看课表 查看选课 查看个人资料"
        }
        if role in allowed:
            self.perms.intersection_update(allowed[role].split())

    def data(self):
        role, uid, can = self.role, self.id, self.perms.__contains__
        admin = role == "管理员"
        out = dict(role=role, me=self.user if can("查看个人资料") else {"姓名":self.user["姓名"],"用户编号":self.uid},
                   permissions=sorted(self.perms), now=self.first("SELECT NOW() t")["t"])
        out["学期"] = self.rows("""SELECT *,NOW()>=选课开始时间 AND NOW()<选课截止时间 AS 开放,
                    NOW()<成绩截止时间 AS 可录分 FROM 学期 ORDER BY 学年 DESC,学期序号 DESC""")
        if can("查看课程"):
            out["课程"] = self.rows("SELECT * FROM 课程 ORDER BY 课程编号")
            out["课程先修"] = self.rows("""SELECT p.*,a.课程名称,b.课程名称 先修课程 FROM 课程先修 p
                JOIN 课程 a ON a.课程编号=p.当前课程编号 JOIN 课程 b ON b.课程编号=p.先修课程编号""")
        if can("查看教室"):
            out["教室"] = self.rows("SELECT * FROM 教室")
        if can("查看行政班") and role in ("辅导员","管理员"):
            out["行政班"] = self.rows("""SELECT x.*,m.专业名称,f.姓名 辅导员 FROM 行政班人数视图 x
                JOIN 专业 m USING(专业编号) JOIN 辅导员 f USING(辅导员编号)
                WHERE %s OR x.辅导员编号=%s""", admin, uid)
        if can("查看教师") and role in ("辅导员","管理员"):
            out["教师"] = self.rows("SELECT * FROM 教师")
        if can("查看学生") and role != "学生":
            condition, args = {
                "教师": ("""EXISTS (SELECT 1 FROM 选课记录 e JOIN 教学班 b USING(教学班编号)
                            WHERE e.学号=s.学号 AND e.退课时间 IS NULL AND b.教师编号=%s)""", (uid,)),
                "辅导员": ("a.辅导员编号=%s", (uid,)), "管理员": ("1", ())
            }[role]
            cols = "s.学号,s.姓名,s.班级编号,s.邮箱" if role == "教师" else "s.*"
            out["学生"] = self.rows(f"""SELECT {cols} FROM 学生 s JOIN 行政班 a USING(班级编号)
                                    WHERE {condition} ORDER BY s.学号""", *args)
        scope, params = {
            "学生": ("e.学号=%s", (uid,)), "教师": ("b.教师编号=%s", (uid,)),
            "辅导员": ("a.辅导员编号=%s", (uid,)), "管理员": ("1", ())
        }[role]
        limited = f"""EXISTS (SELECT 1 FROM 选课记录 e JOIN 学生 s USING(学号)
                 JOIN 行政班 a USING(班级编号) WHERE e.教学班编号=b.教学班编号 AND e.退课时间 IS NULL AND {scope})"""
        cond, args = ("b.教师编号=%s",params) if role == "教师" else (limited,params) if role == "辅导员" else ("1",())
        if role == "学生":   # 只看本班的教学班，已选的他班课程仍保留，以便查看和退课
            cond = """(b.班级编号=%s OR EXISTS (SELECT 1 FROM 选课记录 e
                WHERE e.教学班编号=b.教学班编号 AND e.学号=%s AND e.退课时间 IS NULL))"""
            args = (self.user["班级编号"],uid)
        if can("查看教学班"):
            out["教学班"] = self.rows(f"""SELECT b.*,k.课程名称,k.学分,t.姓名 教师,
                (SELECT COUNT(*) FROM 选课记录 x WHERE x.教学班编号=b.教学班编号 AND x.退课时间 IS NULL) 已选人数
                FROM 教学班 b JOIN 课程 k USING(课程编号) JOIN 教师 t USING(教师编号)
                WHERE {cond} ORDER BY b.教学班编号""", *args)
        if can("查看课表"):
            out["排课记录"] = self.rows(f"""SELECT p.*,b.学期编号,b.班级编号,k.课程名称,t.姓名 教师,r.教学楼,r.房间号
                FROM 排课记录 p JOIN 教学班 b USING(教学班编号) JOIN 教室 r USING(教室编号)
                JOIN 课程 k USING(课程编号) JOIN 教师 t USING(教师编号)
                WHERE {cond} ORDER BY 教学周,星期,开始节次""", *args)
        joins = """ JOIN 学生 s ON e.学号=s.学号 JOIN 行政班 a ON a.班级编号=s.班级编号
                JOIN 教学班 b ON b.教学班编号=e.教学班编号 JOIN 课程 k ON k.课程编号=b.课程编号 """
        if can("查看选课"):
            active = "AND e.退课时间 IS NULL" if role=="教师" else ""
            out["选课记录"] = self.rows(f"""SELECT e.*,s.姓名,s.班级编号,b.学期编号,b.班级编号 开课班级,k.课程编号,k.课程名称,k.学分,
                t.姓名 教师 FROM 选课详情视图 e {joins} JOIN 教师 t ON t.教师编号=b.教师编号
                WHERE {scope} {active} ORDER BY b.学期编号 DESC,b.教学班编号,e.学号""", *params)
        if can("查看成绩变更") and role != "学生":
            out["成绩修改记录"] = self.rows(f"""SELECT e.*,s.姓名,s.班级编号,b.学期编号,b.班级编号 开课班级,k.课程名称
                FROM 成绩修改详情视图 e {joins} WHERE {scope} ORDER BY 修改编号 DESC""", *params)
        if can("查看课程评价") or (role=="学生" and can("提交课程评价")):
            author = "e.学号,s.姓名," if admin else ""
            out["课程评价"] = self.rows(f"""SELECT {author}e.教学班编号,e.评分,e.评价内容,e.评价时间,
                b.学期编号,b.班级编号 开课班级,k.课程编号,k.课程名称 FROM 课程评价 e {joins}
                WHERE {scope} ORDER BY e.评价时间 DESC""", *params)
        if role=="学生" and can("提交课程评价") and can("查看选课"):
            reviewed={r["课程编号"] for r in out["课程评价"]}
            out["待评价"]=[r for r in out["选课记录"] if not r["退课时间"] and r["课程编号"] not in reviewed]
        if role in ("教师","辅导员"):
            codes={r["课程编号"] for key in ("教学班","选课记录") for r in out.get(key,[])}
            if "课程" in out:
                out["课程"]=[r for r in out["课程"] if r["课程编号"] in codes]
                out["课程先修"]=[r for r in out["课程先修"] if r["当前课程编号"] in codes]
        if role=="辅导员" and can("查看选课"):
            out["班级统计"]=class_summary([r for r in out["选课记录"] if not r["退课时间"]])
        if admin:
            out["schema"] = {k:[a,b,k in AUTO] for k,(a,b,p) in TABLES.items() if can(p)}
            for table in ["专业","辅导员","管理员","角色","权限","用户角色","角色权限"]:
                if can(TABLES[table][2]):
                    out[table] = self.rows(f"SELECT * FROM {table}")
            if can("查看账号"):
                out["用户账号"] = self.rows("""SELECT u.用户编号,u.用户名,u.审核状态,u.账号状态,u.注册时间,
                    u.审核管理员编号,COALESCE(s.姓名,t.姓名,f.姓名,m.姓名) 姓名,
                    (SELECT GROUP_CONCAT(r.角色名称) FROM 用户角色 a JOIN 角色 r USING(角色编号)
                     WHERE a.用户编号=u.用户编号) 角色 FROM 用户账号 u LEFT JOIN 学生 s USING(用户编号)
                    LEFT JOIN 教师 t USING(用户编号) LEFT JOIN 辅导员 f USING(用户编号)
                    LEFT JOIN 管理员 m USING(用户编号) ORDER BY u.审核状态='待审核' DESC,u.用户编号""")
        return out

    def enrollment(self, d, drop):
        self.need("办理退课" if drop else "办理选课", "学生")
        cid = number(d,"教学班编号")
        course = self.first("""SELECT 选课开始时间<=NOW() AND NOW()<选课截止时间 ok,班级编号
            FROM 教学班 JOIN 学期 USING(学期编号) WHERE 教学班编号=%s FOR UPDATE""", cid)
        check(course and course["ok"], "当前不在选退课时间内")
        self.first("SELECT 学号 FROM 学生 WHERE 学号=%s FOR UPDATE", self.id)
        check(drop or course["班级编号"] == self.user["班级编号"], "只能选择本班的教学班", 403)
        keys = (self.id, cid)
        where = " WHERE 学号=%s AND 教学班编号=%s"
        old = self.first("SELECT * FROM 选课记录" + where + " FOR UPDATE", *keys)
        if drop:
            check(old and old['退课时间'] is None, "没有有效选课")
            check(old["成绩"] is None, "已有成绩，不能退课")
            self.change("UPDATE 选课记录 SET 退课时间=NOW()" + where, *keys)
        elif old:
            check(old['退课时间'] is not None, "你已选择此教学班")
            self.change("UPDATE 选课记录 SET 退课时间=NULL" + where, *keys)
        else:
            self.change("INSERT INTO 选课记录(学号,教学班编号) VALUES(%s,%s)", *keys)

    def review(self, d):
        self.need("提交课程评价", "学生")
        cid=number(d,"教学班编号")
        prior=self.first("""SELECT 1 FROM 课程评价 p JOIN 教学班 b USING(教学班编号)
            JOIN 教学班 target ON target.课程编号=b.课程编号
            WHERE p.学号=%s AND target.教学班编号=%s LIMIT 1""",self.id,cid)
        check(not prior,"您已评价",409)
        self.insert("课程评价", {"学号":self.id, "教学班编号":cid,
                  "评分":number(d,"评分",1,5), "评价内容":value(d,"评价内容",False,3000)})

    def grade(self, d):
        check(self.role == "教师", "仅任课教师可以录分", 403)
        cid, student = number(d,"教学班编号"), value(d,"学号")
        score = number(d,"成绩",0,100)
        row = self.first("""SELECT e.成绩 FROM 选课记录 e JOIN 教学班 b USING(教学班编号)
                WHERE e.学号=%s AND e.教学班编号=%s AND e.退课时间 IS NULL AND b.教师编号=%s FOR UPDATE""",
                student, cid, self.id)
        check(row, "无有效选课或不是本人任课班级", 403)
        old = row["成绩"]
        self.need("录入成绩" if old is None else "修改成绩")
        check(old == d.get("原成绩"), "原成绩已经变化，请刷新后再试",409)
        check(old != score, "新成绩和原成绩相同")
        reason = value(d, "修改原因", old is not None, 500)
        try:
            self.c.execute("SET @grade_teacher=%s,@grade_reason=%s", (self.id, reason))
            self.change("UPDATE 选课记录 SET 成绩=%s WHERE 学号=%s AND 教学班编号=%s AND 退课时间 IS NULL",
                        score, student, cid)
        finally:
            self.c.execute("SET @grade_teacher=NULL,@grade_reason=NULL")


    def contact(self, d):
        table, who = self.role, self.id
        check(not d.get("学号"),"仅可修改本人联系方式",403)
        self.need("查看个人资料")
        fields = ["联系电话"] + ([] if table == "管理员" else ["邮箱"])
        sets = ",".join(f"{k}=%s" for k in fields)
        self.change(f"UPDATE {table} SET {sets} WHERE {PEOPLE[table].split()[0]}=%s",
                    *(clean(d,k) for k in fields),who)

    def password(self, d):
        check(verify(d.get("原密码"),self.encoded), "原密码不正确")
        self.change("UPDATE 用户账号 SET 密码哈希=%s WHERE 用户编号=%s", password_hash(d.get("新密码")),self.uid)

    def register(self, d):
        role = value(d,"角色")
        check(role in PEOPLE and role != "管理员", "请选择可申请的身份")
        rid = self.first("SELECT 角色编号 FROM 角色 WHERE 角色名称=%s",role)
        check(rid, "该身份尚未配置")
        uid = self.insert("用户账号", {"用户名":value(d,"用户名",limit=50),"密码哈希":password_hash(d.get("密码"))})
        self.insert("用户角色",dict(用户编号=uid,**rid))

    def account(self, d):
        user, action = number(d,"用户编号"), value(d,"操作")
        check(user != self.uid, "不能修改自己的账号状态")
        if action in ("已通过","未通过"):
            self.need("审核账号","管理员")
            if action=="已通过":
                check(any(self.first(f"""SELECT 1 FROM {t} JOIN 用户角色 USING(用户编号)
                    JOIN 角色 USING(角色编号) WHERE 用户编号=%s AND 角色名称=%s""",user,t) for t in PEOPLE),
                    "请先为该账号建立匹配的人员档案并分配角色")
            self.change("""UPDATE 用户账号 SET 审核管理员编号=%s,审核状态=%s,账号状态=%s
                           WHERE 用户编号=%s AND 审核状态<>'已通过'""",
                        self.id,action,"启用" if action=="已通过" else "禁用",user)
        elif action == "重置密码":
            self.need("维护账号状态","管理员")
            self.change("UPDATE 用户账号 SET 密码哈希=%s WHERE 用户编号=%s", password_hash(d.get("新密码")),user)
        else:
            self.need("维护账号状态","管理员")
            check(action in ("启用","禁用"), "操作无效")
            self.change("UPDATE 用户账号 SET 账号状态=%s WHERE 用户编号=%s AND 审核状态='已通过'",action,user)

    def maintain(self,d):
        table, op = value(d,"表"), value(d,"操作")
        check(table in TABLES and op in ("新增","编辑","删除"),"无效操作")
        pk, cols, perm = TABLES[table]
        self.need(perm,"管理员")
        keys, fields = pk.split(), cols.split()
        if op=="新增":
            record = {k:clean(d,k) for k in ([] if table in AUTO else keys)+fields}
            if table in PEOPLE:
                self.need("分配用户角色")
                if d.get("用户编号"):
                    user = number(d,"用户编号")
                    check(self.first("SELECT 1 FROM 用户账号 WHERE 用户编号=%s FOR UPDATE",user),"账号不存在")
                else:
                    self.need("审核账号")
                    user = self.insert("用户账号", {"用户名":value(d,"用户名",limit=50),
                        "密码哈希":password_hash(d.get("密码")), "审核管理员编号":self.id,
                        "审核状态":"已通过","账号状态":"启用"})
                record["用户编号"]=user
                rid = self.first("SELECT 角色编号 FROM 角色 WHERE 角色名称=%s",table)
                check(rid, "请先创建对应角色")
                if not self.first("SELECT 1 FROM 用户角色 WHERE 用户编号=%s AND 角色编号=%s", user,rid["角色编号"]):
                    self.insert("用户角色",dict(用户编号=user,**rid))
            if table=="排课记录" and d.get("截止周"):
                end = number(d,"截止周",record["教学周"],255)
                for week in range(record["教学周"], end+1):
                    self.insert(table,{**record,"教学周":week})
            else:
                self.insert(table,record)
            return
        original = d.get("原记录",d)
        check(isinstance(original,dict),"主键格式错误")
        where = " AND ".join(f"{k}=%s" for k in keys)
        args = [clean(original,k) for k in keys]
        old = self.first(f"SELECT * FROM {table} WHERE {where} FOR UPDATE", *args)
        check(old, "记录不存在，刷新后重试",409)
        if table in PEOPLE:
            check(op!="删除","请通过账号管理禁用该人员")
        if table=="角色" and old["角色名称"] in PEOPLE:
            check(op!="删除" and old["角色名称"]==d.get("角色名称"), "内置角色只可修改说明")
        if table=="权限" and self.first("SELECT 1 FROM 角色权限 WHERE 权限编号=%s",*args):
            check(op!="删除" and old["权限名称"]==d.get("权限名称"),"已授权的权限名称不可变更")
        if table=="用户角色":
            check(old["用户编号"]!=self.uid or old["角色编号"]!=self.user["角色编号"],"不能移除自己的登录身份")
        if table=="角色权限" and old["角色编号"]==self.user["角色编号"]:
            check(not self.first("""SELECT 1 FROM 权限 WHERE 权限编号=%s AND 权限名称 IN
                ('授予角色权限','维护角色','维护权限')""",old["权限编号"]), "保留管理员权限配置入口")
        if op=="删除":
            self.change(f"DELETE FROM {table} WHERE {where}",*args)
            return
        if table=="排课记录":
            fields = keys[1:]+fields
        check(fields, "关系变更请先移除再重新添加")
        sets = ",".join(f"{k}=%s" for k in fields)
        self.change(f"UPDATE {table} SET {sets} WHERE {where}",*(clean(d,k) for k in fields),*args)


def class_summary(valid):
    groups={}
    for r in valid:
        key=(r["班级编号"],r["学期编号"],r["课程编号"],r["课程名称"])
        groups.setdefault(key,[]).append(r["成绩"])
    result=[]
    for (group,term,code,name),values in groups.items():
        scores=[v for v in values if v is not None]
        n=len(scores)
        passed=sum(v>=60 for v in scores)
        result.append(dict(班级编号=group,学期编号=term,课程编号=code,课程名称=name,
                           已录入=n,待录入=len(values)-n,平均分=round(sum(scores)/n,2) if n else None,
                           及格率=round(100*passed/n,2) if n else None,不及格=n-passed,
                           最高分=max(scores,default=None),最低分=min(scores,default=None)))
    return result


def run(config, action, body, auth=None):
    with pymysql.connect(**config, connect_timeout=5,read_timeout=20) as db:
        svc = Academic(db)
        try:
            if action=="data":
                svc.c.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
                svc.c.execute("START TRANSACTION WITH CONSISTENT SNAPSHOT, READ ONLY")
            # A common lock also serializes cross-table checks (e.g. schedule vs enrollment).
            if action not in ("login","data"):
                lock = svc.first("SELECT GET_LOCK('academic_process_v2.write',5) ok")
                check(lock["ok"],"系统繁忙，请稍后再试",409)
            if action=="register":
                svc.register(body)
            else:
                if action=="login":
                    auth = svc.login(body)
                check(auth,"请登录",401)
                svc.authorize(auth,action=="login")
                if action=="login":
                    return auth
                if action=="data":
                    return svc.data()
                if action in ("drop","enroll"):
                    svc.enrollment(body,action=="drop")
                else:
                    methods = {"grade":svc.grade,"review":svc.review,"password":svc.password,
                               "contact":svc.contact,"account":svc.account,"maintain":svc.maintain}
                    check(action in methods,"操作不存在",404)
                    methods[action](body)
            db.commit()
            return {"ok":True}
        except Exception:
            db.rollback()
            raise
        # Exiting the connection context always closes it and releases GET_LOCK.

