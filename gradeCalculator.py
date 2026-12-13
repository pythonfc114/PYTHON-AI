"""Weighted grade calculator with configurable grade boundaries."""

from dataclasses import dataclass
import math
import sqlite3
from pathlib import Path


DATABASE_PATH = Path(__file__).with_name("grades.db")


@dataclass(frozen=True)
class GradeComponent:
    """A graded category, such as exams or homework."""

    name: str
    score: float
    maximum: float
    weight: float

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("ชื่อหมวดคะแนนต้องไม่เป็นค่าว่าง")
        if not all(math.isfinite(value) for value in (self.score, self.maximum, self.weight)):
            raise ValueError("คะแนน คะแนนเต็ม และน้ำหนักต้องเป็นตัวเลขที่มีค่าจำกัด")
        if self.maximum <= 0:
            raise ValueError("คะแนนเต็มต้องมากกว่า 0")
        if not 0 <= self.score <= self.maximum:
            raise ValueError("คะแนนต้องอยู่ระหว่าง 0 และคะแนนเต็ม")
        if not 0 <= self.weight <= 100:
            raise ValueError("น้ำหนักต้องอยู่ระหว่าง 0 และ 100")


@dataclass(frozen=True)
class GradeBoundary:
    """A minimum percentage and its corresponding letter grade and GPA points."""

    minimum: float
    letter: str
    points: float


@dataclass(frozen=True)
class GradeScale:
    """Grade boundaries in descending order, ending with a boundary at zero."""

    boundaries: tuple[GradeBoundary, ...]

    def __post_init__(self) -> None:
        if not self.boundaries:
            raise ValueError("ต้องกำหนดเกณฑ์เกรดอย่างน้อยหนึ่งรายการ")
        previous_minimum = math.inf
        for boundary in self.boundaries:
            if not math.isfinite(boundary.minimum) or not 0 <= boundary.minimum <= 100:
                raise ValueError("เกณฑ์คะแนนต้องอยู่ระหว่าง 0 และ 100")
            if boundary.minimum >= previous_minimum:
                raise ValueError("เกณฑ์เกรดต้องเรียงจากคะแนนสูงไปต่ำและห้ามซ้ำ")
            if not boundary.letter.strip():
                raise ValueError("ชื่อเกรดต้องไม่เป็นค่าว่าง")
            if not math.isfinite(boundary.points) or boundary.points < 0:
                raise ValueError("แต้มเกรดต้องเป็นตัวเลขตั้งแต่ 0 ขึ้นไป")
            previous_minimum = boundary.minimum
        if self.boundaries[-1].minimum != 0:
            raise ValueError("เกณฑ์สุดท้ายต้องเริ่มที่ 0 เพื่อให้ครอบคลุมทุกคะแนน")

    def grade_for(self, percentage: float) -> GradeBoundary:
        if not math.isfinite(percentage) or not 0 <= percentage <= 100:
            raise ValueError("เปอร์เซ็นต์ต้องอยู่ระหว่าง 0 และ 100")
        return next(
            boundary for boundary in self.boundaries if percentage >= boundary.minimum
        )


DEFAULT_SCALE = GradeScale(
    (
        GradeBoundary(80, "A", 4.0),
        GradeBoundary(70, "B", 3.0),
        GradeBoundary(60, "C", 2.0),
        GradeBoundary(50, "D", 1.0),
        GradeBoundary(0, "F", 0.0),
    )
)


@dataclass(frozen=True)
class GradeResult:
    percentage: float
    letter: str
    gpa_points: float
    components: tuple[GradeComponent, ...]


def calculate_grade(
    components: list[GradeComponent] | tuple[GradeComponent, ...],
    scale: GradeScale = DEFAULT_SCALE,
) -> GradeResult:
    """Calculate a weighted course grade; category weights must total 100%."""
    if not components:
        raise ValueError("ต้องมีหมวดคะแนนอย่างน้อยหนึ่งรายการ")

    total_weight = sum(component.weight for component in components)
    if not math.isclose(total_weight, 100.0, abs_tol=1e-6):
        raise ValueError(f"น้ำหนักคะแนนรวมต้องเท่ากับ 100% (ปัจจุบัน {total_weight:g}%)")

    percentage = sum(
        (component.score / component.maximum) * component.weight
        for component in components
    )
    boundary = scale.grade_for(percentage)
    return GradeResult(
        percentage=percentage,
        letter=boundary.letter,
        gpa_points=boundary.points,
        components=tuple(components),
    )


def initialize_database(database_path: Path = DATABASE_PATH) -> None:
    """Create the tables used to keep student grade history."""
    with sqlite3.connect(database_path) as connection:
        connection.executescript(
            """
            PRAGMA foreign_keys = ON;
            CREATE TABLE IF NOT EXISTS students (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL UNIQUE
            );
            CREATE TABLE IF NOT EXISTS courses (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL UNIQUE
            );
            CREATE TABLE IF NOT EXISTS grade_records (
                id INTEGER PRIMARY KEY,
                student_id INTEGER NOT NULL REFERENCES students(id),
                course_id INTEGER NOT NULL REFERENCES courses(id),
                percentage REAL NOT NULL,
                letter TEXT NOT NULL,
                gpa_points REAL NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS grade_components (
                id INTEGER PRIMARY KEY,
                grade_record_id INTEGER NOT NULL
                    REFERENCES grade_records(id) ON DELETE CASCADE,
                name TEXT NOT NULL,
                score REAL NOT NULL,
                maximum REAL NOT NULL,
                weight REAL NOT NULL
            );
            CREATE INDEX IF NOT EXISTS grade_records_created_at
                ON grade_records(created_at DESC);
            """
        )


def save_grade_record(
    student_name: str,
    course_name: str,
    result: GradeResult,
    database_path: Path = DATABASE_PATH,
) -> int:
    """Save a grade result and all its components; return the record ID."""
    student_name = student_name.strip()
    course_name = course_name.strip()
    if not student_name or not course_name:
        raise ValueError("ชื่อนักเรียนและรายวิชาต้องไม่เป็นค่าว่าง")

    initialize_database(database_path)
    with sqlite3.connect(database_path) as connection:
        connection.execute("PRAGMA foreign_keys = ON")
        student_id = _get_or_create_id(connection, "students", student_name)
        course_id = _get_or_create_id(connection, "courses", course_name)
        cursor = connection.execute(
            """
            INSERT INTO grade_records
                (student_id, course_id, percentage, letter, gpa_points)
            VALUES (?, ?, ?, ?, ?)
            """,
            (student_id, course_id, result.percentage, result.letter, result.gpa_points),
        )
        record_id = cursor.lastrowid
        connection.executemany(
            """
            INSERT INTO grade_components
                (grade_record_id, name, score, maximum, weight)
            VALUES (?, ?, ?, ?, ?)
            """,
            [
                (record_id, item.name, item.score, item.maximum, item.weight)
                for item in result.components
            ],
        )
        return record_id


def _get_or_create_id(connection: sqlite3.Connection, table: str, name: str) -> int:
    connection.execute(f"INSERT OR IGNORE INTO {table} (name) VALUES (?)", (name,))
    row = connection.execute(f"SELECT id FROM {table} WHERE name = ?", (name,)).fetchone()
    if row is None:
        raise RuntimeError(f"ไม่สามารถบันทึกข้อมูลในตาราง {table}")
    return int(row[0])


def get_recent_records(
    database_path: Path = DATABASE_PATH, limit: int = 10
) -> list[tuple[str, str, float, str, float, str]]:
    """Return recent saved grades as student, course, percentage, grade, GPA, date."""
    if limit < 1:
        raise ValueError("จำนวนรายการที่แสดงต้องมากกว่า 0")
    initialize_database(database_path)
    with sqlite3.connect(database_path) as connection:
        return connection.execute(
            """
            SELECT students.name, courses.name, grade_records.percentage,
                   grade_records.letter, grade_records.gpa_points,
                   grade_records.created_at
            FROM grade_records
            JOIN students ON students.id = grade_records.student_id
            JOIN courses ON courses.id = grade_records.course_id
            ORDER BY grade_records.id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()


def _read_number(prompt: str, minimum: float, maximum: float) -> float:
    while True:
        try:
            value = float(input(prompt))
        except ValueError:
            print("กรุณาป้อนตัวเลข")
            continue
        if not math.isfinite(value) or not minimum <= value <= maximum:
            if math.isfinite(maximum):
                print(f"กรุณาป้อนค่าระหว่าง {minimum:g} และ {maximum:g}")
            else:
                print(f"กรุณาป้อนตัวเลขที่มีค่าจำกัดและไม่น้อยกว่า {minimum:g}")
            continue
        return value


def _read_positive_integer(prompt: str) -> int:
    while True:
        try:
            value = int(input(prompt))
        except ValueError:
            print("กรุณาป้อนจำนวนเต็ม")
            continue
        if value < 1:
            print("จำนวนหมวดต้องมากกว่า 0")
            continue
        return value


def main() -> None:
    print("=== โปรแกรมคำนวณเกรดแบบถ่วงน้ำหนัก ===")
    student_name = input("ชื่อนักเรียน/นักศึกษา: ").strip()
    while not student_name:
        print("ชื่อต้องไม่เป็นค่าว่าง")
        student_name = input("ชื่อนักเรียน/นักศึกษา: ").strip()
    course_name = input("ชื่อรายวิชา: ").strip()
    while not course_name:
        print("ชื่อรายวิชาต้องไม่เป็นค่าว่าง")
        course_name = input("ชื่อรายวิชา: ").strip()

    count = _read_positive_integer("จำนวนหมวดคะแนน: ")
    category_details: list[tuple[str, float, float]] = []

    for index in range(count):
        print(f"\nหมวดที่ {index + 1}")
        name = input("ชื่อหมวด: ").strip()
        while not name:
            print("ชื่อหมวดต้องไม่เป็นค่าว่าง")
            name = input("ชื่อหมวด: ").strip()
        maximum = _read_number("คะแนนเต็ม: ", 0.000001, float("inf"))
        score = _read_number(f"คะแนนที่ได้ (0-{maximum:g}): ", 0, maximum)
        category_details.append((name, score, maximum))

    while True:
        print("\nกำหนดน้ำหนักของแต่ละหมวด (รวมกันต้องเท่ากับ 100%)")
        weights = [
            _read_number(f"น้ำหนัก {name} (%): ", 0, 100)
            for name, _, _ in category_details
        ]
        if math.isclose(sum(weights), 100.0, abs_tol=1e-6):
            break
        print(f"น้ำหนักรวมได้ {sum(weights):g}% กรุณาป้อนใหม่ให้ครบ 100%")

    components = tuple(
        GradeComponent(name, score, maximum, weight)
        for (name, score, maximum), weight in zip(category_details, weights)
    )
    result = calculate_grade(components)

    print("\n========== ผลการเรียน ==========")
    for component in result.components:
        earned_percent = component.score / component.maximum * 100
        print(
            f"{component.name}: {component.score:g}/{component.maximum:g} "
            f"({earned_percent:.2f}%), น้ำหนัก {component.weight:g}%"
        )
    print(f"คะแนนรวม: {result.percentage:.2f}%")
    print(f"เกรด: {result.letter}")
    print(f"แต้มเกรด (GPA): {result.gpa_points:.2f}/4.00")
    record_id = save_grade_record(student_name, course_name, result)
    print(f"บันทึกผลลงฐานข้อมูลแล้ว (รหัสรายการ: {record_id})")

    print("\n========== ประวัติล่าสุด ==========")
    for student, course, percentage, letter, points, created_at in get_recent_records():
        print(
            f"{created_at} | {student} | {course} | {percentage:.2f}% "
            f"| {letter} | GPA {points:.2f}"
        )


if __name__ == "__main__":
    main()