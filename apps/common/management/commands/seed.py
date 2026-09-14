"""Fill an empty database with believable demo data.

    python manage.py seed            # refuses if data already exists
    python manage.py seed --flush    # wipe the domain tables first

SAFETY: every account created here uses the same well-known password. The
command refuses to run when DEBUG is False, because seeded accounts in a
production database are an open door.
"""

import datetime
import random
from decimal import Decimal

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.applications.models import Application
from apps.attendance.models import Attendance, Lesson
from apps.courses.models import Course
from apps.groups.models import Enrollment, GroupSchedule, StudyGroup
from apps.payments.models import Invoice, Payment
from apps.users.models import User

DEMO_PASSWORD = "Demo!2026pass"

FIRST_M = ["Aziz", "Bekzod", "Doniyor", "Eldor", "Firdavs", "Jasur", "Kamron",
           "Mirjalol", "Nodirbek", "Otabek", "Rustam", "Sardor", "Temur", "Ulugbek"]
FIRST_F = ["Aziza", "Dilnoza", "Gulnora", "Kamila", "Laylo", "Malika",
           "Nigora", "Rayhona", "Sevara", "Zilola"]
LAST = ["Toshmatov", "Karimova", "Rahimov", "Yusupova", "Abdullayev", "Nazarova",
        "Ergashev", "Sultonova", "Qodirov", "Ismoilova", "Xolmatov", "Saidova"]

TOPICS = ["Kirish va sozlash", "O'zgaruvchilar", "Shartli operatorlar", "Sikllar",
          "Funksiyalar", "Ro'yxatlar", "Lug'atlar", "Fayllar bilan ishlash",
          "Xatoliklarni ushlash", "Amaliy loyiha"]


class Command(BaseCommand):
    help = "Create demo data for development."

    def add_arguments(self, parser):
        parser.add_argument("--flush", action="store_true", help="Delete existing domain data first")
        parser.add_argument("--seed", type=int, default=2026, help="Random seed")

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("seed refuses to run with DEBUG=False.")

        random.seed(options["seed"])

        if options["flush"]:
            Payment.objects.all().delete()
            Invoice.objects.all().delete()
            Attendance.objects.all().delete()
            Lesson.objects.all().delete()
            Enrollment.objects.all().delete()
            GroupSchedule.objects.all().delete()
            StudyGroup.objects.all().delete()
            Course.objects.all().delete()
            Application.objects.all().delete()
            User.objects.filter(is_superuser=False).delete()
            self.stdout.write(self.style.WARNING("existing demo data removed"))
        elif StudyGroup.objects.exists():
            raise CommandError("Database already has groups. Use --flush to start over.")

        phone_seq = iter(range(1, 500))

        def phone():
            return f"+99890{next(phone_seq):07d}"

        def name(female=False):
            return random.choice(FIRST_F if female else FIRST_M), random.choice(LAST)

        # --- people ---------------------------------------------------------
        admin = User.objects.create_user(
            phone="+998901111111", password=DEMO_PASSWORD, role=User.Role.ADMIN,
            first_name="Begzod", last_name="Toshtemirov", is_staff=True,
        )

        teachers = []
        for i in range(5):
            first, last = name(female=i % 2 == 0)
            teachers.append(User.objects.create_user(
                phone=phone(), password=DEMO_PASSWORD, role=User.Role.TEACHER,
                first_name=first, last_name=last,
            ))

        # --- catalogue ------------------------------------------------------
        courses = [
            Course.objects.create(name="Python dasturlash", duration_months=6,
                                  lessons_per_week=3, default_monthly_fee=Decimal("700000"),
                                  description="Noldan backend dasturlashgacha."),
            Course.objects.create(name="Frontend (React)", duration_months=8,
                                  lessons_per_week=3, default_monthly_fee=Decimal("850000"),
                                  description="HTML, CSS, JavaScript va React."),
            Course.objects.create(name="Ingliz tili — Beginner", duration_months=4,
                                  lessons_per_week=3, default_monthly_fee=Decimal("500000")),
            Course.objects.create(name="Matematika — abituriyent", duration_months=9,
                                  lessons_per_week=2, default_monthly_fee=Decimal("600000")),
            Course.objects.create(name="Grafik dizayn", duration_months=5,
                                  lessons_per_week=2, default_monthly_fee=Decimal("650000"),
                                  is_active=False),
        ]

        # --- groups ---------------------------------------------------------
        today = timezone.localdate()
        start = (today.replace(day=1) - datetime.timedelta(days=60)).replace(day=1)
        prefixes = {0: "PY", 1: "FE", 2: "ENG", 3: "MAT"}
        groups = []
        for idx in range(8):
            course = courses[idx % 4]
            group = StudyGroup.objects.create(
                name=f"{prefixes[idx % 4]}-{idx // 4 + 1:02d}",
                course=course,
                teacher=teachers[idx % len(teachers)],
                # The frozen copy — this is the point of the whole design.
                monthly_fee=course.default_monthly_fee,
                room=f"{idx % 4 + 1}-xona",
                capacity=random.choice([12, 15, 18]),
                start_date=start,
                status=StudyGroup.Status.ACTIVE,
            )
            weekdays = [1, 3, 5] if course.lessons_per_week == 3 else [2, 4]
            hour = random.choice([9, 14, 16, 18])
            for weekday in weekdays:
                GroupSchedule.objects.create(
                    group=group, weekday=weekday,
                    start_time=datetime.time(hour, 0),
                    end_time=datetime.time(hour + 1, 30),
                )
            groups.append(group)

        # --- students and enrollments --------------------------------------
        students = []
        for group in groups:
            for _ in range(random.randint(8, group.capacity)):
                first, last = name(female=random.random() < 0.45)
                student = User.objects.create_user(
                    phone=phone(), password=DEMO_PASSWORD, role=User.Role.STUDENT,
                    first_name=first, last_name=last,
                    birth_date=datetime.date(random.randint(2004, 2011),
                                             random.randint(1, 12), random.randint(1, 28)),
                    parent_phone=phone(),
                )
                students.append(student)
                Enrollment.objects.create(
                    student=student, group=group,
                    monthly_fee=group.monthly_fee,  # frozen again, from the group
                    joined_on=start,
                )

        # --- lessons and attendance ----------------------------------------
        lessons = []
        for group in groups:
            slots = {s.weekday: s for s in group.schedule.all()}
            day = start
            while day <= today:
                slot = slots.get(day.isoweekday())
                if slot:
                    lessons.append(Lesson(
                        group=group, date=day, start_time=slot.start_time,
                        topic=random.choice(TOPICS),
                        taught_by=group.teacher,
                        status=Lesson.Status.HELD if day < today else Lesson.Status.SCHEDULED,
                    ))
                day += datetime.timedelta(days=1)
        Lesson.objects.bulk_create(lessons)

        marks = []
        for lesson in Lesson.objects.filter(status=Lesson.Status.HELD).select_related("group"):
            for enrollment in Enrollment.objects.filter(group=lesson.group):
                roll = random.random()
                status = (Attendance.Status.PRESENT if roll < 0.82
                          else Attendance.Status.LATE if roll < 0.90
                          else Attendance.Status.EXCUSED if roll < 0.95
                          else Attendance.Status.ABSENT)
                marks.append(Attendance(
                    lesson=lesson, student=enrollment.student,
                    status=status, marked_by=lesson.group.teacher,
                ))
        Attendance.objects.bulk_create(marks, batch_size=1000)

        # --- invoices and payments ------------------------------------------
        periods = [start, (start + datetime.timedelta(days=32)).replace(day=1),
                   today.replace(day=1)]
        invoices = []
        for enrollment in Enrollment.objects.select_related("group"):
            for period in periods:
                invoices.append(Invoice(
                    enrollment=enrollment, period=period,
                    amount=enrollment.monthly_fee,
                    due_date=period + datetime.timedelta(days=5),
                ))
        Invoice.objects.bulk_create(invoices)

        payments = []
        for invoice in Invoice.objects.select_related("enrollment").all():
            roll = random.random()
            if invoice.period == periods[-1] and roll < 0.35:
                continue                      # this month, not paid yet
            amount = invoice.amount if roll > 0.12 else invoice.amount / 2
            payments.append(Payment(
                invoice=invoice, amount=amount,
                paid_at=timezone.make_aware(
                    datetime.datetime.combine(
                        invoice.due_date - datetime.timedelta(days=random.randint(0, 3)),
                        datetime.time(random.randint(9, 18), 0),
                    )
                ),
                method=random.choice(["cash", "card", "transfer"]),
                received_by=admin,
            ))
        Payment.objects.bulk_create(payments, batch_size=1000)

        # --- applications ----------------------------------------------------
        for _ in range(24):
            first, last = name(female=random.random() < 0.5)
            Application.objects.create(
                full_name=f"{first} {last}", phone=phone(),
                course=random.choice(courses[:4]),
                source=random.choice([c[0] for c in Application.Source.choices]),
                status=random.choices(
                    [c[0] for c in Application.Status.choices],
                    weights=[8, 5, 3, 12, 4],
                )[0],
                comment=random.choice(["", "Kechqurun qo'ng'iroq qiling", "Sinov darsiga keladi"]),
            )

        self.stdout.write(self.style.SUCCESS(
            f"seeded: 1 admin, {len(teachers)} teachers, {len(students)} students, "
            f"{len(groups)} groups, {Lesson.objects.count()} lessons, "
            f"{Attendance.objects.count()} attendance rows, "
            f"{Invoice.objects.count()} invoices, {Payment.objects.count()} payments, "
            f"24 applications"
        ))
        self.stdout.write(f"\n  admin login: +998901111111 / {DEMO_PASSWORD}")
        self.stdout.write(f"  teacher:     {teachers[0].phone} / {DEMO_PASSWORD}")
        self.stdout.write(f"  student:     {students[0].phone} / {DEMO_PASSWORD}\n")
