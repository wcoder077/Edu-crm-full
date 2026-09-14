from django.db import models


class TimeStampedModel(models.Model):
    """Abstract base for every domain model.

    Reason: created_at/updated_at are needed on almost every table
    (audit trail, ordering, debugging). Declaring them once in an abstract
    model avoids repeating four lines in a dozen models and guarantees the
    column names stay identical everywhere.

    `abstract = True` means Django creates NO table for this class.
    """

    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True
