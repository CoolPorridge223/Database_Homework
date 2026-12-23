-- 学业过程管理系统 | 第 3 版结构 | MySQL 8.0.16+ | UTF-8 | 请用 Workbench 打开并整份执行一次
-- 相对 V2：教学班的班号改为班级编号并引用行政班，学生只能选本班的教学班。已有的库请改用 升级-教学班改用班级编号.sql。
-- 新建独立库。若名称已存在请停止，先换一个库名（同时改 CREATE DATABASE 和 USE）。
-- 不包含 DROP、清库、关外键或样例账号。DDL 会隐式提交，发生错误请先检查已创建的对象。
-- 学年存起始年份；教学周逐周登记；星期一为 1。时间均按学校当地时间。
SET NAMES utf8mb4 COLLATE utf8mb4_0900_as_cs;
SET SESSION time_zone = '+08:00';
SET SESSION sql_mode = 'STRICT_TRANS_TABLES,ONLY_FULL_GROUP_BY,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION';
CREATE DATABASE academic_process_v2 CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_as_cs;
USE academic_process_v2;

-- 01  专业
-- 专业名称唯一。
CREATE TABLE 专业 (
    专业编号 VARCHAR(20) NOT NULL,
    专业名称 VARCHAR(100) NOT NULL,
    PRIMARY KEY (专业编号),
    UNIQUE KEY uk_01_1 (专业名称),
    CONSTRAINT ck_01_1 CHECK (CHAR_LENGTH(TRIM(专业编号)) > 0),
    CONSTRAINT ck_01_2 CHECK (CHAR_LENGTH(TRIM(专业名称)) > 0)
) ENGINE=InnoDB;

-- 16  用户账号
-- 仅审核管理员编号可空。用户名唯一。审核状态限“待审核”“已通过”“未通过”，默认待审核。待审核时审核管理员编号为空，审核完成后必填。账号状态限“启用”“禁用”，默认禁用，只有审核通过后才能启用。
CREATE TABLE 用户账号 (
    用户编号 INT UNSIGNED NOT NULL AUTO_INCREMENT,
    用户名 VARCHAR(50) NOT NULL,
    密码哈希 VARCHAR(255) NOT NULL,
    注册时间 DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    审核状态 VARCHAR(3) NOT NULL DEFAULT '待审核',
    账号状态 VARCHAR(2) NOT NULL DEFAULT '禁用',
    审核管理员编号 VARCHAR(20) NULL DEFAULT NULL,
    PRIMARY KEY (用户编号),
    UNIQUE KEY uk_16_1 (用户名),
    CONSTRAINT ck_16_1 CHECK (审核状态 IN ('待审核','已通过','未通过')),
    CONSTRAINT ck_16_2 CHECK (账号状态 IN ('启用','禁用')),
    CONSTRAINT ck_16_3 CHECK ((审核状态 = '待审核' AND 审核管理员编号 IS NULL) OR (审核状态 <> '待审核' AND 审核管理员编号 IS NOT NULL)),
    CONSTRAINT ck_16_4 CHECK (账号状态 = '禁用' OR 审核状态 = '已通过'),
    CONSTRAINT ck_16_5 CHECK (CHAR_LENGTH(TRIM(用户名)) > 0),
    CONSTRAINT ck_16_6 CHECK (CHAR_LENGTH(TRIM(密码哈希)) > 0)
) ENGINE=InnoDB;

-- 06  管理员
-- 联系电话可空。用户编号唯一。
CREATE TABLE 管理员 (
    管理员编号 VARCHAR(20) NOT NULL,
    姓名 VARCHAR(50) NOT NULL,
    联系电话 VARCHAR(25) NULL DEFAULT NULL,
    用户编号 INT UNSIGNED NOT NULL,
    PRIMARY KEY (管理员编号),
    UNIQUE KEY uk_06_1 (用户编号),
    CONSTRAINT ck_06_1 CHECK (CHAR_LENGTH(TRIM(管理员编号)) > 0),
    CONSTRAINT ck_06_2 CHECK (CHAR_LENGTH(TRIM(姓名)) > 0),
    CONSTRAINT fk_06_1 FOREIGN KEY (用户编号) REFERENCES 用户账号 (用户编号)
) ENGINE=InnoDB;

-- 两表相互引用，待管理员表创建后补上审核外码。
ALTER TABLE 用户账号 ADD CONSTRAINT fk_16_1 FOREIGN KEY (审核管理员编号) REFERENCES 管理员 (管理员编号);

-- 04  辅导员
-- 联系电话、邮箱可空。用户编号唯一。
CREATE TABLE 辅导员 (
    辅导员编号 VARCHAR(20) NOT NULL,
    姓名 VARCHAR(50) NOT NULL,
    联系电话 VARCHAR(25) NULL DEFAULT NULL,
    邮箱 VARCHAR(254) NULL DEFAULT NULL,
    用户编号 INT UNSIGNED NOT NULL,
    PRIMARY KEY (辅导员编号),
    UNIQUE KEY uk_04_1 (用户编号),
    CONSTRAINT ck_04_1 CHECK (CHAR_LENGTH(TRIM(辅导员编号)) > 0),
    CONSTRAINT ck_04_2 CHECK (CHAR_LENGTH(TRIM(姓名)) > 0),
    CONSTRAINT fk_04_1 FOREIGN KEY (用户编号) REFERENCES 用户账号 (用户编号)
) ENGINE=InnoDB;

-- 05  教师
-- 联系电话、邮箱可空。用户编号唯一。
CREATE TABLE 教师 (
    教师编号 VARCHAR(20) NOT NULL,
    姓名 VARCHAR(50) NOT NULL,
    职称 VARCHAR(50) NOT NULL,
    联系电话 VARCHAR(25) NULL DEFAULT NULL,
    邮箱 VARCHAR(254) NULL DEFAULT NULL,
    用户编号 INT UNSIGNED NOT NULL,
    PRIMARY KEY (教师编号),
    UNIQUE KEY uk_05_1 (用户编号),
    CONSTRAINT ck_05_1 CHECK (CHAR_LENGTH(TRIM(教师编号)) > 0),
    CONSTRAINT ck_05_2 CHECK (CHAR_LENGTH(TRIM(姓名)) > 0),
    CONSTRAINT ck_05_3 CHECK (CHAR_LENGTH(TRIM(职称)) > 0),
    CONSTRAINT fk_05_1 FOREIGN KEY (用户编号) REFERENCES 用户账号 (用户编号)
) ENGINE=InnoDB;

-- 02  行政班
-- 入学年份为四位整数。每个行政班属于一个专业，由一名辅导员负责。班级人数由学生表按班级编号统计，无学生时为 0，不在本表存储。
CREATE TABLE 行政班 (
    班级编号 VARCHAR(20) NOT NULL,
    入学年份 SMALLINT UNSIGNED NOT NULL,
    专业编号 VARCHAR(20) NOT NULL,
    辅导员编号 VARCHAR(20) NOT NULL,
    PRIMARY KEY (班级编号),
    CONSTRAINT ck_02_1 CHECK (入学年份 BETWEEN 1000 AND 9999),
    CONSTRAINT ck_02_2 CHECK (CHAR_LENGTH(TRIM(班级编号)) > 0),
    CONSTRAINT fk_02_1 FOREIGN KEY (专业编号) REFERENCES 专业 (专业编号),
    CONSTRAINT fk_02_2 FOREIGN KEY (辅导员编号) REFERENCES 辅导员 (辅导员编号)
) ENGINE=InnoDB;

-- 03  学生
-- 联系电话、邮箱可空。性别为男或女，出生日期不晚于当天。用户编号唯一。学生本人不得修改学号和姓名。
CREATE TABLE 学生 (
    学号 VARCHAR(20) NOT NULL,
    姓名 VARCHAR(50) NOT NULL,
    性别 CHAR(1) NOT NULL,
    出生日期 DATE NOT NULL,
    联系电话 VARCHAR(25) NULL DEFAULT NULL,
    邮箱 VARCHAR(254) NULL DEFAULT NULL,
    班级编号 VARCHAR(20) NOT NULL,
    用户编号 INT UNSIGNED NOT NULL,
    PRIMARY KEY (学号),
    UNIQUE KEY uk_03_1 (用户编号),
    CONSTRAINT ck_03_1 CHECK (性别 IN ('男','女')),
    CONSTRAINT ck_03_2 CHECK (CHAR_LENGTH(TRIM(学号)) > 0),
    CONSTRAINT ck_03_3 CHECK (CHAR_LENGTH(TRIM(姓名)) > 0),
    CONSTRAINT fk_03_1 FOREIGN KEY (班级编号) REFERENCES 行政班 (班级编号),
    CONSTRAINT fk_03_2 FOREIGN KEY (用户编号) REFERENCES 用户账号 (用户编号)
) ENGINE=InnoDB;

-- 17  角色
-- 角色说明可空，角色名称唯一。
CREATE TABLE 角色 (
    角色编号 INT UNSIGNED NOT NULL AUTO_INCREMENT,
    角色名称 VARCHAR(50) NOT NULL,
    角色说明 VARCHAR(255) NULL DEFAULT NULL,
    PRIMARY KEY (角色编号),
    UNIQUE KEY uk_17_1 (角色名称),
    CONSTRAINT ck_17_1 CHECK (CHAR_LENGTH(TRIM(角色名称)) > 0)
) ENGINE=InnoDB;

-- 18  权限
-- 权限名称唯一，操作对象与操作类型组合唯一。
CREATE TABLE 权限 (
    权限编号 INT UNSIGNED NOT NULL AUTO_INCREMENT,
    权限名称 VARCHAR(100) NOT NULL,
    操作对象 VARCHAR(100) NOT NULL,
    操作类型 VARCHAR(50) NOT NULL,
    PRIMARY KEY (权限编号),
    UNIQUE KEY uk_18_1 (权限名称),
    UNIQUE KEY uk_18_2 (操作对象, 操作类型),
    CONSTRAINT ck_18_1 CHECK (CHAR_LENGTH(TRIM(权限名称)) > 0),
    CONSTRAINT ck_18_2 CHECK (CHAR_LENGTH(TRIM(操作对象)) > 0),
    CONSTRAINT ck_18_3 CHECK (CHAR_LENGTH(TRIM(操作类型)) > 0)
) ENGINE=InnoDB;

-- 19  用户角色
-- 同一账号可以分配多个角色，同一角色也可分配给多个账号。同一账号不得重复分配同一角色。
CREATE TABLE 用户角色 (
    用户编号 INT UNSIGNED NOT NULL,
    角色编号 INT UNSIGNED NOT NULL,
    PRIMARY KEY (用户编号, 角色编号),
    CONSTRAINT fk_19_1 FOREIGN KEY (用户编号) REFERENCES 用户账号 (用户编号),
    CONSTRAINT fk_19_2 FOREIGN KEY (角色编号) REFERENCES 角色 (角色编号)
) ENGINE=InnoDB;

-- 20  角色权限
-- 同一角色可获得多项权限，同一权限也可授予多个角色。同一角色不得重复获得同一权限。
CREATE TABLE 角色权限 (
    角色编号 INT UNSIGNED NOT NULL,
    权限编号 INT UNSIGNED NOT NULL,
    PRIMARY KEY (角色编号, 权限编号),
    CONSTRAINT fk_20_1 FOREIGN KEY (角色编号) REFERENCES 角色 (角色编号),
    CONSTRAINT fk_20_2 FOREIGN KEY (权限编号) REFERENCES 权限 (权限编号)
) ENGINE=InnoDB;

-- 07  课程
-- 课程简介可空，学分大于 0。
CREATE TABLE 课程 (
    课程编号 VARCHAR(20) NOT NULL,
    课程名称 VARCHAR(100) NOT NULL,
    学分 DECIMAL(5,2) NOT NULL,
    课程简介 TEXT NULL DEFAULT NULL,
    PRIMARY KEY (课程编号),
    CONSTRAINT ck_07_1 CHECK (学分 > 0),
    CONSTRAINT ck_07_2 CHECK (CHAR_LENGTH(TRIM(课程编号)) > 0),
    CONSTRAINT ck_07_3 CHECK (CHAR_LENGTH(TRIM(课程名称)) > 0)
) ENGINE=InnoDB;

-- 08  课程先修
-- 当前课程编号与先修课程编号必须不同。新增先修关系时须检查整条先修路径，不能形成循环。
CREATE TABLE 课程先修 (
    当前课程编号 VARCHAR(20) NOT NULL,
    先修课程编号 VARCHAR(20) NOT NULL,
    PRIMARY KEY (当前课程编号, 先修课程编号),
    CONSTRAINT ck_08_1 CHECK (当前课程编号 <> 先修课程编号),
    CONSTRAINT fk_08_1 FOREIGN KEY (当前课程编号) REFERENCES 课程 (课程编号),
    CONSTRAINT fk_08_2 FOREIGN KEY (先修课程编号) REFERENCES 课程 (课程编号)
) ENGINE=InnoDB;

-- 09  学期
-- 学年与学期序号组合唯一，序号为 1 或 2。选课开始时间＜选课截止时间＜成绩截止时间。
CREATE TABLE 学期 (
    学期编号 INT UNSIGNED NOT NULL AUTO_INCREMENT,
    学年 SMALLINT UNSIGNED NOT NULL COMMENT '起始年份，如 2026 代表 2026-2027 学年',
    学期序号 TINYINT UNSIGNED NOT NULL,
    选课开始时间 DATETIME NOT NULL,
    选课截止时间 DATETIME NOT NULL,
    成绩截止时间 DATETIME NOT NULL,
    PRIMARY KEY (学期编号),
    UNIQUE KEY uk_09_1 (学年, 学期序号),
    CONSTRAINT ck_09_1 CHECK (学年 BETWEEN 1000 AND 9998),
    CONSTRAINT ck_09_2 CHECK (学期序号 IN (1,2)),
    CONSTRAINT ck_09_3 CHECK (选课开始时间 < 选课截止时间 AND 选课截止时间 < 成绩截止时间)
) ENGINE=InnoDB;

-- 11  教室
-- 教学楼与房间号组合唯一，座位数为正整数。
CREATE TABLE 教室 (
    教室编号 INT UNSIGNED NOT NULL AUTO_INCREMENT,
    教学楼 VARCHAR(50) NOT NULL,
    房间号 VARCHAR(20) NOT NULL,
    座位数 SMALLINT UNSIGNED NOT NULL,
    PRIMARY KEY (教室编号),
    UNIQUE KEY uk_11_1 (教学楼, 房间号),
    CONSTRAINT ck_11_1 CHECK (座位数 > 0),
    CONSTRAINT ck_11_2 CHECK (CHAR_LENGTH(TRIM(教学楼)) > 0),
    CONSTRAINT ck_11_3 CHECK (CHAR_LENGTH(TRIM(房间号)) > 0)
) ENGINE=InnoDB;

-- 10  教学班
-- 选课容量为正整数。每个教学班面向一个行政班，课程编号、学期编号和班级编号组合唯一。已有学生选课后不能更换班级。任课教师固定，选课容量不得超过所用任一教室的座位数。
CREATE TABLE 教学班 (
    教学班编号 INT UNSIGNED NOT NULL AUTO_INCREMENT,
    选课容量 SMALLINT UNSIGNED NOT NULL,
    课程编号 VARCHAR(20) NOT NULL,
    教师编号 VARCHAR(20) NOT NULL,
    学期编号 INT UNSIGNED NOT NULL,
    班级编号 VARCHAR(20) NOT NULL,
    PRIMARY KEY (教学班编号),
    UNIQUE KEY uk_10_1 (课程编号, 学期编号, 班级编号),
    KEY ix_10_1 (教师编号, 学期编号),
    CONSTRAINT ck_10_2 CHECK (选课容量 > 0),
    CONSTRAINT fk_10_1 FOREIGN KEY (课程编号) REFERENCES 课程 (课程编号),
    CONSTRAINT fk_10_2 FOREIGN KEY (教师编号) REFERENCES 教师 (教师编号),
    CONSTRAINT fk_10_3 FOREIGN KEY (学期编号) REFERENCES 学期 (学期编号),
    CONSTRAINT fk_10_4 FOREIGN KEY (班级编号) REFERENCES 行政班 (班级编号)
) ENGINE=InnoDB;

-- 12  排课记录
-- 教学周和节次为正整数，星期取 1～7，开始节次≤结束节次。同一学期、教学周和星期内，同一教室、教师或教学班的上课区间不得重叠。
CREATE TABLE 排课记录 (
    教学班编号 INT UNSIGNED NOT NULL,
    教学周 TINYINT UNSIGNED NOT NULL,
    星期 TINYINT UNSIGNED NOT NULL,
    开始节次 TINYINT UNSIGNED NOT NULL,
    结束节次 TINYINT UNSIGNED NOT NULL,
    教室编号 INT UNSIGNED NOT NULL,
    PRIMARY KEY (教学班编号, 教学周, 星期, 开始节次),
    UNIQUE KEY uk_12_1 (教学班编号, 教学周, 星期, 结束节次),
    KEY ix_12_1 (教室编号, 教学周, 星期, 开始节次),
    CONSTRAINT ck_12_1 CHECK (教学周 > 0),
    CONSTRAINT ck_12_2 CHECK (星期 BETWEEN 1 AND 7),
    CONSTRAINT ck_12_3 CHECK (开始节次 > 0 AND 开始节次 <= 结束节次),
    CONSTRAINT fk_12_1 FOREIGN KEY (教学班编号) REFERENCES 教学班 (教学班编号),
    CONSTRAINT fk_12_2 FOREIGN KEY (教室编号) REFERENCES 教室 (教室编号)
) ENGINE=InnoDB;

-- 13  选课记录
-- 退课时间、成绩可空。退课时间为空表示已选，非空表示已退。退课时间不得早于选课时间，已退时成绩须为空。成绩若有值，须为 0～100 的整数。退后重选时更新原记录的选课时间并清空退课时间。
CREATE TABLE 选课记录 (
    学号 VARCHAR(20) NOT NULL,
    教学班编号 INT UNSIGNED NOT NULL,
    选课时间 DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    退课时间 DATETIME NULL DEFAULT NULL,
    成绩 TINYINT UNSIGNED NULL DEFAULT NULL,
    PRIMARY KEY (学号, 教学班编号),
    KEY ix_13_1 (教学班编号, 退课时间),
    CONSTRAINT ck_13_1 CHECK (成绩 IS NULL OR 成绩 BETWEEN 0 AND 100),
    CONSTRAINT ck_13_2 CHECK (退课时间 IS NULL OR (退课时间 >= 选课时间 AND 成绩 IS NULL)),
    CONSTRAINT fk_13_1 FOREIGN KEY (学号) REFERENCES 学生 (学号),
    CONSTRAINT fk_13_2 FOREIGN KEY (教学班编号) REFERENCES 教学班 (教学班编号)
) ENGINE=InnoDB;

-- 14  课程评价
-- 评价内容可空。评分为 1～5 的整数。仅能评价本人有效选课，每次选课至多评价一次，评价时间不早于选课时间。
CREATE TABLE 课程评价 (
    学号 VARCHAR(20) NOT NULL,
    教学班编号 INT UNSIGNED NOT NULL,
    评分 TINYINT UNSIGNED NOT NULL,
    评价内容 TEXT NULL DEFAULT NULL,
    评价时间 DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (学号, 教学班编号),
    CONSTRAINT ck_14_1 CHECK (评分 BETWEEN 1 AND 5),
    CONSTRAINT fk_14_1 FOREIGN KEY (学号, 教学班编号) REFERENCES 选课记录 (学号, 教学班编号)
) ENGINE=InnoDB;

-- 15  成绩修改记录
-- 修改编号由系统自增生成。原成绩和新成绩均为 0～100 的整数且两者不同，修改原因不得为空白。仅限该教学班的固定任课教师在成绩截止前改分。通过教学班编号关联教学班表取得教师编号。
CREATE TABLE 成绩修改记录 (
    修改编号 BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    修改时间 DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    原成绩 TINYINT UNSIGNED NOT NULL,
    新成绩 TINYINT UNSIGNED NOT NULL,
    修改原因 VARCHAR(500) NOT NULL,
    学号 VARCHAR(20) NOT NULL,
    教学班编号 INT UNSIGNED NOT NULL,
    PRIMARY KEY (修改编号),
    KEY ix_15_1 (学号, 教学班编号, 修改时间),
    CONSTRAINT ck_15_1 CHECK (原成绩 BETWEEN 0 AND 100 AND 新成绩 BETWEEN 0 AND 100),
    CONSTRAINT ck_15_2 CHECK (原成绩 <> 新成绩),
    CONSTRAINT ck_15_3 CHECK (CHAR_LENGTH(TRIM(修改原因)) > 0),
    CONSTRAINT fk_15_1 FOREIGN KEY (学号, 教学班编号) REFERENCES 选课记录 (学号, 教学班编号)
) ENGINE=InnoDB;

-- 三个显示用视图。任课教师固定，改分时必须校验操作人。
CREATE VIEW 行政班人数视图 AS
SELECT b.*, (SELECT COUNT(*) FROM 学生 s WHERE s.班级编号=b.班级编号) AS 班级人数
FROM 行政班 b;

CREATE VIEW 选课详情视图 AS
SELECT e.*, CASE WHEN e.退课时间 IS NULL THEN '已选' ELSE '已退' END AS 选课状态
FROM 选课记录 e;

CREATE VIEW 成绩修改详情视图 AS
SELECT m.*, b.教师编号, t.姓名 AS 修改老师
FROM 成绩修改记录 m
JOIN 教学班 b ON b.教学班编号=m.教学班编号
JOIN 教师 t ON t.教师编号=b.教师编号;

-- 触发器。应用层负责登录鉴权、事务及并发控制；跨表检查不能替代事务。
DELIMITER $$

CREATE TRIGGER tr_person1_i
BEFORE INSERT ON 学生 FOR EACH ROW
BEGIN
    IF EXISTS (SELECT 1 FROM 教师 WHERE 用户编号=NEW.用户编号) OR
       EXISTS (SELECT 1 FROM 辅导员 WHERE 用户编号=NEW.用户编号) OR
       EXISTS (SELECT 1 FROM 管理员 WHERE 用户编号=NEW.用户编号) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '该账号已绑定其他类型人员';
    END IF;
    IF NEW.出生日期 > CURRENT_DATE() THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '出生日期不能晚于今天';
    END IF;
END$$

CREATE TRIGGER tr_person1_u
BEFORE UPDATE ON 学生 FOR EACH ROW
BEGIN
    IF EXISTS (SELECT 1 FROM 教师 WHERE 用户编号=NEW.用户编号) OR
       EXISTS (SELECT 1 FROM 辅导员 WHERE 用户编号=NEW.用户编号) OR
       EXISTS (SELECT 1 FROM 管理员 WHERE 用户编号=NEW.用户编号) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '该账号已绑定其他类型人员';
    END IF;
    IF NEW.出生日期 > CURRENT_DATE() THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '出生日期不能晚于今天';
    END IF;
END$$

CREATE TRIGGER tr_person2_i
BEFORE INSERT ON 教师 FOR EACH ROW
BEGIN
    IF EXISTS (SELECT 1 FROM 学生 WHERE 用户编号=NEW.用户编号) OR
       EXISTS (SELECT 1 FROM 辅导员 WHERE 用户编号=NEW.用户编号) OR
       EXISTS (SELECT 1 FROM 管理员 WHERE 用户编号=NEW.用户编号) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '该账号已绑定其他类型人员';
    END IF;
END$$

CREATE TRIGGER tr_person2_u
BEFORE UPDATE ON 教师 FOR EACH ROW
BEGIN
    IF EXISTS (SELECT 1 FROM 学生 WHERE 用户编号=NEW.用户编号) OR
       EXISTS (SELECT 1 FROM 辅导员 WHERE 用户编号=NEW.用户编号) OR
       EXISTS (SELECT 1 FROM 管理员 WHERE 用户编号=NEW.用户编号) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '该账号已绑定其他类型人员';
    END IF;
END$$

CREATE TRIGGER tr_person3_i
BEFORE INSERT ON 辅导员 FOR EACH ROW
BEGIN
    IF EXISTS (SELECT 1 FROM 学生 WHERE 用户编号=NEW.用户编号) OR
       EXISTS (SELECT 1 FROM 教师 WHERE 用户编号=NEW.用户编号) OR
       EXISTS (SELECT 1 FROM 管理员 WHERE 用户编号=NEW.用户编号) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '该账号已绑定其他类型人员';
    END IF;
END$$

CREATE TRIGGER tr_person3_u
BEFORE UPDATE ON 辅导员 FOR EACH ROW
BEGIN
    IF EXISTS (SELECT 1 FROM 学生 WHERE 用户编号=NEW.用户编号) OR
       EXISTS (SELECT 1 FROM 教师 WHERE 用户编号=NEW.用户编号) OR
       EXISTS (SELECT 1 FROM 管理员 WHERE 用户编号=NEW.用户编号) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '该账号已绑定其他类型人员';
    END IF;
END$$

CREATE TRIGGER tr_person4_i
BEFORE INSERT ON 管理员 FOR EACH ROW
BEGIN
    IF EXISTS (SELECT 1 FROM 学生 WHERE 用户编号=NEW.用户编号) OR
       EXISTS (SELECT 1 FROM 教师 WHERE 用户编号=NEW.用户编号) OR
       EXISTS (SELECT 1 FROM 辅导员 WHERE 用户编号=NEW.用户编号) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '该账号已绑定其他类型人员';
    END IF;
END$$

CREATE TRIGGER tr_person4_u
BEFORE UPDATE ON 管理员 FOR EACH ROW
BEGIN
    IF EXISTS (SELECT 1 FROM 学生 WHERE 用户编号=NEW.用户编号) OR
       EXISTS (SELECT 1 FROM 教师 WHERE 用户编号=NEW.用户编号) OR
       EXISTS (SELECT 1 FROM 辅导员 WHERE 用户编号=NEW.用户编号) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '该账号已绑定其他类型人员';
    END IF;
END$$

CREATE TRIGGER tr_pre_insert
BEFORE INSERT ON 课程先修 FOR EACH ROW
BEGIN
    DECLARE v_cycle INT DEFAULT 0;
    WITH RECURSIVE paths (code) AS (
        SELECT NEW.先修课程编号
        UNION DISTINCT
        SELECT r.先修课程编号 FROM 课程先修 r JOIN paths p ON r.当前课程编号=p.code
    )
    SELECT COUNT(*) INTO v_cycle FROM paths WHERE code=NEW.当前课程编号;
    IF v_cycle > 0 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '先修关系存在循环';
    END IF;
END$$

CREATE TRIGGER tr_pre_update
BEFORE UPDATE ON 课程先修 FOR EACH ROW
BEGIN
    DECLARE v_cycle INT DEFAULT 0;
    WITH RECURSIVE paths (code) AS (
        SELECT NEW.先修课程编号
        UNION DISTINCT
        SELECT r.先修课程编号 FROM 课程先修 r JOIN paths p ON r.当前课程编号=p.code
        WHERE r.当前课程编号<>OLD.当前课程编号 OR r.先修课程编号<>OLD.先修课程编号
    )
    SELECT COUNT(*) INTO v_cycle FROM paths WHERE code=NEW.当前课程编号;
    IF v_cycle > 0 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '先修关系存在循环';
    END IF;
END$$

CREATE TRIGGER tr_class_u
BEFORE UPDATE ON 教学班 FOR EACH ROW
BEGIN
    IF NEW.教师编号<>OLD.教师编号 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '教学班任课教师固定，不能更换';
    END IF;
    IF NEW.学期编号<>OLD.学期编号 OR NEW.课程编号<>OLD.课程编号 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '换学期或课程请另建教学班';
    END IF;
    IF NEW.班级编号<>OLD.班级编号 AND EXISTS (SELECT 1 FROM 选课记录 WHERE 教学班编号=OLD.教学班编号 AND 退课时间 IS NULL) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '已有学生选课，不能更换班级';
    END IF;
    IF NEW.选课容量 < (SELECT COUNT(*) FROM 选课记录 WHERE 教学班编号=OLD.教学班编号 AND 退课时间 IS NULL)
       OR EXISTS (SELECT 1 FROM 排课记录 p JOIN 教室 r ON p.教室编号=r.教室编号
                  WHERE p.教学班编号=OLD.教学班编号 AND r.座位数<NEW.选课容量) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '容量不能低于已选人数或超过教室座位数';
    END IF;
END$$

CREATE TRIGGER tr_room_u
BEFORE UPDATE ON 教室 FOR EACH ROW
BEGIN
    IF EXISTS (SELECT 1 FROM 排课记录 p JOIN 教学班 b ON p.教学班编号=b.教学班编号
               WHERE p.教室编号=OLD.教室编号 AND b.选课容量>NEW.座位数) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '座位数不能低于已排教学班容量';
    END IF;
END$$

CREATE TRIGGER tr_schedule_insert
BEFORE INSERT ON 排课记录 FOR EACH ROW
BEGIN
    IF EXISTS (SELECT 1 FROM 教学班 b JOIN 教室 r ON r.教室编号=NEW.教室编号
               WHERE b.教学班编号=NEW.教学班编号 AND b.选课容量>r.座位数) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '教室座位不足';
    END IF;
    IF EXISTS (
        SELECT 1 FROM 排课记录 p
        JOIN 教学班 b ON b.教学班编号=p.教学班编号
        JOIN 教学班 n ON n.教学班编号=NEW.教学班编号 AND n.学期编号=b.学期编号
        WHERE p.教学周=NEW.教学周 AND p.星期=NEW.星期
          AND p.开始节次<=NEW.结束节次 AND p.结束节次>=NEW.开始节次
          AND (p.教学班编号=NEW.教学班编号 OR b.教师编号=n.教师编号 OR p.教室编号=NEW.教室编号)
    ) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '教学班、教师或教室排课时间冲突';
    END IF;
    IF EXISTS (
        SELECT 1 FROM 选课记录 a
        JOIN 选课记录 e ON e.学号=a.学号 AND e.教学班编号<>a.教学班编号
        JOIN 教学班 b ON b.教学班编号=e.教学班编号
        JOIN 教学班 n ON n.教学班编号=a.教学班编号 AND n.学期编号=b.学期编号
        JOIN 排课记录 p ON p.教学班编号=e.教学班编号
        WHERE a.教学班编号=NEW.教学班编号 AND a.退课时间 IS NULL AND e.退课时间 IS NULL
          AND p.教学周=NEW.教学周 AND p.星期=NEW.星期
          AND p.开始节次<=NEW.结束节次 AND p.结束节次>=NEW.开始节次
          
    ) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='调课会造成学生课表冲突';
    END IF;
END$$

CREATE TRIGGER tr_schedule_update
BEFORE UPDATE ON 排课记录 FOR EACH ROW
BEGIN
    IF EXISTS (SELECT 1 FROM 教学班 b JOIN 教室 r ON r.教室编号=NEW.教室编号
               WHERE b.教学班编号=NEW.教学班编号 AND b.选课容量>r.座位数) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '教室座位不足';
    END IF;
    IF EXISTS (
        SELECT 1 FROM 排课记录 p
        JOIN 教学班 b ON b.教学班编号=p.教学班编号
        JOIN 教学班 n ON n.教学班编号=NEW.教学班编号 AND n.学期编号=b.学期编号
        WHERE p.教学周=NEW.教学周 AND p.星期=NEW.星期
          AND p.开始节次<=NEW.结束节次 AND p.结束节次>=NEW.开始节次
          AND (p.教学班编号=NEW.教学班编号 OR b.教师编号=n.教师编号 OR p.教室编号=NEW.教室编号)
          AND (p.教学班编号<>OLD.教学班编号 OR p.教学周<>OLD.教学周
               OR p.星期<>OLD.星期 OR p.开始节次<>OLD.开始节次)
    ) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '教学班、教师或教室排课时间冲突';
    END IF;
    IF EXISTS (
        SELECT 1 FROM 选课记录 a
        JOIN 选课记录 e ON e.学号=a.学号 AND e.教学班编号<>a.教学班编号
        JOIN 教学班 b ON b.教学班编号=e.教学班编号
        JOIN 教学班 n ON n.教学班编号=a.教学班编号 AND n.学期编号=b.学期编号
        JOIN 排课记录 p ON p.教学班编号=e.教学班编号
        WHERE a.教学班编号=NEW.教学班编号 AND a.退课时间 IS NULL AND e.退课时间 IS NULL
          AND p.教学周=NEW.教学周 AND p.星期=NEW.星期
          AND p.开始节次<=NEW.结束节次 AND p.结束节次>=NEW.开始节次
          AND NOT (p.教学班编号=OLD.教学班编号 AND p.教学周=OLD.教学周 AND p.星期=OLD.星期 AND p.开始节次=OLD.开始节次)
    ) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='调课会造成学生课表冲突';
    END IF;
END$$

-- 这里按百分制 60 分及格。若学校标准不同，同时修改选课和重选触发器。

CREATE TRIGGER tr_enroll_i
BEFORE INSERT ON 选课记录 FOR EACH ROW
BEGIN
    IF NEW.成绩 IS NOT NULL OR NEW.退课时间 IS NOT NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '先建立有效选课，再录入成绩或退课';
    END IF;
    SET NEW.选课时间=CURRENT_TIMESTAMP;
    BEGIN
        DECLARE v_course VARCHAR(20);
        DECLARE v_term INT UNSIGNED;
        DECLARE v_capacity INT;
        DECLARE v_start DATETIME;
        DECLARE v_end DATETIME;
        SELECT b.课程编号,b.学期编号,b.选课容量,s.选课开始时间,s.选课截止时间
        INTO v_course,v_term,v_capacity,v_start,v_end
        FROM 教学班 b JOIN 学期 s ON s.学期编号=b.学期编号 WHERE b.教学班编号=NEW.教学班编号;
        IF v_term IS NULL OR NEW.选课时间<v_start OR NEW.选课时间>=v_end THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '教学班无效或选课时间不在规定时段';
        END IF;
        IF (SELECT COUNT(*) FROM 选课记录 WHERE 教学班编号=NEW.教学班编号 AND 退课时间 IS NULL)>=v_capacity THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '教学班已满';
        END IF;
        IF EXISTS (SELECT 1 FROM 选课记录 e JOIN 教学班 b ON b.教学班编号=e.教学班编号
                   WHERE e.学号=NEW.学号 AND e.退课时间 IS NULL AND b.课程编号=v_course AND b.学期编号=v_term) THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '同学期不能重复选修同一课程';
        END IF;
        IF EXISTS (SELECT 1 FROM 课程先修 r WHERE r.当前课程编号=v_course AND NOT EXISTS (
            SELECT 1 FROM 选课记录 e JOIN 教学班 b ON e.教学班编号=b.教学班编号
            WHERE e.学号=NEW.学号 AND e.退课时间 IS NULL AND e.成绩>=60 AND b.课程编号=r.先修课程编号
        )) THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '尚未通过全部先修课';
        END IF;
        IF EXISTS (
            SELECT 1 FROM 选课记录 e JOIN 教学班 b ON b.教学班编号=e.教学班编号
            JOIN 排课记录 p ON p.教学班编号=e.教学班编号
            JOIN 排课记录 n ON n.教学班编号=NEW.教学班编号 AND p.教学周=n.教学周 AND p.星期=n.星期
            WHERE e.学号=NEW.学号 AND e.退课时间 IS NULL AND b.学期编号=v_term
              AND p.开始节次<=n.结束节次 AND p.结束节次>=n.开始节次
        ) THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '与已选课程时间冲突';
        END IF;
    END;
END$$

CREATE TRIGGER tr_enroll_u
BEFORE UPDATE ON 选课记录 FOR EACH ROW
BEGIN
    IF NEW.学号<>OLD.学号 OR NEW.教学班编号<>OLD.教学班编号 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '不能直接更换选课人或教学班';
    END IF;
    IF OLD.退课时间 IS NOT NULL AND NEW.退课时间 IS NULL THEN
        SET NEW.选课时间=CURRENT_TIMESTAMP;
        BEGIN
            DECLARE v_course VARCHAR(20);
            DECLARE v_term INT UNSIGNED;
            DECLARE v_capacity INT;
            DECLARE v_start DATETIME;
            DECLARE v_end DATETIME;
            SELECT b.课程编号,b.学期编号,b.选课容量,s.选课开始时间,s.选课截止时间
            INTO v_course,v_term,v_capacity,v_start,v_end
            FROM 教学班 b JOIN 学期 s ON s.学期编号=b.学期编号 WHERE b.教学班编号=NEW.教学班编号;
            IF v_term IS NULL OR NEW.选课时间<v_start OR NEW.选课时间>=v_end THEN
                SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '教学班无效或选课时间不在规定时段';
            END IF;
            IF (SELECT COUNT(*) FROM 选课记录 WHERE 教学班编号=NEW.教学班编号 AND 退课时间 IS NULL)>=v_capacity THEN
                SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '教学班已满';
            END IF;
            IF EXISTS (SELECT 1 FROM 选课记录 e JOIN 教学班 b ON b.教学班编号=e.教学班编号
                       WHERE e.学号=NEW.学号 AND e.退课时间 IS NULL AND b.课程编号=v_course AND b.学期编号=v_term) THEN
                SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '同学期不能重复选修同一课程';
            END IF;
            IF EXISTS (SELECT 1 FROM 课程先修 r WHERE r.当前课程编号=v_course AND NOT EXISTS (
                SELECT 1 FROM 选课记录 e JOIN 教学班 b ON e.教学班编号=b.教学班编号
                WHERE e.学号=NEW.学号 AND e.退课时间 IS NULL AND e.成绩>=60 AND b.课程编号=r.先修课程编号
            )) THEN
                SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '尚未通过全部先修课';
            END IF;
            IF EXISTS (
                SELECT 1 FROM 选课记录 e JOIN 教学班 b ON b.教学班编号=e.教学班编号
                JOIN 排课记录 p ON p.教学班编号=e.教学班编号
                JOIN 排课记录 n ON n.教学班编号=NEW.教学班编号 AND p.教学周=n.教学周 AND p.星期=n.星期
                WHERE e.学号=NEW.学号 AND e.退课时间 IS NULL AND b.学期编号=v_term
                  AND p.开始节次<=n.结束节次 AND p.结束节次>=n.开始节次
            ) THEN
                SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '与已选课程时间冲突';
            END IF;
        END;
    ELSEIF NEW.选课时间<>OLD.选课时间 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='仅重选时允许重置选课时间';
    END IF;
    IF NEW.退课时间 IS NOT NULL AND EXISTS (
        SELECT 1 FROM 课程评价 WHERE 学号=OLD.学号 AND 教学班编号=OLD.教学班编号
    ) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='已存在评价，不能直接退课';
    END IF;
    IF OLD.成绩 IS NOT NULL AND NEW.成绩 IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='不能直接清除已录入的成绩';
    END IF;
    IF NOT (OLD.成绩 <=> NEW.成绩) AND NEW.成绩 IS NOT NULL THEN
        IF @grade_teacher IS NULL OR CHAR_LENGTH(@grade_teacher)>20 THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='请先设置有效的教师编号';
        END IF;
        IF NOT EXISTS (SELECT 1 FROM 教学班 b JOIN 学期 s ON s.学期编号=b.学期编号
                       WHERE b.教学班编号=NEW.教学班编号 AND b.教师编号=(CONVERT(@grade_teacher USING utf8mb4) COLLATE utf8mb4_0900_as_cs)
                       AND CURRENT_TIMESTAMP<s.成绩截止时间) THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='请核对教师编号、任课资格和成绩截止时间';
        END IF;
        IF OLD.成绩 IS NOT NULL THEN
            IF @grade_reason IS NULL OR CHAR_LENGTH(TRIM(@grade_reason))=0 THEN
                SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='修改已有成绩必须填写原因';
            END IF;
            INSERT INTO 成绩修改记录 (原成绩,新成绩,修改原因,学号,教学班编号)
            VALUES (OLD.成绩,NEW.成绩,@grade_reason,OLD.学号,OLD.教学班编号);
        END IF;
    END IF;
END$$

-- 学生只能选本班的教学班，首次选课和退后重选都检查。

CREATE TRIGGER tr_enroll_class_i
BEFORE INSERT ON 选课记录 FOR EACH ROW FOLLOWS tr_enroll_i
BEGIN
    IF NOT EXISTS (SELECT 1 FROM 教学班 b JOIN 学生 s ON s.班级编号=b.班级编号
                   WHERE b.教学班编号=NEW.教学班编号 AND s.学号=NEW.学号) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '只能选择本班的教学班';
    END IF;
END$$

CREATE TRIGGER tr_enroll_class_u
BEFORE UPDATE ON 选课记录 FOR EACH ROW FOLLOWS tr_enroll_u
BEGIN
    IF OLD.退课时间 IS NOT NULL AND NEW.退课时间 IS NULL AND NOT EXISTS (
        SELECT 1 FROM 教学班 b JOIN 学生 s ON s.班级编号=b.班级编号
        WHERE b.教学班编号=NEW.教学班编号 AND s.学号=NEW.学号) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '只能选择本班的教学班';
    END IF;
END$$

CREATE TRIGGER tr_review_i
BEFORE INSERT ON 课程评价 FOR EACH ROW
BEGIN
    IF NOT EXISTS (SELECT 1 FROM 选课记录 WHERE 学号=NEW.学号 AND 教学班编号=NEW.教学班编号
                  AND 退课时间 IS NULL AND 选课时间<=NEW.评价时间) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '须有本人有效选课且评价时间不早于选课时间';
    END IF;
END$$

CREATE TRIGGER tr_review_u
BEFORE UPDATE ON 课程评价 FOR EACH ROW
BEGIN
    IF NOT EXISTS (SELECT 1 FROM 选课记录 WHERE 学号=NEW.学号 AND 教学班编号=NEW.教学班编号
                  AND 退课时间 IS NULL AND 选课时间<=NEW.评价时间) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '须有本人有效选课且评价时间不早于选课时间';
    END IF;
END$$

DELIMITER ;

-- 成绩写入示例（仅注释，建库时不会执行）。教师编号必须来自后端已验证的登录身份。
-- 在同一连接中，先设置教师编号和原因，再执行单条 UPDATE；首次录入时原因可以为 NULL。
-- SET @grade_teacher='T001', @grade_reason='复核卷面成绩';
-- UPDATE 选课记录 SET 成绩=85
-- WHERE 学号='20250001' AND 教学班编号=1 AND 退课时间 IS NULL AND NOT (成绩 <=> 85);
-- SELECT ROW_COUNT() AS 变更行数;
-- SET @grade_teacher=NULL, @grade_reason=NULL;
-- Python 端用参数绑定，检查成绩为 0～100 的整数。变更行数应为 1，否则无有效选课或分数未变。
-- 成功后提交，失败时回滚。无论是否成功，均在 finally 中清空两个会话变量后再归还连接。

-- 验收：对象数量应分别为 20、3、20、0。空库的三个视图可以正常查询但没有数据。
SELECT VERSION() AS 数据库版本, DATABASE() AS 当前库,
 (SELECT COUNT(*) FROM information_schema.tables WHERE table_schema=DATABASE() AND table_type='BASE TABLE') AS 基本表,
 (SELECT COUNT(*) FROM information_schema.views WHERE table_schema=DATABASE()) AS 视图,
 (SELECT COUNT(*) FROM information_schema.triggers WHERE trigger_schema=DATABASE()) AS 触发器,
 (SELECT COUNT(*) FROM information_schema.routines WHERE routine_schema=DATABASE() AND routine_type='PROCEDURE') AS 存储过程;
SELECT constraint_type AS 约束类型, COUNT(*) AS 数量
FROM information_schema.table_constraints WHERE table_schema=DATABASE() GROUP BY constraint_type;
SELECT * FROM 行政班人数视图 LIMIT 5;
SELECT * FROM 选课详情视图 LIMIT 5;
SELECT * FROM 成绩修改详情视图 LIMIT 5;

