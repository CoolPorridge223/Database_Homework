-- 学业过程管理系统 | 教学班的“班号”改为“班级编号” | 在已有的 academic_process_v2 上整份执行一次
-- 对应关系：班号是班级编号的末位数字，例如 1 对应 CS2501，2 对应 CS2502。
-- 执行前请先备份数据库。脚本先检查，发现问题就列出并报错停止，此时表、触发器和数据都没有改动。
-- 请保持“遇到错误即停止”。报错后按第一张结果表处理好数据，再整份重新执行。恢复方法见 回退-教学班改用班级编号.sql。
SET NAMES utf8mb4 COLLATE utf8mb4_0900_as_cs;
USE academic_process_v2;
SET @old_safe=@@SESSION.sql_safe_updates;
SET SESSION sql_safe_updates=0;   -- Workbench 默认禁止不带主码条件的更新，这里仅在本次连接内放开
DROP PROCEDURE IF EXISTS 检查班级对应;
DROP PROCEDURE IF EXISTS 改用班级编号;
DROP TEMPORARY TABLE IF EXISTS 对应问题;

DELIMITER $$

CREATE PROCEDURE 检查班级对应()
BEGIN
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_schema=DATABASE() AND table_name='教学班' AND column_name='班号') THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '教学班已没有“班号”列，说明已经升级过，无需再次执行';
    END IF;
    CREATE TEMPORARY TABLE 对应问题 (教学班编号 INT UNSIGNED NOT NULL, 班号 SMALLINT UNSIGNED NOT NULL, 问题 VARCHAR(500) NOT NULL);
    -- 每个班号必须恰好对应一个末位数字相同的行政班
    INSERT INTO 对应问题
    SELECT b.教学班编号, b.班号, IF(COUNT(a.班级编号)=0, CONCAT('没有末位为 ',b.班号,' 的行政班'),
           CONCAT('末位为 ',b.班号,' 的行政班不止一个：',LEFT(GROUP_CONCAT(a.班级编号 ORDER BY a.班级编号 SEPARATOR '、'),400)))
    FROM 教学班 b LEFT JOIN 行政班 a ON RIGHT(a.班级编号,1)=CONVERT(b.班号,CHAR) COLLATE utf8mb4_0900_as_cs
    GROUP BY b.教学班编号, b.班号 HAVING COUNT(a.班级编号)<>1;
    -- 与已登记的开放班级核对
    IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema=DATABASE() AND table_name='教学班开放班级') THEN
        INSERT INTO 对应问题
        SELECT b.教学班编号, b.班号, CONCAT('开放班级登记为 ',LEFT(GROUP_CONCAT(o.班级编号 ORDER BY o.班级编号 SEPARATOR '、'),400),
               IF(COUNT(*)>1,'，一个教学班只能对应一个班级','，与末位数字不符'))
        FROM 教学班 b JOIN 教学班开放班级 o ON o.教学班编号=b.教学班编号
        GROUP BY b.教学班编号, b.班号
        HAVING COUNT(*)>1 OR RIGHT(MAX(o.班级编号),1)<>CONVERT(b.班号,CHAR) COLLATE utf8mb4_0900_as_cs;
    END IF;
END$$

CREATE PROCEDURE 改用班级编号()
BEGIN
    IF EXISTS (SELECT 1 FROM 对应问题) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '有教学班无法确定班级，已停止，数据未改动。请查看第一张结果表';
    END IF;
    DROP TRIGGER IF EXISTS tr_enroll_class_i;
    DROP TRIGGER IF EXISTS tr_enroll_class_u;
    DROP TRIGGER IF EXISTS tr_class_u;
    ALTER TABLE 教学班 ADD COLUMN 班级编号 VARCHAR(20) NULL;
    UPDATE 教学班 b JOIN 行政班 a ON RIGHT(a.班级编号,1)=CONVERT(b.班号,CHAR) COLLATE utf8mb4_0900_as_cs SET b.班级编号=a.班级编号;
    ALTER TABLE 教学班
        MODIFY COLUMN 班级编号 VARCHAR(20) NOT NULL,
        DROP INDEX uk_10_1,
        ADD UNIQUE KEY uk_10_1 (课程编号, 学期编号, 班级编号),
        DROP CHECK ck_10_1,
        DROP COLUMN 班号,
        ADD CONSTRAINT fk_10_4 FOREIGN KEY (班级编号) REFERENCES 行政班 (班级编号);
    DROP TABLE IF EXISTS 教学班开放班级;
END$$

DELIMITER ;

CALL 检查班级对应();
DROP PROCEDURE 检查班级对应;
-- 结果一：无法确定班级的教学班。为空表示检查通过。
SELECT p.教学班编号, k.课程名称, b.学期编号, p.班号, p.问题
FROM 对应问题 p JOIN 教学班 b ON b.教学班编号=p.教学班编号 JOIN 课程 k ON k.课程编号=b.课程编号 ORDER BY p.教学班编号;
CALL 改用班级编号();
DROP PROCEDURE 改用班级编号;
DROP TEMPORARY TABLE 对应问题;

DELIMITER $$

-- 在原有检查上增加：已有学生选课的教学班不能更换班级。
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

DELIMITER ;

SET SESSION sql_safe_updates=@old_safe;

-- 结果二：转换后的教学班，请核对。
SELECT b.教学班编号, k.课程名称, b.学期编号, b.班级编号 FROM 教学班 b JOIN 课程 k ON k.课程编号=b.课程编号 ORDER BY b.学期编号 DESC, b.教学班编号;
-- 结果三：以前跨班选的课。记录予以保留，退课后不能再选。
SELECT e.学号, s.姓名, s.班级编号 AS 学生班级, k.课程名称, b.班级编号 AS 开课班级
FROM 选课记录 e JOIN 学生 s ON s.学号=e.学号 JOIN 教学班 b ON b.教学班编号=e.教学班编号 JOIN 课程 k ON k.课程编号=b.课程编号
WHERE e.退课时间 IS NULL AND s.班级编号<>b.班级编号 ORDER BY e.学号;
