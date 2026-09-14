from django.core.validators import RegexValidator

# Uzbek mobile numbers in E.164: +998 followed by 9 digits.
# Stored in ONE canonical shape so that "+998901234567" and "90 123 45 67"
# can never end up as two different users.
phone_validator = RegexValidator(
    regex=r"^\+998\d{9}$",
    message="Phone must be in the format +998XXXXXXXXX.",
)
