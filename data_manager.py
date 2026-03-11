import pickle
from datetime import datetime
from database import get_connection


class DataManager:
    def __init__(self):
        self.known_face_encodings = []
        self.known_face_names = []
        self.known_face_ids = []
        self.data_file = "face_data.pkl"
        self.attendance_file = "attendance.csv"
        self.students_file = "students.csv"
        self.marked_attendance = set()

    def migrate_local_data_to_db(self):
        """Database-only mode: no local migration"""
        return

    def load_data(self):
        """Load face data from database only"""
        self.known_face_encodings = []
        self.known_face_names = []
        self.known_face_ids = []

        try:
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute("""
                SELECT student_name, face_encoding
                FROM faces
                ORDER BY student_name ASC
            """)
            rows = cursor.fetchall()

            for name, encoding_blob in rows:
                try:
                    encoding = pickle.loads(encoding_blob)
                    self.known_face_names.append(name)
                    self.known_face_encodings.append(encoding)
                    self.known_face_ids.append("")
                except Exception:
                    pass

            cursor.close()
            conn.close()
        except Exception as e:
            print(f"Error loading face data from database: {e}")

    def save_data(self):
        """No local face storage"""
        pass

    def load_students(self):
        """Load student records from database only"""
        try:
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute("""
                SELECT name, student_id, course
                FROM students
            """)
            rows = cursor.fetchall()

            for name, student_id, course in rows:
                if name in self.known_face_names:
                    index = self.known_face_names.index(name)
                    if len(self.known_face_ids) <= index:
                        self.known_face_ids.extend([""] * (index + 1 - len(self.known_face_ids)))
                    self.known_face_ids[index] = student_id if student_id is not None else ""

            cursor.close()
            conn.close()
        except Exception as e:
            print(f"Error loading students from database: {e}")

    def save_student(self, name, student_id, course):
        """Save student info to database only"""
        try:
            conn = get_connection()
            cursor = conn.cursor()

            cursor.execute(
                "SELECT COUNT(*) FROM students WHERE name = %s",
                (name,)
            )
            existing = cursor.fetchone()[0]

            if existing > 0:
                cursor.execute(
                    """
                    UPDATE students
                    SET student_id = %s, course = %s
                    WHERE name = %s
                    """,
                    (student_id, course, name)
                )
            else:
                cursor.execute(
                    """
                    INSERT INTO students (name, student_id, course, registration_date)
                    VALUES (%s, %s, %s, NOW())
                    """,
                    (name, student_id, course)
                )

            conn.commit()
            cursor.close()
            conn.close()
        except Exception as e:
            print(f"Error saving student to database: {e}")

    def mark_attendance(self, name, attendance_queue):
        """Add attendance to queue"""
        if name not in self.marked_attendance and name != "Unknown":
            attendance_queue.put(name)

    def save_attendance(self, name):
        """Save attendance to database only"""
        try:
            conn = get_connection()
            cursor = conn.cursor()

            now = datetime.now()
            cursor.execute(
                "INSERT INTO attendance (name, time) VALUES (%s, %s)",
                (name, now)
            )

            conn.commit()
            cursor.close()
            conn.close()
            return now
        except Exception as e:
            print(f"Error saving attendance to database: {e}")
            return None

    def get_today_attendance(self):
        """Get today's attendance from database"""
        records = []

        try:
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute("""
                SELECT name, time
                FROM attendance
                WHERE DATE(time) = CURDATE()
                ORDER BY time DESC
            """)
            rows = cursor.fetchall()

            for name, time_value in rows:
                try:
                    time_str = time_value.strftime("%Y-%m-%d %H:%M:%S")
                except Exception:
                    time_str = str(time_value)
                records.append((name, time_str))

            cursor.close()
            conn.close()
        except Exception as e:
            print(f"Error loading today's attendance: {e}")

        return records

    def get_all_attendance(self):
        """Get full attendance history from database"""
        records = []

        try:
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute("""
                SELECT name, time
                FROM attendance
                ORDER BY time DESC
            """)
            rows = cursor.fetchall()

            for name, time_value in rows:
                records.append((name, time_value))

            cursor.close()
            conn.close()
        except Exception as e:
            print(f"Error loading all attendance: {e}")

        return records

    def get_student_course(self, name):
        """Get course from database only"""
        try:
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute(
                "SELECT course FROM students WHERE name = %s LIMIT 1",
                (name,)
            )
            row = cursor.fetchone()

            cursor.close()
            conn.close()

            if row:
                return row[0]
        except Exception as e:
            print(f"Error getting student course: {e}")

        return None

    def add_face(self, name, face_encoding):
        """Add face to database and memory"""
        try:
            conn = get_connection()
            cursor = conn.cursor()

            encoding_blob = pickle.dumps(face_encoding)

            cursor.execute(
                "SELECT COUNT(*) FROM faces WHERE student_name = %s",
                (name,)
            )
            existing = cursor.fetchone()[0]

            if existing > 0:
                cursor.execute(
                    """
                    UPDATE faces
                    SET face_encoding = %s
                    WHERE student_name = %s
                    """,
                    (encoding_blob, name)
                )
            else:
                cursor.execute(
                    """
                    INSERT INTO faces (student_name, face_encoding)
                    VALUES (%s, %s)
                    """,
                    (name, encoding_blob)
                )

            conn.commit()
            cursor.close()
            conn.close()
        except Exception as e:
            print(f"Error saving face to database: {e}")

        if name in self.known_face_names:
            index = self.known_face_names.index(name)
            if index < len(self.known_face_encodings):
                self.known_face_encodings[index] = face_encoding
        else:
            self.known_face_names.append(name)
            self.known_face_encodings.append(face_encoding)
            if len(self.known_face_ids) < len(self.known_face_names):
                self.known_face_ids.append("")

    def load_faces_from_db(self):
        """Reload faces from database into memory"""
        self.load_data()

    def update_student_id(self, name, student_id):
        """Update student ID for a face in memory"""
        if name in self.known_face_names:
            index = self.known_face_names.index(name)
            if len(self.known_face_ids) <= index:
                self.known_face_ids.extend([""] * (index + 1 - len(self.known_face_ids)))
            self.known_face_ids[index] = student_id