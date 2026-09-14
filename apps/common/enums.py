"""Flat aliases of the project's choice sets.

drf-spectacular's ENUM_NAME_OVERRIDES resolves a dotted path to a module
attribute, so it cannot reach `StudyGroup.Status.choices` (two levels of
class attribute). Re-exporting them here gives the generated OpenAPI schema —
and therefore the TypeScript types the React app is built from — readable
names like `LessonStatusEnum` instead of `Status8e6Enum`.

Nothing in the application imports this module; it exists for the schema.
"""

from apps.applications.models import Application
from apps.attendance.models import Attendance, Lesson
from apps.groups.models import Enrollment, StudyGroup
from apps.payments.models import Payment
from apps.users.models import User

USER_ROLE_CHOICES = User.Role.choices
GROUP_STATUS_CHOICES = StudyGroup.Status.choices
ENROLLMENT_STATUS_CHOICES = Enrollment.Status.choices
LESSON_STATUS_CHOICES = Lesson.Status.choices
ATTENDANCE_STATUS_CHOICES = Attendance.Status.choices
APPLICATION_STATUS_CHOICES = Application.Status.choices
APPLICATION_SOURCE_CHOICES = Application.Source.choices
PAYMENT_METHOD_CHOICES = Payment.Method.choices
